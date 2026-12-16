#!/usr/bin/python3
"""Check an OIDC login and the role of a dedicated application viewer."""
import base64
from email.utils import parsedate_to_datetime
import hmac
from html.parser import HTMLParser
import json
import struct
import sys
import time
from urllib.parse import urljoin, urlsplit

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
    def __init__(self, settings):
        self.identity = origin(settings["identity"])
        self.allowed = {self.identity, origin(settings["grafana"]), origin(settings["proxy"])}
        self.client = requests.Session()
        self.client.trust_env = False
        self.client.verify = settings["ca"]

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
    browser = Browser(settings)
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


def main():
    settings = json.load(sys.stdin)
    values = evaluate(settings)
    services = {
        "oidc_login": "grafana",
        "dashboard_query": "grafana",
        "login_token": "keycloak",
        "oidc_callback": "oauth2-proxy",
        "nonadmin_denied": "oauth2-proxy",
    }
    print("# TYPE homelab_access_probe_status gauge")
    for signal, value in values.items():
        labels = f'service="{services[signal]}",signal="{signal}"'
        print(f"homelab_access_probe_status{{{labels}}} {value}")
    print("# TYPE homelab_access_probe_timestamp_seconds gauge")
    print(f"homelab_access_probe_timestamp_seconds {int(time.time())}")


if __name__ == "__main__":
    main()
