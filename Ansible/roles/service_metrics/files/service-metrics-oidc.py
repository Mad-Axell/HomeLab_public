#!/usr/bin/python3
"""Check an OIDC login and the role of a dedicated application viewer."""
import base64
from email.utils import parsedate_to_datetime
import hashlib
import hmac
from html.parser import HTMLParser
import json
import secrets
import struct
import sys
import time
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

import requests


class PageForms(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.forms = []
        self.current = None
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "form" and attrs.get("action"):
            self.current = (attrs["action"], {})
            self.forms.append(self.current)
        elif tag == "input" and self.current and attrs.get("name"):
            self.current[1][attrs["name"]] = attrs.get("value", "on" if attrs.get("type") == "checkbox" else "")

    def handle_endtag(self, tag):
        if tag == "form":
            self.current = None

    def containing(self, name):
        return next((form for form in self.forms if name in form[1]), None)


def origin(url):
    parsed = urlsplit(url)
    return parsed.scheme, parsed.hostname, parsed.port or 443


class Browser:
    def __init__(self, identity, ca, *applications):
        self.identity = origin(identity)
        self.allowed = {self.identity} | {origin(app) for app in applications}
        self.client = requests.Session()
        self.client.trust_env = False
        self.client.verify = ca

    def get(self, url):
        for _ in range(12):
            if origin(url) not in self.allowed or origin(url)[0] != "https":
                raise ValueError("Unexpected redirect origin")
            page = self.client.get(url, timeout=3, allow_redirects=False)
            if page.status_code not in (301, 302, 303, 307, 308):
                return page
            url = urljoin(page.url, page.headers["Location"])
        raise ValueError("Redirect limit reached")

    def submit(self, page, form, values):
        url = urljoin(page.url, form[0])
        if origin(url) != self.identity:
            raise ValueError("Unexpected form origin")
        result = self.client.post(url, data=form[1] | values, timeout=3, allow_redirects=False)
        if result.status_code in (301, 302, 303):
            return self.get(urljoin(result.url, result.headers["Location"]))
        return result


def code(seed, date):
    raw = base64.b32decode(seed)
    now = parsedate_to_datetime(date).timestamp()
    digest = hmac.new(raw, struct.pack(">Q", int(now) // 30), "sha1").digest()
    off = digest[-1] & 15
    value = int.from_bytes(digest[off:off + 4], "big") & 0x7fffffff
    return str(value % 1_000_000).zfill(6)


def evaluate(settings):
    browser = Browser(settings["identity"], settings["ca"], settings["grafana"], settings["proxy"])
    grafana = settings["grafana"]
    results = dict(oidc_login=0, login_token=0, dashboard_query=0, nonadmin_denied=0, oidc_callback=0)
    try:
        page = browser.get(grafana + "/login/generic_oauth")
        form = PageForms(page.text).containing("password")
        if not form:
            return results
        page = browser.submit(page, form, {"username": settings["username"], "password": settings["password"]})
        form = PageForms(page.text).containing("otp")
        if not form:
            return results
        page = browser.submit(page, form, {"otp": code(settings["totp_seed"], page.headers["Date"])})
        recovery = PageForms(page.text).containing("generatedRecoveryAuthnCodes")
        if recovery:
            page = browser.submit(page, recovery, {})
        if origin(page.url) != origin(grafana) or page.status_code != 200:
            return results
        identity = browser.get(grafana + "/api/user")
        roles = browser.get(grafana + "/api/user/orgs")
        if identity.status_code != 200 or roles.status_code != 200:
            return results
        if not any(item.get("role") == "Viewer" for item in roles.json()):
            return results
        results["oidc_login"] = results["login_token"] = 1
        dashboard = browser.get(grafana + "/api/dashboards/uid/homelab-overview")
        query = browser.get(grafana + "/api/datasources/proxy/uid/homelab-prometheus/api/v1/query?query=up")
        if dashboard.status_code == query.status_code == 200 and query.json().get("data", {}).get("result"):
            results["dashboard_query"] = 1
        proxy = browser.get(settings["proxy"] + "/oauth2/start?rd=%2F")
        if proxy.status_code == 403 and origin(proxy.url) == origin(settings["proxy"]):
            if urlsplit(proxy.url).path == "/oauth2/callback":
                results["oidc_callback"] = 1
                results["nonadmin_denied"] = 1
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    finally:
        try:
            page = browser.get(grafana + "/logout")
            if origin(page.url) == browser.identity:
                confirm = PageForms(page.text).containing("session_code")
                if confirm:
                    browser.submit(page, confirm, {"confirmLogout": "true"})
        except (requests.RequestException, ValueError, KeyError, TypeError):
            pass
        browser.client.close()
    return results


def evaluate_vault(settings):
    vault = settings["vault"]
    client = Browser(settings["identity"], settings["ca"], vault)
    result = {"vault_login": 0, "client_sync": 0}
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(24)
    scope = "api offline_access"
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    callback = vault + "/sso-connector.html"
    authorization = dict(client_id="web", redirect_uri=callback, response_type="code",
                         scope=scope, state=state, code_challenge=challenge, code_challenge_method="S256")
    try:
        page = client.get(vault + "/identity/connect/authorize?" + urlencode(authorization))
        form = PageForms(page.text).containing("password")
        if not form:
            return result
        page = client.submit(page, form, {"username": settings["username"], "password": settings["password"]})
        if origin(page.url) != origin(vault) or urlsplit(page.url).path != "/sso-connector.html":
            return result
        params = parse_qs(urlsplit(page.url).query)
        if params.get("state") != [state]:
            return result
        token = client.client.post(vault + "/identity/connect/token", data={
            "grant_type": "authorization_code", "client_id": "web", "scope": scope,
            "redirect_uri": callback, "code": params["code"][0], "code_verifier": verifier,
            "device_identifier": settings["device"], "device_type": "14", "device_name": "D16 monitor",
        }, timeout=3, allow_redirects=False)
        if token.status_code != 200:
            return result
        access = token.json()["access_token"]
        result["vault_login"] = 1
        sync = client.client.get(vault + "/api/sync?excludeDomains=true", headers={
            "Authorization": "Bearer " + access,
        }, timeout=3, allow_redirects=False)
        if sync.status_code == 200:
            body = sync.json()
            profile = body.get("profile", body.get("Profile", {}))
            if profile.get("email", profile.get("Email", "")).lower() == settings["email"].lower():
                result["client_sync"] = 1
    except (requests.RequestException, ValueError, KeyError, TypeError):
        pass
    finally:
        client.client.close()
    return result


def main():
    settings = json.load(sys.stdin)
    values = evaluate_vault(settings) if "vault" in settings else evaluate(settings)
    services = {
        "oidc_login": "grafana",
        "dashboard_query": "grafana",
        "login_token": "keycloak",
        "oidc_callback": "oauth2-proxy",
        "vault_login": "vaultwarden",
        "client_sync": "vaultwarden",
        "nonadmin_denied": "oauth2-proxy",
    }
    print("# TYPE homelab_access_probe_status gauge")
    for signal, value in values.items():
        labels = f'service="{services[signal]}",signal="{signal}"'
        print(f"homelab_access_probe_status{{{labels}}} {value}")
    print("# TYPE homelab_access_probe_timestamp_seconds gauge")
    profile = "vaultwarden" if "vault" in settings else "grafana"
    print(f'homelab_access_probe_timestamp_seconds{{profile="{profile}"}} {int(time.time())}')


if __name__ == "__main__":
    main()
