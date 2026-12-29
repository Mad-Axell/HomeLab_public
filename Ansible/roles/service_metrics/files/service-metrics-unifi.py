#!/usr/bin/python3
"""Read inventory-scoped UniFi OS statistics over pinned loopback TLS."""
import hashlib
import hmac
from http.client import HTTPSConnection
from http.cookies import SimpleCookie
import json
import ssl
import sys
from urllib.parse import quote


class Controller(HTTPSConnection):
    def __init__(self, port, fingerprint):
        super().__init__("127.0.0.1", port, timeout=3, context=ssl._create_unverified_context())
        self.fingerprint = fingerprint

    def connect(self):
        super().connect()
        actual = hashlib.sha256(self.sock.getpeercert(binary_form=True)).hexdigest()
        if not hmac.compare_digest(actual, self.fingerprint):
            self.close()
            raise ValueError("Unexpected loopback controller certificate")

    def get_json(self, method, path, headers=None, body=None):
        self.request(method, path, body=body, headers=headers or {})
        response = self.getresponse()
        payload = response.read(2_000_001)
        if response.status != 200 or len(payload) > 2_000_000:
            raise ValueError("Controller request failed")
        value = json.loads(payload)
        if method == "GET" and value.get("meta", {}).get("rc") != "ok":
            raise ValueError("Controller refused the request")
        return response, value


def statistics(expected, devices):
    if not expected or len({mac.lower() for mac in expected.values()}) != len(expected):
        raise ValueError("Invalid device inventory")
    by_mac = {d["mac"].lower(): d for d in devices}
    status, clients = {}, {}
    for alias, mac in expected.items():
        device = by_mac.get(mac.lower(), {})
        seen = device.get("last_seen", 0)
        status[alias] = {
            "adopted": int(device.get("adopted") is True),
            "connected": int(device.get("state") == 1),
            "last_seen": int(seen or 0),
        }
        if device.get("type") == "uap" and device.get("num_sta") is not None:
            clients[alias] = int(device["num_sta"])
    return {"devices": status, "access_points": clients}


def main():
    settings = json.load(sys.stdin)
    controller = Controller(settings["port"], settings["fingerprint"])
    origin = f"https://127.0.0.1:{settings['port']}"
    headers = {"Content-Type": "application/json", "Accept": "application/json",
               "Origin": origin, "Referer": origin + "/"}
    try:
        response, _ = controller.get_json("POST", "/api/auth/login", headers, json.dumps({
            "username": settings["username"], "password": settings["password"], "rememberMe": False,
        }))
        cookies = SimpleCookie()
        for header, value in response.getheaders():
            if header.lower() == "set-cookie":
                # Older Python versions reject the Partitioned attribute.
                # Only the name-value pair belongs in the Cookie request header.
                cookies.load(value.split(";", 1)[0])
        if not cookies:
            raise ValueError("Controller did not issue a session")
        headers["Cookie"] = "; ".join(f"{key}={item.coded_value}" for key, item in cookies.items())
        csrf = response.getheader("X-CSRF-Token")
        if csrf:
            headers["X-CSRF-Token"] = csrf
        try:
            site = quote(settings["site"], safe="")
            _, payload = controller.get_json("GET", f"/proxy/network/api/s/{site}/stat/device", headers)
            readings = statistics(settings["devices"], payload["data"])
        finally:
            controller.request("POST", "/api/auth/logout", body="{}", headers=headers)
            logout = controller.getresponse()
            logout.read(65536)
            if logout.status not in (200, 204):
                raise ValueError("Controller did not end the session")
    finally:
        controller.close()
    print(json.dumps(readings))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit(1)
