"""Reconcile VLANs and prefixes using the NetBox 4.6 native REST API."""

import argparse
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import build_opener, ProxyHandler, Request


class API:
    def __init__(self, base, field, check):
        self.base = base.rstrip("/") + "/api/"
        self.field = field
        self.check = check
        self.http = build_opener(ProxyHandler({}))
        self.headers = {
            "Authorization": "Bearer " + os.environ["NETBOX_TOKEN"],
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        self.counts = {"created": 0, "updated": 0, "unchanged": 0}

    def request(self, path, method="GET", body=None, filters=None):
        url = self.base + path
        if filters:
            url += "?" + urlencode(filters)
        payload = json.dumps(body).encode("utf-8") if body is not None else None
        request = Request(url, data=payload, method=method, headers=self.headers)
        try:
            with self.http.open(request, timeout=15) as result:
                return json.load(result)
        except HTTPError as exc:
            raise RuntimeError(f"NetBox {method} {path} returned HTTP {exc.code}") from None
        except URLError as exc:
            raise RuntimeError(f"NetBox {method} {path} could not connect: {exc.reason}") from None

    def find(self, path, filters):
        page = self.request(path, filters={**filters, "limit": 2})
        if page["count"] > 1:
            raise RuntimeError(f"Ambiguous record in {path}")
        return next(iter(page["results"]), None)

    def upsert(self, path, identity, desired, natural_key, dependency_pending=False):
        identity = f"docs:{identity}"
        record = self.find(path, {f"cf_{self.field}": identity})
        if record is None:
            if self.find(path, natural_key):
                raise RuntimeError(f"An unmanaged record conflicts with {identity}")
            self.counts["created"] += 1
            if self.check:
                return None
            return self.request(path, "POST", {**desired, "custom_fields": {self.field: identity}})["id"]

        updated_fields = {}
        for field, value in desired.items():
            observed = record[field]
            if isinstance(observed, dict):
                observed = observed.get("id", observed.get("value"))
            if observed != value:
                updated_fields[field] = value
        if updated_fields or dependency_pending:
            self.counts["updated"] += 1
            if not self.check:
                self.request(f"{path}{record['id']}/", "PATCH", updated_fields)
        else:
            self.counts["unchanged"] += 1
        return record["id"]


def reconcile(api, plan, group_name, group_slug):
    status = api.request("status/")
    if status["netbox-version"] != "4.6.10":
        raise RuntimeError("The IPAM adapter requires NetBox 4.6.10")

    group = api.upsert(
        "ipam/vlan-groups/", "vlan-group:internal",
        {"name": group_name, "slug": group_slug}, {"slug": group_slug},
    )
    vlan_ids = {}
    for name, vid in sorted(plan["vlans"].items()):
        natural_key = {"vid": vid}
        if group is not None:
            natural_key["group_id"] = group
        vlan_ids[name] = api.upsert(
            "ipam/vlans/", f"vlan:{name}",
            {"name": name.upper(), "vid": vid, "group": group, "status": "reserved"},
            natural_key, dependency_pending=group is None,
        )

    for category, prefixes in (("internal", plan["prefixes"]), ("carrier", plan["carrier_prefixes"])):
        for name, prefix in sorted(prefixes.items()):
            vlan = vlan_ids.get(name) if category == "internal" else None
            api.upsert(
                "ipam/prefixes/", f"prefix:{category}:{name}",
                {
                    "prefix": prefix,
                    "status": "reserved",
                    "vlan": vlan,
                    "description": ("Carrier " if category == "carrier" else "") + name,
                },
                {"prefix": prefix},
                dependency_pending=category == "internal" and name in vlan_ids and vlan is None,
            )

    return api.counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("field")
    parser.add_argument("group_name")
    parser.add_argument("group_slug")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        counts = reconcile(
            API(args.url, args.field, args.check), json.load(sys.stdin), args.group_name, args.group_slug
        )
    except (RuntimeError, ValueError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from None
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
