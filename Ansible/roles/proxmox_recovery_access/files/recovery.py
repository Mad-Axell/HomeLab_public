"""Add exact TCP permits before existing terminal denies on classic PVE."""
import fcntl
import ipaddress
import json
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def run(*args, data=None):
    p = subprocess.run(args, input=data, capture_output=True, text=True, timeout=40)
    require(p.returncode == 0 and not p.stderr.strip(), "Failed " + " ".join(args[:2]))
    return p.stdout


def verify_source(source, mac):
    route, = json.loads(run("ip", "-j", "route", "get", source))
    require("gateway" not in route and route["dev"].startswith("vmbr"), "Source is not on-link")
    replies = run("arping", "-b", "-I", route["dev"], "-c", "3", "-w", "5", source)
    peers = re.findall(r"reply from (\S+) \[([0-9a-f:]+)\]", replies.lower())
    require(len(peers) == 3 and set(peers) == {(source, mac.lower())}, "Unconfirmed or duplicate source")
    return route


def plan(target, source, route, node):
    dest = str(ipaddress.IPv4Address(target["address"]))
    kind, port, vmid = target["kind"], target["port"], target["vmid"]
    require(target["node"] == node and dest != source, "Invalid destination")
    require(type(port) is int and 0 < port < 65536, "Invalid TCP port")
    if kind == "host":
        require(vmid is None and route["prefsrc"] == dest, "Wrong host address")
        path = Path("/etc/pve/local/host.fw")
        owner, interface, chain, action = "proxmox_host_firewall", "", "PVEFW-HOST-IN", "RETURN"
    else:
        require(kind in ("vm", "lxc") and type(vmid) is int and 100 <= vmid <= 999999999, "Invalid guest")
        vm = kind == "vm"
        config = run("qm" if vm else "pct", "config", str(vmid), "--current", "1")
        nic, = re.findall(r"^net0: (.*)$", config, re.M)
        require("firewall=1" in nic.split(",") and "bridge=" + route["dev"] in nic.split(","), "Wrong NIC")
        address = re.search(r"^ipconfig0: (.*)$", config, re.M)[1] if vm else nic
        require(re.search(r"(?:^|,)ip=" + re.escape(dest) + r"/[0-9]+(?:,|$)", address), "Wrong guest IP")
        path = Path(f"/etc/pve/firewall/{vmid}.fw")
        owner = "proxmox_vm_enroll" if vm else "proxmox_lxc_firewall"
        interface, action = " -i net0", "ACCEPT"
        chain = ("tap" if vm else "veth") + str(vmid) + "i0-IN"

    rule = f"IN ACCEPT{interface} -source {source}/32 -dest {dest}/32 -p tcp -dport {port}"
    before = path.read_text()
    lines = before.splitlines()
    require(not path.is_symlink() and lines[0] == "# Managed by Ansible: " + owner
            and "enable: 1" in lines and lines.count("[RULES]") == 1
            and lines.count("IN DROP") == 1 and lines.index("[RULES]") < lines.index("IN DROP"),
            "Unexpected firewall policy: " + path.name)
    matching = [line for line in lines if line.startswith("IN ") and f" -source {source}/32 " in line]
    require(not matching or (matching == [rule] and lines.index(rule) < lines.index("IN DROP")),
            "Conflicting or misplaced permit: " + path.name)
    after = before if matching else before.replace("\nIN DROP\n", "\n" + rule + "\nIN DROP\n")
    require(rule in after.splitlines(), "No insertion point")
    expected = f"-A {chain} -s {source}/32 -d {dest}/32 -p tcp -m tcp --dport {port} -j {action}"
    return path, before, after, rule, chain, expected


def publish(path, expected, candidate):
    require(path.read_text() == expected, "Concurrent change to " + path.name)
    run("perl", "-MPVE::Tools=file_set_contents", "-e",
        "local $/; my $s=<STDIN>; file_set_contents($ARGV[0],$s);", str(path), data=candidate)
    require(path.read_text() == candidate, "Write failed: " + path.name)


def active(plans, original=False):
    lines = run("iptables-save", "-t", "filter").splitlines()
    for path, before, after, rule, chain, expected in plans:
        deny = f"-A {chain} -j DROP"
        if deny not in lines:
            return False
        count = int(not original or before == after)
        if lines.count(expected) != count or (count and lines.index(expected) > lines.index(deny)):
            return False
    return True


def wait_live(plans, original=False):
    for _ in range(25):
        if active(plans, original):
            return
        time.sleep(1)
    raise RuntimeError("Runtime rules did not converge")


def main():
    cfg = json.load(sys.stdin)
    node = socket.gethostname().split(".")[0]
    require(node == cfg["node"] and type(cfg["apply"]) is bool, "Invalid scope")
    source = str(ipaddress.IPv4Address(cfg["source"]))
    route = verify_source(source, cfg["mac"])
    require("enabled/running" in run("pve-firewall", "status"), "Inactive firewall")
    run("pve-firewall", "compile")
    plans = [plan(item, source, route, node) for item in cfg["targets"]]
    require(plans and len({p[0] for p in plans}) == len(plans), "Expected one port per policy")
    require(active(plans, original=True), "Runtime differs from managed policy")
    changes = [p for p in plans if p[1] != p[2]]
    if not changes:
        print("OK")
        return
    print("CHANGED")
    for path, before, after, rule, *_ in changes:
        print(f"{path.name} + {rule}")
    if not cfg["apply"]:
        return
    backup = Path(tempfile.mkdtemp(prefix="pve-recovery-", dir="/var/backups"))
    print("Backup " + str(backup))
    for path, before, *_ in changes:
        (backup / path.name).write_text(before)
    touched = []
    try:
        for path, before, after, *_ in changes:
            touched.append((path, before, after))
            publish(path, before, after)
        run("pve-firewall", "compile")
        wait_live(plans)
    except Exception:
        failed = []
        for path, before, after in reversed(touched):
            try:
                if path.read_text() != before:
                    publish(path, after, before)
            except Exception:
                failed.append(path.name)
        require(not failed, "Review concurrent changes and backups: " + str(failed))
        wait_live(plans, original=True)
        raise


with open("/run/lock/ansible-pve-recovery.lock", "a") as lock:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    main()
