#!/usr/bin/python3
"""Publish local Proxmox guest readings for node_exporter."""
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import time


def label(value):
    return json.dumps(str(value), ensure_ascii=False)


def guests_from_proxmox(node, kind):
    result = subprocess.run(
        ["/usr/bin/pvesh", "get", f"/nodes/{node}/{kind}", "--output-format", "json"],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    return {entry["vmid"]: entry for entry in json.loads(result.stdout)}


def collect(config):
    target = label(config["target"])
    node = socket.gethostname().split(".", 1)[0]
    approved = config["guests"]
    source = {
        kind: guests_from_proxmox(node, kind)
        for kind in sorted({guest["kind"] for guest in approved})
    }
    states = {"running": 1, "stopped": 0, "paused": 2, "suspended": 2}
    for guest in approved:
        kind, vmid = guest["kind"], guest["vmid"]
        lxc_target = guest["lxc_target"]
        labels = (
            f'scope="production",target={target},guest={label(guest["alias"])},'
            f'vmid={label(vmid)},guest_type={label(kind)},lxc_target={label(lxc_target)}'
        )
        if kind == "lxc":
            yield f"homelab_lxc_expected_status{{{labels}}} 1"
        current = source[kind].get(vmid)
        if current is None:
            continue
        state = current.get("qmpstatus") or current.get("status")
        yield f"homelab_pve_guest_status{{{labels}}} {states.get(state, -1)}"
        if kind == "lxc" and current.get("status") == "running":
            for metric, field in (
                ("homelab_lxc_memory_used_bytes", "mem"),
                ("homelab_lxc_memory_limit_bytes", "maxmem"),
            ):
                value = current.get(field)
                if isinstance(value, int) and value > 0:
                    yield f"{metric}{{{labels}}} {value}"
            cpu = current.get("cpu")
            if isinstance(cpu, (int, float)) and 0 <= cpu <= 1:
                yield f"homelab_lxc_cpu_utilization_ratio{{{labels}}} {cpu}"
            used, capacity = current.get("disk"), current.get("maxdisk")
            if isinstance(used, int) and isinstance(capacity, int) and 0 < used <= capacity:
                yield f"homelab_lxc_rootfs_free_bytes{{{labels}}} {capacity - used}"
    yield f'homelab_pve_guest_last_success_timestamp_seconds{{scope="production",target={target}}} {int(time.time())}'


def main():
    config = json.loads(Path("/etc/pve-guest-metrics.json").read_text(encoding="utf-8"))
    readings = list(collect(config))
    directory = Path(config["textfile_dir"])
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=directory, prefix=".pve-guest-", delete=False
    ) as output:
        temporary = Path(output.name)
        try:
            output.write("\n".join(readings) + "\n")
            output.flush()
            os.fchmod(output.fileno(), 0o644)
            os.replace(temporary, directory / "pve-guests.prom")
        finally:
            temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
