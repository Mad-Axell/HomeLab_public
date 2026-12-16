#!/usr/bin/python3
"""Receive a signed Keycloak logout event and revoke the matching Grafana user."""

import base64
import http.client
import json
import logging
import os
import re
import socket
import sqlite3
import ssl
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

import jwt

LOGOUT_EVENT = "http://schemas.openid.net/event/backchannel-logout"
TOKEN_MAX_AGE = 120
CLOCK_SKEW = 5
FORM_LIMIT = 16384
JSON_LIMIT = 262144
SUBJECT = re.compile(r"[A-Za-z0-9._:-]{1,128}")
KEY_ID = re.compile(r"[A-Za-z0-9._:-]{1,160}")
LOG = logging.getLogger("grafana-logout")


class InvalidLogout(Exception):
    """The request could not be authenticated as a current logout event."""


class BackendError(Exception):
    """A trusted dependency failed to process the request."""


class LocalGrafanaConnection(http.client.HTTPSConnection):
    """Connect to loopback while verifying the Grafana service certificate name."""

    def __init__(self, hostname, port, context):
        super().__init__(hostname, port, timeout=5, context=context)
        self.tls_context = context

    def connect(self):
        raw = socket.create_connection(("127.0.0.1", self.port), self.timeout)
        try:
            self.sock = self.tls_context.wrap_socket(raw, server_hostname=self.host)
        except Exception:
            raw.close()
            raise


def read_json(response):
    payload = response.read(JSON_LIMIT + 1)
    if len(payload) > JSON_LIMIT:
        raise BackendError()
    return json.loads(payload)


class LogoutService:
    def __init__(self, config, credentials):
        self.config = config
        self.tls = ssl.create_default_context(cafile=config["ca_file"])
        self.issuer = urlsplit(config["issuer"])
        if self.issuer.scheme != "https" or not self.issuer.hostname or self.issuer.username:
            raise ValueError("Invalid issuer URL")

        password = (credentials / "grafana-admin-password").read_text(
            encoding="utf-8"
        ).rstrip("\n")
        pair = f'{config["grafana_admin_user"]}:{password}'.encode()
        self.grafana_headers = {
            "Authorization": "Basic " + base64.b64encode(pair).decode("ascii"),
            "Accept": "application/json",
        }
        self.replay = sqlite3.connect(config["replay_db"])
        self.replay.execute(
            "CREATE TABLE IF NOT EXISTS processed (jti TEXT PRIMARY KEY, expires INTEGER NOT NULL)"
        )

    def signing_key(self, kid):
        connection = http.client.HTTPSConnection(
            self.issuer.hostname, self.issuer.port or 443, timeout=5, context=self.tls
        )
        try:
            path = self.issuer.path.rstrip("/") + "/protocol/openid-connect/certs"
            connection.request("GET", path, headers={"Accept": "application/json"})
            with connection.getresponse() as response:
                if response.status != 200:
                    raise BackendError()
                document = read_json(response)
        finally:
            connection.close()
        if not isinstance(document, dict) or not isinstance(document.get("keys"), list):
            raise BackendError()
        keys = [
            key
            for key in document["keys"]
            if isinstance(key, dict)
            and key.get("kid") == kid
            and key.get("kty") == "RSA"
            and key.get("alg", "RS256") == "RS256"
            and key.get("use", "sig") == "sig"
        ]
        if len(keys) != 1:
            raise InvalidLogout()
        return jwt.PyJWK.from_dict(keys[0], algorithm="RS256").key

    def validate_token(self, token):
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        if not (
            header.get("alg") == "RS256"
            and header.get("typ") in (None, "JWT", "logout+jwt")
            and isinstance(kid, str)
            and KEY_ID.fullmatch(kid)
        ):
            raise InvalidLogout()
        claims = jwt.decode(
            token,
            self.signing_key(kid),
            algorithms=["RS256"],
            issuer=self.config["issuer"],
            audience=self.config["audience"],
            leeway=CLOCK_SKEW,
            options={"require": ["iss", "aud", "iat", "jti", "sub", "events"]},
        )
        now = time.time()
        subject = claims["sub"]
        jti = claims["jti"]
        if not (
            claims["aud"] in (self.config["audience"], [self.config["audience"]])
            and type(claims["iat"]) is int
            and -CLOCK_SKEW <= now - claims["iat"] <= TOKEN_MAX_AGE
            and isinstance(subject, str)
            and SUBJECT.fullmatch(subject)
            and isinstance(jti, str)
            and 1 <= len(jti) <= 255
            and claims["events"] == {LOGOUT_EVENT: {}}
            and "nonce" not in claims
        ):
            raise InvalidLogout()
        return subject, jti, now

    def grafana_request(self, method, path, read_body=False):
        connection = LocalGrafanaConnection(
            self.config["grafana_hostname"], self.config["grafana_port"], self.tls
        )
        try:
            connection.request(method, path, headers=self.grafana_headers)
            with connection.getresponse() as response:
                payload = read_json(response) if read_body and response.status == 200 else None
                return response.status, payload
        finally:
            connection.close()

    def revoke(self, token):
        subject, jti, now = self.validate_token(token)
        with self.replay:
            self.replay.execute("DELETE FROM processed WHERE expires < ?", (now,))
            if self.replay.execute(
                "SELECT 1 FROM processed WHERE jti = ?", (jti,)
            ).fetchone():
                return

            expected = self.config["login_prefix"] + subject
            status, profile = self.grafana_request(
                "GET", "/api/users/lookup?" + urlencode({"loginOrEmail": expected}), True
            )
            if status != 404:
                if status != 200 or not isinstance(profile, dict) or profile.get("login") != expected:
                    raise BackendError()
                user_id = profile.get("id")
                if type(user_id) is not int or user_id < 1:
                    raise BackendError()
                status, _ = self.grafana_request("POST", f"/api/admin/users/{user_id}/logout")
                if status not in (200, 204, 404):
                    raise BackendError()
            self.replay.execute(
                "INSERT INTO processed(jti, expires) VALUES (?, ?)",
                (jti, int(now) + TOKEN_MAX_AGE + CLOCK_SKEW),
            )


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(7)
        super().setup()

    def log_message(self, *_args):
        return

    def respond(self, status):
        self.send_response_only(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        if self.path != "/backchannel-logout":
            return self.respond(404)
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            return self.respond(415)
        if self.headers.get("Transfer-Encoding") or len(self.headers.get_all("Content-Length", [])) != 1:
            return self.respond(400)

        try:
            length = int(self.headers["Content-Length"])
            if not 0 < length <= FORM_LIMIT:
                return self.respond(413)
            body = self.rfile.read(length)
            if len(body) != length:
                return self.respond(400)
            params = parse_qs(body.decode("ascii"), strict_parsing=True, max_num_fields=1)
            tokens = params.get("logout_token", [])
            if len(tokens) != 1 or not tokens[0]:
                return self.respond(400)
        except (UnicodeError, ValueError, TimeoutError):
            return self.respond(400)

        try:
            self.server.logout.revoke(tokens[0])
        except (InvalidLogout, jwt.InvalidTokenError):
            LOG.warning("Rejected invalid logout event")
            return self.respond(400)
        except (BackendError, OSError, ValueError, http.client.HTTPException, sqlite3.Error):
            LOG.error("Unable to process logout event")
            return self.respond(503)
        LOG.info("Accepted logout event")
        return self.respond(200)

    def do_GET(self):
        self.respond(405)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config = json.loads(Path("/etc/grafana-logout/config.json").read_text(encoding="utf-8"))
    credentials = Path(os.environ["CREDENTIALS_DIRECTORY"])
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(credentials / "server.crt", credentials / "server.key")
    with HTTPServer((config["listen_address"], config["listen_port"]), Handler) as server:
        server.logout = LogoutService(config, credentials)
        server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
        server.serve_forever()


if __name__ == "__main__":
    main()
