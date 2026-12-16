#!/usr/bin/python3
"""Verify Keycloak access tokens for Loki's reader routes."""
import http.client
import json
import logging
import re
import ssl
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import jwt

KEY_ID = re.compile(r"[A-Za-z0-9._:-]{1,160}")
LOG = logging.getLogger("loki-reader")


class Keycloak:
    def __init__(self, config):
        self.config = config
        self.url = urlsplit(config["issuer"])
        self.tls = ssl.create_default_context(cafile=config["ca_file"])
        self.keys = {}
        self.expires = 0

    def refresh_keys(self):
        conn = http.client.HTTPSConnection(self.url.hostname, self.url.port or 443,
                                           timeout=4, context=self.tls)
        try:
            conn.request("GET", self.url.path + "/protocol/openid-connect/certs")
            with conn.getresponse() as response:
                if response.status != 200:
                    raise ValueError("JWKS unavailable")
                body = response.read(262145)
                if len(body) > 262144:
                    raise ValueError("JWKS oversized")
            keys = {}
            for entry in json.loads(body)["keys"]:
                if entry.get("kty") == "RSA" and entry.get("alg") == "RS256" and entry.get("use") == "sig":
                    kid = entry["kid"]
                    if kid in keys:
                        raise ValueError("Duplicate signing key")
                    keys[kid] = jwt.PyJWK.from_dict(entry, algorithm="RS256").key
            if not keys:
                raise ValueError("No matching signing keys")
            self.keys = keys
            self.expires = time.monotonic() + 60
        finally:
            conn.close()

    def authorize(self, token, admin_required):
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        if header.get("alg") != "RS256" or not isinstance(kid, str) or not KEY_ID.fullmatch(kid):
            raise jwt.InvalidTokenError()
        if time.monotonic() >= self.expires:
            self.refresh_keys()
        key = self.keys.get(kid)
        if key is None:
            raise jwt.InvalidTokenError()
        claims = jwt.decode(token, key, algorithms=["RS256"], issuer=self.config["issuer"],
                            audience=self.config["audience"], leeway=5,
                            options={"require": ["iss", "aud", "exp", "iat", "sub", "azp"]})
        if claims["azp"] != self.config["client"] or claims.get("typ") != "Bearer":
            raise jwt.InvalidTokenError()
        if type(claims["iat"]) is not int or type(claims["exp"]) is not int or claims["exp"] - claims["iat"] > 300:
            raise jwt.InvalidTokenError()
        groups = claims.get("groups", [])
        return not admin_required or (isinstance(groups, list) and self.config["admin_group"] in groups)


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(4)
        super().setup()

    def log_message(self, *_args):
        return

    def respond(self, status):
        self.send_response_only(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        if self.path not in ("/operations", "/audit"):
            return self.respond(404)
        headers = self.headers.get_all("Authorization", [])
        if len(headers) != 1 or len(headers[0]) > 16384:
            return self.respond(401)
        scheme, _, token = headers[0].partition(" ")
        if scheme.lower() != "bearer" or not token:
            return self.respond(401)
        try:
            allowed = self.server.keycloak.authorize(token, self.path == "/audit")
        except jwt.InvalidTokenError:
            return self.respond(401)
        except (OSError, ValueError, KeyError, TypeError, jwt.PyJWTError, http.client.HTTPException):
            LOG.error("Loki reader could not verify the issuer signing keys")
            return self.respond(403)
        self.respond(204 if allowed else 403)


def main():
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    config = json.loads(Path("/etc/loki-reader/config.json").read_text(encoding="utf-8"))
    with HTTPServer(("127.0.0.1", config["auth_port"]), Handler) as server:
        server.keycloak = Keycloak(config)
        server.serve_forever()


if __name__ == "__main__":
    main()
