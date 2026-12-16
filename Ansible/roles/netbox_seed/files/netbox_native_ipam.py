"""Reconcile canonical inventory and IPAM using the NetBox 4.6 REST API."""

import argparse
from decimal import Decimal
import json
import os
import re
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
            if field in ("u_height", "position") and observed is not None and value is not None:
                observed = Decimal(str(observed))
                value = Decimal(str(value))
            if observed != value:
                updated_fields[field] = desired[field]
        if updated_fields or dependency_pending:
            self.counts["updated"] += 1
            if not self.check:
                self.request(f"{path}{record['id']}/", "PATCH", updated_fields)
        else:
            self.counts["unchanged"] += 1
        return record["id"]


def verify_version(api):
    status = api.request("status/")
    if status["netbox-version"] != "4.6.10":
        raise RuntimeError("The native adapter requires NetBox 4.6.10")


def reconcile(api, plan, group_name, group_slug):
    verify_version(api)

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


def slug(value):
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")


def field_value(row, name):
    return row.get(name, {}).get("value")


def named_object(api, path, kind, key, fields):
    natural = {"slug": fields["slug"]} if "slug" in fields else {"name": fields["name"]}
    return api.upsert(path, f"{kind}:{key}", fields, natural)


def reconcile_inventory(api, plan):
    verify_version(api)
    foundation = plan["foundation"]
    sites = {
        row["id"]: named_object(
            api, "dcim/sites/", "site", row["id"], {"name": row["name"], "slug": row["id"]}
        )
        for row in foundation["sites"]
    }
    locations = {
        row["id"]: named_object(
            api, "dcim/locations/", "location", row["id"],
            {"name": row.get("name", row["id"]), "slug": row["id"], "site": sites[row["site"]]},
        )
        for row in foundation["locations"]
    }
    racks = {
        row["id"]: named_object(
            api, "dcim/racks/", "rack", row["id"],
            {"name": row["name"], "site": sites[row["site"]], "u_height": row["height_u"],
             "desc_units": row["descending"]},
        )
        for row in foundation["racks"]
    }
    outlet_type = {
        "id": "passive-rj45-outlet", "manufacturer": "Generic", "model": "RJ45 outlet",
        "rack_height_u": {"na": True}, "bay_role": "none",
    }
    types = [*foundation["device_types"], outlet_type]
    manufacturers = {
        name: named_object(api, "dcim/manufacturers/", "manufacturer", slug(name), {"name": name, "slug": slug(name)})
        for name in sorted({row["manufacturer"] for row in types})
    }
    device_types = {}
    heights = {}
    for row in types:
        identity = row["id"]
        if "pending" in row["rack_height_u"]:
            continue
        heights[identity] = field_value(row, "rack_height_u") or 0
        device_type = {
            "manufacturer": manufacturers[row["manufacturer"]], "model": row["model"],
            "slug": identity, "u_height": heights[identity],
        }
        if row["bay_role"] in ("parent", "child"):
            device_type["subdevice_role"] = row["bay_role"]
        device_types[identity] = named_object(
            api, "dcim/device-types/", "device-type", identity, device_type
        )

    hosts = dict(plan["hosts"])
    for identity, outlet in plan["physical"]["outlets"].items():
        hosts[f"outlet:{identity}"] = {
            "name": identity, "role": "rack-mount", "kind": "passive", "intent": "planned",
            "site": {"value": next(iter(sites))}, "location": {"value": outlet["location"]},
            "device_type": {"value": outlet_type["id"]},
        }
    roles = {
        name: named_object(api, "dcim/device-roles/", "device-role", name, {"name": name, "slug": slug(name)})
        for name in sorted({row["role"] for row in hosts.values() if row["kind"] in ("physical", "passive")})
    }
    placements = {row["id"]: row for row in foundation["placements"]}
    devices = {}
    pending = 0
    for identity, row in sorted(hosts.items()):
        if row["kind"] not in ("physical", "passive"):
            continue
        device_type = field_value(row, "device_type")
        if device_type not in device_types:
            pending += 1
            continue
        fields = {
            "name": row["name"], "device_type": device_types[device_type],
            "role": roles[row["role"]], "site": sites[field_value(row, "site")], "status": "planned",
        }
        location = field_value(row, "location")
        if location is not None:
            fields["location"] = locations[location]
        placement = placements.get(field_value(row, "placement"), {})
        rack = field_value(placement, "rack")
        position = field_value(placement, "position_u")
        if rack is not None and field_value(placement, "parent_bay") is None:
            fields["rack"] = racks[rack]
            if position is not None and heights[device_type] > 0:
                fields.update({"face": "front", "position": position})
        devices[identity] = named_object(api, "dcim/devices/", "device", identity, fields)

    for identity, row in sorted(hosts.items()):
        placement = placements.get(field_value(row, "placement"), {})
        binding = field_value(placement, "parent_bay")
        if binding is None or identity not in devices:
            continue
        parent, name = binding.split("/", 1)
        if parent not in devices:
            pending += 1
            continue
        fields = {"device": devices[parent], "name": name}
        if row["intent"] == "enabled":
            fields["installed_device"] = devices[identity]
        natural = {"name": name}
        if devices[parent] is not None:
            natural["device_id"] = devices[parent]
        api.upsert("dcim/device-bays/", f"device-bay:{binding}", fields, natural)

    for identity, row in sorted(hosts.items()):
        if row["kind"] not in ("lxc", "vm"):
            continue
        node = field_value(row, "node")
        if node not in devices:
            pending += 1
            continue
        site = field_value(row, "site") or field_value(hosts[node], "site")
        fields = {
            "name": row["name"], "device": devices[node], "site": sites[site], "status": "planned",
        }
        named_object(api, "virtualization/virtual-machines/", "virtual-machine", identity, fields)
    return {**api.counts, "held": pending}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("field")
    parser.add_argument("group_name")
    parser.add_argument("group_slug")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--inventory", action="store_true")
    args = parser.parse_args()
    try:
        client = API(args.url, args.field, args.check)
        plan = json.load(sys.stdin)
        if args.inventory:
            counts = reconcile_inventory(client, plan)
        else:
            counts = reconcile(client, plan, args.group_name, args.group_slug)
    except (RuntimeError, ValueError, KeyError) as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1) from None
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
