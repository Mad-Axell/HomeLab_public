#!/usr/bin/python3
"""Publish local Proxmox guest readings for node_exporter."""
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import syslog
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


def lxc_cpu(vmid):
    group = Path("/sys/fs/cgroup/lxc") / str(vmid)
    try:
        usage = next(
            int(line.split()[1])
            for line in (group / "cpu.stat").read_text().splitlines()
            if line.startswith("usage_usec ")
        )
        quota, period = (group / "cpu.max").read_text().split()
        effective_cpus = 0
        for cpu_range in (group / "cpuset.cpus.effective").read_text().strip().split(","):
            start, _, end = cpu_range.partition("-")
            effective_cpus += int(end or start) - int(start) + 1
        limit = effective_cpus if quota == "max" else min(effective_cpus, int(quota) / int(period))
        if usage >= 0 and limit > 0:
            return usage / 1_000_000, limit
    except (OSError, ValueError, StopIteration, ZeroDivisionError):
        return None
    return None


def collect(config, observed):
    target = label(config["target"])
    node = socket.gethostname().split(".", 1)[0]
    approved = config["guests"]
    source = {
        kind: guests_from_proxmox(node, kind)
        for kind in sorted({guest["kind"] for guest in approved})
    }
    states = {"running": 1, "stopped": 0, "paused": 2, "suspended": 2}
    yield "# TYPE homelab_lxc_cpu_usage_seconds_total counter"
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
        if kind == "lxc":
            observed[str(vmid)] = {"state": state, "uptime": current.get("uptime", 0)}
        if kind == "lxc" and current.get("status") == "running":
            for metric, field in (
                ("homelab_lxc_memory_used_bytes", "mem"),
                ("homelab_lxc_memory_limit_bytes", "maxmem"),
            ):
                value = current.get(field)
                if isinstance(value, int) and value > 0:
                    yield f"{metric}{{{labels}}} {value}"
            cpu = lxc_cpu(vmid)
            if cpu is not None:
                seconds, limit = cpu
                yield f"homelab_lxc_cpu_usage_seconds_total{{{labels}}} {seconds}"
                yield f"homelab_lxc_cpu_limit_cores{{{labels}}} {limit}"
            used, capacity = current.get("disk"), current.get("maxdisk")
            if isinstance(capacity, int) and capacity > 0:
                yield f"homelab_lxc_rootfs_size_bytes{{{labels}}} {capacity}"
                if isinstance(used, int) and 0 < used <= capacity:
                    yield f"homelab_lxc_rootfs_free_bytes{{{labels}}} {capacity - used}"
    yield f'homelab_pve_guest_last_success_timestamp_seconds{{scope="production",target={target}}} {int(time.time())}'


def log_event(guest, name, **details):
    syslog.syslog(syslog.LOG_INFO, json.dumps({
        "event": name,
        "service": guest["alias"],
        "target": guest["lxc_target"],
        "vmid": guest["vmid"],
    } | details, sort_keys=True))


def emit_lifecycle(config, observed):
    path = Path("/var/lib/pve-guest-metrics/lifecycle.json")
    now_us = time.time_ns() // 1000
    history = json.loads(path.read_text()) if path.exists() else {"states": {}, "cursor": now_us}
    guests = {str(g["vmid"]): g for g in config["guests"] if g["kind"] == "lxc"}
    syslog.openlog("homelab-lxc-lifecycle")
    for vmid, current in observed.items():
        previous = history["states"].get(vmid)
        if previous is None:
            continue
        if current["state"] != previous["state"]:
            log_event(guests[vmid], "state_changed", previous=previous["state"], current=current["state"])
        elif current["state"] == "running" and current["uptime"] + 20 < previous["uptime"]:
            log_event(guests[vmid], "restarted")
    cursor = history["cursor"]
    result = subprocess.run(
        ["/usr/bin/journalctl", "--dmesg", "--boot", "--output=json", "--no-pager",
         "--grep", "oom-kill:|Memory cgroup out of memory",
         "--since", "@" + str(max(0, cursor // 1_000_000 - 1))],
        check=False,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        timeout=8,
    )
    for line in result.stdout.splitlines():
        try:
            event = json.loads(line)
            timestamp = int(event["__REALTIME_TIMESTAMP"])
            match = re.search(r"/lxc(?:/|[.]payload[.])(\d+)(?:[/. ,]|$)", event.get("MESSAGE", ""))
        except (ValueError, KeyError, TypeError):
            continue
        if cursor < timestamp <= now_us and match and match[1] in guests:
            log_event(guests[match[1]], "oom", timestamp_us=timestamp)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps({"states": observed, "cursor": now_us}), encoding="utf-8")
    os.replace(temporary, path)


def main():
    config = json.loads(Path("/etc/pve-guest-metrics.json").read_text(encoding="utf-8"))
    observed = {}
    readings = list(collect(config, observed))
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
    emit_lifecycle(config, observed)


if __name__ == "__main__":
    main()
