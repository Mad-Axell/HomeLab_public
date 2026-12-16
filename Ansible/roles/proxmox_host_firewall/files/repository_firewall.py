#!/usr/bin/python3
"""Maintain the managed IPv4 repository sets in a standalone PVE firewall."""

import difflib
import fcntl
import hashlib
import ipaddress
import json
import re
import socket
import subprocess
import sys
import tempfile
from pathlib import Path


POLICY = Path("/etc/pve/firewall/cluster.fw")
LOCK = Path("/run/proxmox-host-firewall.lock")
BACKUPS = Path("/var/backups/proxmox-host-firewall")
OWNER = "# Managed by Ansible: proxmox_host_firewall"
BEGIN = "# Begin managed package repository IP sets"
END = "# End managed package repository IP sets"
SETTINGS = "# Repository DNS settings: "
BLOCK = re.compile(r"(?ms)^" + re.escape(BEGIN) + r"\n.*?^" + re.escape(END) + r"(?=\n|\Z)")
FQDN = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+\Z")


def addresses(resolver, name):
    reply = subprocess.run(
        ["/usr/bin/dig", "-4", f"@{resolver}", name + ".", "A", "+time=3", "+tries=1",
         "+noall", "+comments", "+answer"],
        text=True,
        capture_output=True,
        timeout=6,
        check=True,
    ).stdout
    if not re.search(r"\bstatus: NOERROR,", reply):
        raise ValueError(f"{name}: unsuccessful DNS response")

    records = {}
    for line in reply.splitlines():
        if not line or line.startswith(";"):
            continue
        owner, _ttl, rrclass, kind, value = line.split()
        if rrclass == "IN" and kind in ("CNAME", "A"):
            records.setdefault(owner.lower().rstrip("."), []).append((kind, value))

    owner = name
    seen = set()
    while owner not in seen and len(seen) < 12:
        seen.add(owner)
        values = records.get(owner, [])
        if len(values) == 1 and values[0][0] == "CNAME":
            owner = values[0][1].lower().rstrip(".")
            continue
        if not values or any(kind != "A" for kind, _ in values):
            break
        ips = {ipaddress.IPv4Address(value) for _, value in values}
        if any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in ips):
            raise ValueError(f"{name}: answer includes a non-public IPv4 address")
        return ips
    raise ValueError(f"{name}: no usable A records in the answer")


def render_block(settings):
    resolver = str(ipaddress.IPv4Address(settings["resolver"]))
    repos = settings["repositories"]
    if not isinstance(repos, list) or not repos:
        raise ValueError("Provide a nonempty repository list")

    by_port = {}
    cache = {}
    for repo in repos:
        name, port = repo["fqdn"], repo["port"]
        if (not isinstance(name, str) or len(name) > 253 or not FQDN.fullmatch(name)
                or type(port) is not int or port not in (80, 443)):
            raise ValueError("Repository entries require a lowercase FQDN and TCP port 80 or 443")
        if name not in cache:
            cache[name] = addresses(resolver, name)
        by_port.setdefault(port, set()).update(cache[name])

    lines = [BEGIN, SETTINGS + json.dumps(settings, sort_keys=True, separators=(",", ":"))]
    for port, ips in sorted(by_port.items()):
        lines += ["", f"[IPSET package_tcp_{port}]"]
        lines.extend(f"{ip}/32" for ip in sorted(ips))
    return "\n".join([*lines, END])


def owned_contents(path):
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Native firewall policy must be a regular file")
    if not path.exists():
        return ""
    content = path.read_text()
    if not content.startswith(OWNER + "\n"):
        raise ValueError("Native firewall policy is owned by another tool or operator")
    return content


def refreshed_policy(current):
    if BEGIN not in current and END not in current:
        return current
    matches = list(BLOCK.finditer(current))
    if len(matches) != 1 or current.count(BEGIN) != 1 or current.count(END) != 1:
        raise ValueError("Expected one managed repository block")
    match = matches[0]
    metadata = match[0].splitlines()[1]
    if not metadata.startswith(SETTINGS):
        raise ValueError("Managed repository block lacks DNS settings")
    updated = render_block(json.loads(metadata[len(SETTINGS):]))
    return current[:match.start()] + updated + current[match.end():]


def publish(path, current, desired, backup=False):
    if desired == current:
        print("UNCHANGED")
        return
    if owned_contents(path) != current:
        raise ValueError("Firewall policy changed during reconciliation")
    if backup and current:
        BACKUPS.mkdir(mode=0o700, exist_ok=True)
        if BACKUPS.is_symlink() or BACKUPS.stat().st_uid != 0 or BACKUPS.stat().st_mode & 0o077:
            raise ValueError("Firewall policy backup directory is not private")
        with tempfile.NamedTemporaryFile(mode="w", dir=BACKUPS, prefix=path.name + "-",
                                         delete=False) as copy:
            copy.write(current)
    subprocess.run(
        ["/usr/bin/perl", "-MPVE::Tools=file_set_contents", "-e",
         "local $/; file_set_contents($ARGV[0], scalar <STDIN>, 0640);", str(path)],
        input=desired, text=True, timeout=10, check=True,
    )
    print("CHANGED")


def main(mode, node=None, expected_host_sha256=None):
    if mode == "resolve":
        print(render_block(json.load(sys.stdin)))
        return
    path = POLICY
    if mode in ("preview-host", "publish-host"):
        if node != socket.gethostname().split(".")[0] or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9-]*", node):
            raise ValueError("Host firewall node does not match the local hostname")
        path = Path("/etc/pve/nodes") / node / "host.fw"
        mode = mode.removesuffix("-host")
    if mode == "preview":
        desired = sys.stdin.read()
        current = owned_contents(path)
        print("CHANGED" if current != desired else "UNCHANGED")
        if current != desired:
            sys.stdout.writelines(difflib.unified_diff(
                current.splitlines(keepends=True), desired.splitlines(keepends=True),
                fromfile=str(path) + " (current)", tofile=str(path) + " (candidate)",
            ))
        return
    if mode not in ("publish", "refresh") or Path("/etc/pve/corosync.conf").exists():
        raise ValueError("This operation requires a standalone Proxmox node")
    with LOCK.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current = owned_contents(path)
        desired = sys.stdin.read() if mode == "publish" else refreshed_policy(current)
        if expected_host_sha256 is not None and current != desired:
            if hashlib.sha256(current.encode("utf-8")).hexdigest() != expected_host_sha256:
                raise ValueError("Host firewall changed after candidate compilation")
        if (mode == "publish" or desired) and not desired.startswith(OWNER + "\n"):
            raise ValueError("Candidate firewall policy lacks the role ownership marker")
        publish(path, current, desired, backup=mode == "publish")


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(f"Repository firewall update failed: {error}")
