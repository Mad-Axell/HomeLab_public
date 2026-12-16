"""Reconcile canonical NetBox 4.6 interfaces, addresses, ports and cables."""

import argparse
from collections import Counter
import json
import sys

from netbox_native_ipam import API, verify_version


TERMINATIONS = {
    "interface": ("dcim/interfaces/", "dcim.interface"),
    "front_port": ("dcim/front-ports/", "dcim.frontport"),
    "rear_port": ("dcim/rear-ports/", "dcim.rearport"),
}


class ConnectionAPI(API):
    def find(self, path, filters):
        record = super().find(path, filters)
        if record is None:
            return None
        for field in ("tagged_vlans", "ipaddresses"):
            if field in record:
                record[field] = sorted(value["id"] for value in record[field])
        if "rear_ports" in record:
            record["rear_ports"] = [
                {
                    "rear_port": entry["rear_port"]["id"] if isinstance(entry["rear_port"], dict) else entry["rear_port"],
                    "position": entry["position"],
                    "rear_port_position": entry["rear_port_position"],
                }
                for entry in record["rear_ports"]
            ]
        for field in ("a_terminations", "b_terminations"):
            if field in record:
                record[field] = [
                    {
                        "object_type": entry.get("object_type", entry.get("termination_type")),
                        "object_id": entry.get("object_id", entry.get("termination_id")),
                    }
                    for entry in record[field]
                ]
        return record

    def owned_id(self, path, identity):
        record = self.find(path, {f"cf_{self.field}": f"docs:{identity}"})
        return record["id"] if record is not None else None


def existing_hosts(api, plan):
    hosts = {}
    for identity, host in plan["hosts"].items():
        if host["kind"] in ("vm", "lxc"):
            path, kind, object_type = "virtualization/virtual-machines/", "virtual-machine", "virtualization.virtualmachine"
        else:
            path, kind, object_type = "dcim/devices/", "device", "dcim.device"
        pk = api.owned_id(path, f"{kind}:{identity}")
        if pk is not None:
            hosts[identity] = (path, kind, object_type, pk)
    return hosts


def interfaces(api, plan, hosts, vlan_ids, held):
    ports = {}
    for identity, row in sorted(plan["interfaces"].items()):
        host = hosts.get(row["host"])
        if host is None:
            held.add(identity)
            continue
        if host[1] == "virtual-machine":
            path, owner, object_type = "virtualization/interfaces/", "virtual_machine", "virtualization.vminterface"
            payload = {owner: host[3], "name": row["name"]}
        else:
            path, owner, object_type = "dcim/interfaces/", "device", "dcim.interface"
            media_type = row["netbox_type"].get("value")
            if media_type is None:
                held.add(identity)
                continue
            payload = {owner: host[3], "name": row["name"], "type": media_type}

        vlans = row.get("vlan_policy")
        if vlans is not None:
            payload["enabled"] = vlans["enabled"]
            payload["mode"] = vlans["mode"] or ""
            payload["untagged_vlan"] = vlan_ids.get(vlans["untagged"])
            payload["tagged_vlans"] = sorted(vlan_ids[vid] for vid in vlans["tagged"])
        marker = f"interface:{identity}"
        port_pk = api.upsert(path, marker, payload, {f"{owner}_id": host[3], "name": row["name"]})
        ports[identity] = (path, object_type, port_pk)
    return ports


def addresses(api, plan, hosts, ports, held):
    ip_ids = {}
    for identity, row in sorted(plan["ipam"]["addresses"].items()):
        port = ports.get(identity)
        if port is None:
            held.add(f"ip:{identity}")
            continue
        payload = {
            "address": row["address"], "status": row["status"],
            "assigned_object_type": port[1], "assigned_object_id": port[2],
        }
        ip_ids[identity] = api.upsert(
            "ipam/ip-addresses/", f"address:{identity}", payload, {"address": row["address"]},
            dependency_pending=port[2] is None,
        )
    for identity, host in hosts.items():
        interface = plan["hosts"][identity]["primary_interface"].get("value")
        if ip_ids.get(interface) is not None:
            api.upsert(host[0], f"{host[1]}:{identity}", {"primary_ip4": ip_ids[interface]}, {})
    return ip_ids


def mac_addresses(api, plan, ports, held):
    values = Counter(
        row["mac"]["value"].upper() for row in plan["interfaces"].values() if row["mac"].get("value")
    )
    for identity, (path, object_type, pk) in ports.items():
        raw = plan["interfaces"][identity]["mac"].get("value")
        if raw is None:
            continue
        mac = raw.upper()
        if values[mac] != 1:
            held.add(f"mac:{identity}")
            continue
        assigned = {"mac_address": mac, "assigned_object_type": object_type, "assigned_object_id": pk}
        mac_pk = api.upsert(
            "dcim/mac-addresses/", f"mac:{identity}", assigned, {"mac_address": mac},
            dependency_pending=pk is None,
        )
        if mac_pk is not None:
            api.upsert(path, f"interface:{identity}", {"primary_mac_address": mac_pk}, {})


def passive_ports(api, plan, held):
    mapped = {}
    for kind in ("rear_port", "front_port"):
        path, object_type = TERMINATIONS[kind]
        for identity, row in sorted(plan["physical"][f"{kind}s"].items()):
            device_identity = row["device"]
            device = api.owned_id("dcim/devices/", f"device:{device_identity}")
            if device is None:
                held.add(identity)
                continue
            fields = {"device": device, "name": row["name"], "type": "8p8c", "positions": 1}
            pending = False
            if kind == "front_port":
                rear = mapped.get(("rear_port", row["rear_port"]))
                if rear is None:
                    held.add(identity)
                    continue
                fields["rear_ports"] = [{"rear_port": rear[1], "position": 1, "rear_port_position": row["rear_position"]}]
                pending = rear[1] is None
            pk = api.upsert(
                path, f"{kind}:{identity}", fields, {"device_id": device, "name": row["name"]},
                dependency_pending=pending,
            )
            mapped[(kind, identity)] = (object_type, pk)
    return mapped


def cables(api, plan, terminations, held):
    for identity, cable in sorted(plan["physical"]["cables"].items()):
        endpoints = [tuple(cable[end]) for end in ("a", "b")]
        if any(end not in terminations for end in endpoints):
            held.add(identity)
            continue
        fields = {"description": identity, "status": "planned"}
        pending = False
        for side, (kind, endpoint) in zip(("a", "b"), endpoints):
            object_type, pk = terminations[(kind, endpoint)]
            fields[f"{side}_terminations"] = [{"object_type": object_type, "object_id": pk}]
            pending |= pk is None
            if pk is not None:
                termination = api.request(f"{TERMINATIONS[kind][0]}{pk}/")
                current = termination.get("cable")
                if current is not None and current["id"] != api.owned_id("dcim/cables/", f"cable:{identity}"):
                    raise RuntimeError(f"Existing unmanaged cable at {endpoint}")
        api.upsert("dcim/cables/", f"cable:{identity}", fields, {"q": identity}, dependency_pending=pending)


def services(api, plan, hosts, ip_ids, held):
    for identity, row in sorted(plan["services"].items()):
        host = hosts.get(row["host"])
        if host is None:
            held.add(identity)
            continue
        payload = {
            "name": row["name"], "protocol": row["protocol"], "ports": row["ports"],
            "parent_object_type": host[2], "parent_object_id": host[3],
        }
        address = plan["hosts"][row["host"]]["primary_interface"].get("value")
        if row["exposure"] == "primary" and ip_ids.get(address) is not None:
            payload["ipaddresses"] = [ip_ids[address]]
        parent_filter = "device_id" if host[1] == "device" else "virtual_machine_id"
        api.upsert("ipam/services/", f"service:{identity}", payload, {"name": row["name"], parent_filter: host[3]})


def reconcile(api, plan):
    verify_version(api)
    held = set(plan["held"])
    hosts = existing_hosts(api, plan)
    vlan_ids = {
        vid: api.owned_id("ipam/vlans/", f"vlan:{name}")
        for name, vid in plan["ipam"]["vlans"].items()
    }
    if None in vlan_ids.values():
        raise RuntimeError("The native IPAM projection is required before importing connections")
    ports = interfaces(api, plan, hosts, vlan_ids, held)
    ip_ids = addresses(api, plan, hosts, ports, held)
    mac_addresses(api, plan, ports, held)
    terminations = passive_ports(api, plan, held)
    terminations.update({("interface", identity): (row[1], row[2]) for identity, row in ports.items() if row[1] == "dcim.interface"})
    cables(api, plan, terminations, held)
    services(api, plan, hosts, ip_ids, held)
    return {**api.counts, "held": len(held)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("field")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        counts = reconcile(ConnectionAPI(args.url, args.field, args.check), json.load(sys.stdin))
    except (RuntimeError, ValueError, KeyError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from None
    print(json.dumps(counts, sort_keys=True))


if __name__ == "__main__":
    main()
