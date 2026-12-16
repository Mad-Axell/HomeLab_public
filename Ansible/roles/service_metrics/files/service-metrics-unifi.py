#!/usr/bin/python3
"""Read AP client counts from a loopback controller with a configured certificate pin."""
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
        if value.get("meta", {}).get("rc") != "ok":
            raise ValueError("Controller refused the request")
        return response, value


def main():
    settings = json.load(sys.stdin)
    controller = Controller(settings["port"], settings["fingerprint"])
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    try:
        response, _ = controller.get_json("POST", "/api/login", headers, json.dumps({
            "username": settings["username"], "password": settings["password"],
        }))
        cookies = SimpleCookie()
        for header, value in response.getheaders():
            if header.lower() == "set-cookie":
                cookies.load(value)
        if not cookies:
            raise ValueError("Controller did not issue a session")
        headers["Cookie"] = "; ".join(f"{key}={item.coded_value}" for key, item in cookies.items())
        csrf = response.getheader("X-CSRF-Token")
        if csrf:
            headers["X-CSRF-Token"] = csrf
        try:
            site = quote(settings["site"], safe="")
            _, devices = controller.get_json("GET", f"/api/s/{site}/stat/device", headers)
            clients = {
                device.get("name") or device["mac"]: int(device["num_sta"])
                for device in devices["data"]
                if device.get("type") == "uap" and device.get("num_sta") is not None
            }
            print(json.dumps({"access_points": clients}))
        finally:
            controller.request("POST", "/api/logout", body="{}", headers=headers)
            logout = controller.getresponse()
            logout.read(65536)
            if logout.status not in (200, 204, 302, 303):
                raise ValueError("Controller did not end the session")
    finally:
        controller.close()


if __name__ == "__main__":
    main()
