"""Enroll one staged NoCloud VM. Never stop or recreate an existing guest."""
import fcntl
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time

cfg = json.load(sys.stdin)
apply = cfg["apply"]
vm, ctrl = (str(int(cfg[k])) for k in ("vm", "controller"))
addr, src, admin, dns, gw = (str(ipaddress.IPv4Address(cfg[k])) for k in ("ip", "src", "admin", "dns", "gw"))
bridge = cfg["bridge"]
mac = cfg["mac"].upper()
port = int(cfg["port"])
key = cfg["key"].strip()
fwdir = Path("/etc/pve/firewall")
pin = Path("/var/lib") / ("ansible-enroll-" + vm + ".fingerprint")
mark = "# Managed by Ansible: proxmox_vm_enroll"
actions = []


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def run(*args, data=None, timeout=70):
    p = subprocess.run(args, input=data, capture_output=True, timeout=timeout, text=True)
    require(p.returncode == 0, "Failed: " + " ".join(args[:2]) + " rc=" + str(p.returncode))
    return p.stdout.strip()


def options(text):
    return dict(line.split(": ", 1) for line in text.splitlines() if ": " in line and not line.startswith("#"))


def publish(path, expected, new):
    require(not path.is_symlink() and (path.read_text() if path.exists() else None) == expected,
            "Concurrent firewall change")
    run("perl", "-MPVE::Tools=file_set_contents", "-e",
        'local $/; my $s=<STDIN>; file_set_contents($ARGV[0],$s);', str(path), data=new)
    require(path.read_text() == new, "Firewall write mismatch")


def verify_firewall():
    require("enabled/running" in run("pve-firewall", "status"), "PVE firewall is not running")
    compiled = subprocess.run(["pve-firewall", "compile"], capture_output=True, text=True, timeout=30)
    require(compiled.returncode == 0 and not re.search("error|warning|failed", compiled.stderr, re.I),
            "Native compilation error")


def first_boot():
    args = ["qm", "set", vm, "--ciuser", cfg["login"]]
    with tempfile.NamedTemporaryFile(mode="w") as f:
        f.write(key + "\n")
        f.flush()
        run("ssh-keygen", "-lf", f.name)
        run(*args, "--sshkeys", f.name)
    run("qm", "cloudinit", "update", vm)
    run("qm", "start", vm)
    actions.append("start")
    # Read only the cloud-init host fingerprint, never store the console stream.
    with socket.socket(socket.AF_UNIX) as tty:
        tty.settimeout(2)
        tty.connect("/run/qemu-server/" + vm + ".serial0")
        until = time.monotonic() + 260
        buf = b""
        while time.monotonic() < until:
            try:
                chunk = tty.recv(8192)
            except TimeoutError:
                continue
            require(chunk, "Serial console disconnected")
            buf = (buf + chunk)[-65536:]
            m = re.search(rb"256 (SHA256:[a-zA-Z0-9+/]{43}) [^\r\n]*\(ED25519\)", buf)
            if m:
                with pin.open("x") as f:
                    f.write(m[1].decode() + "\n")
                return
    raise ValueError("No console ED25519 fingerprint, link remains down")


def main():
    require(100 <= int(vm) <= 999999999 and vm != ctrl and 0 < port < 65536, "Invalid VM or UI port")
    require(re.fullmatch(r"[a-zA-Z0-9._-]+", bridge) and re.fullmatch(r"([0-9A-F]{2}:){5}[0-9A-F]{2}", mac),
            "Invalid interface")
    require(re.fullmatch(r"[a-z_][a-z0-9_-]*", cfg["login"]) and "\n" not in key
            and key.startswith(("ssh-ed25519 ", "ssh-rsa ")), "Invalid cloud user or public key")
    require(socket.gethostname().split(".")[0] == cfg["node"], "Wrong node")
    v = options(run("qm", "config", vm))
    n = "virtio=" + mac + ",bridge=" + bridge + ",firewall=1"
    require(v.get("name") == cfg["name"] and v.get("net0") in (n, n + ",link_down=1", n + ",link_down=0")
            and not any(re.fullmatch(r"net[1-9]\d*", k) for k in v) and "lock" not in v
            and "cicustom" not in v and v.get("onboot", "0") == "0" and "serial0" in v
            and v.get("ipconfig0") == f'ip={addr}/{int(cfg["prefix"])},gw={gw}'
            and v.get("nameserver") == dns and v.get("ciupgrade") == "0"
            and v.get("scsi0", "").endswith("size=" + cfg["disk"]) and "cloudinit" in v.get("ide2", ""),
            "Staged VM identity, disk, cloud-init or network mismatch")
    control = options(run("pct", "config", ctrl))["net0"]
    require("ip=" + src + "/" in control and "firewall=1" in control, "Unexpected controller address")
    stopped = run("qm", "status", vm) == "status: stopped"
    down = "link_down=1" in v["net0"]
    require(not pin.is_symlink() and (not stopped or (down and not pin.exists())), "Not a fresh stopped VM")
    require(stopped or pin.is_file(), "Running VM has no enrolled fingerprint")
    confirm = fwdir / (ctrl + ".fw")
    guest = fwdir / (vm + ".fw")
    old = guest.read_text() if guest.exists() else None
    incoming = f"IN ACCEPT -i net0 -source {src}/32 -dest {addr}/32 -p tcp -dport 22"
    candidate = f"""{mark}
[OPTIONS]
enable: 1
dhcp: 0
ndp: 0
radv: 0
macfilter: 1
ipfilter: 1
policy_in: DROP
policy_out: DROP

[IPSET ipfilter-net0]
{addr}/32

[RULES]
{incoming}
IN ACCEPT -i net0 -source {admin}/32 -dest {addr}/32 -p tcp -dport {port}
IN DROP
OUT ACCEPT -i net0 -source {addr}/32 -dest {dns}/32 -p udp -dport 53
OUT ACCEPT -i net0 -source {addr}/32 -dest {dns}/32 -p tcp -dport 53
OUT ACCEPT -i net0 -source {addr}/32 -dest {gw}/32 -p udp -dport 123
OUT DROP
"""
    if cfg["recovery"] is not None:
        recovery = str(ipaddress.IPv4Address(cfg["recovery"]))
        require(recovery not in (addr, src, admin), "Duplicate recovery source")
        permit = f"IN ACCEPT -i net0 -source {recovery}/32 -dest {addr}/32 -p tcp -dport {port}"
        candidate = candidate.replace("\nIN DROP\n", f"\n{permit}\nIN DROP\n")
    peers = cfg.get("peers", {})
    permits, active = [], []
    subnet = ipaddress.IPv4Network(f"{addr}/{cfg['prefix']}", strict=False)
    temporary = peers.get("temporary", {})
    ssh = peers.get("bootstrap_ssh", {})
    outbound = []
    if peers:
        require(set(peers) - {"temporary", "bootstrap_ssh", "scraper"} == {"sources", "services"} and peers["sources"] and peers["services"],
                "Missing peer addresses or ports")
        for value in peers["sources"]:
            peer = ipaddress.IPv4Address(value)
            require(peer in subnet and peer not in (subnet.network_address, subnet.broadcast_address)
                    and str(peer) not in (src, admin, addr, dns, gw, cfg["recovery"]), "Invalid peer")
            for proto, number in peers["services"].items():
                require(proto in ("tcp", "udp") and type(number) is int and 0 < number < 65536
                        and number not in (22, port), "Invalid peer service")
                permits.append(f"IN ACCEPT -i net0 -source {peer}/32 -dest {addr}/32 -p {proto} -dport {number}")
                active.append(f"-A tap{vm}i0-IN -s {peer}/32 -d {addr}/32 -p {proto} -m {proto} --dport {number} -j ACCEPT")
        require(len(set(permits)) == len(permits), "Duplicate peer")
    extended = candidate.replace("IN DROP\n", "\n".join(permits + ["IN DROP\n"]))
    allowed = (candidate, extended)
    forbidden = []
    scraper = peers.get("scraper")
    if scraper is not None:
        require(cfg.get("peers_only") and set(scraper) == {"source", "state"}
                and scraper["state"] in ("present", "absent", "preserve"), "Invalid scraper policy")
        source = ipaddress.IPv4Address(scraper["source"])
        require(source not in subnet and source.is_private and not source.is_reserved
                and not source.is_loopback and not source.is_link_local and not source.is_unspecified
                and str(source) not in (admin, cfg["recovery"]), "Invalid scraper source")
        rule = f"IN ACCEPT -i net0 -source {source}/32 -dest {addr}/32 -p tcp -dport 9100"
        line = f"-A tap{vm}i0-IN -s {source}/32 -d {addr}/32 -p tcp -m tcp --dport 9100 -j ACCEPT"
        staged = extended.replace("IN DROP\n", rule + "\nIN DROP\n")
        if scraper["state"] == "preserve":
            if rule in (old or "").splitlines():
                extended = staged
                allowed = (extended,)
                active.append(line)
        else:
            require(not temporary and not ssh, "Do not combine firewall transitions")
            allowed = (extended, staged)
            if scraper["state"] == "present":
                extended = staged
                active.append(line)
            else:
                forbidden.append(line)
    if temporary:
        require(cfg.get("peers_only") and set(temporary) == {"source", "state"}
                and temporary["state"] in ("present", "absent"), "Invalid temporary permit")
        peer = ipaddress.IPv4Address(temporary["source"])
        require(peer not in subnet and peer.is_private and not peer.is_reserved
                and not peer.is_loopback and not peer.is_link_local and not peer.is_unspecified
                and str(peer) not in (src, admin, dns, gw, cfg["recovery"]), "Invalid temporary source")
        extra = []
        for proto, number in peers["services"].items():
            extra.append(f"IN ACCEPT -i net0 -source {peer}/32 -dest {addr}/32 -p {proto} -dport {number}")
            line = f"-A tap{vm}i0-IN -s {peer}/32 -d {addr}/32 -p {proto} -m {proto} --dport {number} -j ACCEPT"
            (active if temporary["state"] == "present" else forbidden).append(line)
        staged = extended.replace("IN DROP\n", "\n".join(extra + ["IN DROP\n"]))
        allowed = (extended, staged)
        if temporary["state"] == "present":
            extended = staged
    if ssh:
        require(cfg.get("peers_only") and set(ssh) == {"destination", "state"}
                and ssh["state"] in ("present", "absent") and ssh["destination"] in peers["sources"],
                "Invalid bootstrap SSH peer")
        dest = str(ipaddress.IPv4Address(ssh["destination"]))
        rule = f"OUT ACCEPT -i net0 -source {addr}/32 -dest {dest}/32 -p tcp -dport 22"
        line = f"-A tap{vm}i0-OUT -s {addr}/32 -d {dest}/32 -p tcp -m tcp --dport 22 -g PVEFW-SET-ACCEPT-MARK"
        (outbound if ssh["state"] == "present" else forbidden).append(line)
        staged = extended.replace("\nOUT DROP\n", f"\n{rule}\nOUT DROP\n")
        allowed = (extended, staged)
        if ssh["state"] == "present":
            extended = staged
    if cfg.get("peers_only"):
        require(permits and not stopped and not down and old in allowed
                and run("qm", "status", vm) == "status: running"
                and re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", pin.read_text().strip()),
                "Expected running enrolled VM with base or complete policy")
        verify_firewall()
        if old != extended:
            for value in ([] if temporary or ssh or (scraper and scraper["state"] != "preserve") else peers["sources"]):
                run("arping", "-D", "-c", "2", "-w", "3", "-I", bridge, value)
            actions.append("peer permits")
        if apply or not actions:
            try:
                if apply and actions:
                    publish(guest, old, extended)
                    verify_firewall()
                for _ in range(15):
                    lines = run("iptables-save", "-t", "filter").splitlines()
                    drop = lines.index(f"-A tap{vm}i0-IN -j DROP")
                    out_drop = lines.index(f"-A tap{vm}i0-OUT -j DROP") if ssh else 0
                    if (all(line in lines[:drop] for line in active)
                            and all(line in lines[:out_drop] for line in outbound)
                            and not set(forbidden).intersection(lines)):
                        break
                    time.sleep(1)
                else:
                    raise ValueError("Missing live VM peer rules")
                require(guest.read_text() == extended, "Concurrent firewall change")
            except Exception:
                if apply and actions and ssh.get("state") != "absent" and guest.read_text() == extended:
                    publish(guest, extended, old)
                    verify_firewall()
                raise
        print("changed" if actions else "unchanged")
        return
    require(old in (candidate, extended) or (old is None and stopped), "Unmanaged or changed VM firewall")
    if old == extended:
        candidate = extended
    before = confirm.read_text()
    rule = f"OUT ACCEPT -i net0 -source {src}/32 -dest {addr}/32 -p tcp -dport 22"
    anchor = "\nOUT DROP -i net0 -dest 10.0.0.0/8\n"
    require(before.startswith("# Managed by Ansible: proxmox_lxc_firewall") and before.count(anchor) == 1
            and "policy_out: DROP" in before and "enable: 1" in before, "Unexpected controller policy")
    after = before if rule in before.splitlines() else before.replace(anchor, "\n" + rule + anchor)
    verify_firewall()
    if down:
        run("arping", "-D", "-c", "3", "-w", "5", "-I", bridge, addr)
    if old != candidate:
        actions.append("VM ACL")
    if before != after:
        actions.append("controller SSH")
    if down:
        actions.append("link")
    if apply:
        if old is None:
            publish(guest, None, candidate)
        if before != after:
            publish(confirm, before, after)
        try:
            verify_firewall()
        except Exception:
            if before != after:
                publish(confirm, after, before)
            raise
        if stopped:
            first_boot()
        fingerprint = pin.read_text().strip()
        require(re.fullmatch(r"SHA256:[A-Za-z0-9+/]{43}", fingerprint), "Invalid enrollment pin")
        if down:
            verify_firewall()
            require(guest.read_text() == candidate and confirm.read_text() == after, "Firewall drift")
            run("qm", "set", vm, "--net0", n)
            require("link_down=1" not in options(run("qm", "config", vm, "--current", "1"))["net0"],
                    "NIC is still disconnected")
        print(fingerprint)
    print("changed" if actions else "unchanged")


try:
    if apply:
        lock = open("/run/lock/ansible-enroll-" + vm + ".lock", "a")
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    main()
except Exception as exc:
    sys.exit("Enrollment stopped: " + str(exc)[:155])
