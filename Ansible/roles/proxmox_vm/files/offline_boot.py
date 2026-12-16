#!/usr/bin/python3
"""Verify a pinned appliance boot in a reserved, networkless Proxmox VM."""

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import unquote


def command(*args, timeout=30, check=True):
    return subprocess.run(args, check=check, timeout=timeout, text=True, capture_output=True)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def configuration(vmid):
    result = command("qm", "config", vmid, check=False)
    if result.returncode:
        require("does not exist" in result.stderr, result.stderr)
        return None
    fields = dict(line.split(": ", 1) for line in result.stdout.splitlines()
                  if ": " in line and not line.startswith("#"))
    fields["notes"] = unquote(fields.get("description", ""))
    return fields


def pool():
    return json.loads(command("pvesh", "get", "/pools/sandbox", "--output-format", "json").stdout)["members"]


def confirm_guest(vmid, config, name):
    require(config.get("name") == name and config.get("onboot") == "0"
            and "sandbox" in config.get("tags", "").split(";")
            and f"purpose={name}" in config["notes"], "Existing VM identity does not match the offline fixture")
    require(not any(re.fullmatch(r"(net|usb|hostpci|virtiofs)\d+", field) for field in config),
            "The offline fixture has an attached network or host device")
    expiry = next(line.split("=", 1)[1] for line in config["notes"].splitlines() if line.startswith("expires_at="))
    require(datetime.fromisoformat(expiry) > datetime.now(timezone.utc), "The offline guest lease has expired")
    require(any(str(member.get("vmid")) == vmid for member in pool()), "The guest is outside the sandbox pool")
    require(command("qm", "status", vmid).stdout.strip() == "status: stopped", "The offline VM is already running")


def create_guest(args, image):
    now = datetime.now(timezone.utc)
    notes = (f"owner=homelab\npurpose={args.name}\ncreated_at={now.isoformat()}\n"
             f"expires_at={(now + timedelta(hours=8)).isoformat()}")
    result = command(
        "qm", "create", args.vmid, "--name", args.name, "--pool", "sandbox", "--tags", "sandbox",
        "--description", notes, "--onboot", "0", "--memory", "4096", "--balloon", "0",
        "--cores", "2", "--cpuunits", "50", "--bios", "ovmf", "--machine", "q35", "--ostype", "l26",
        "--scsihw", "virtio-scsi-single", "--efidisk0", "local-lvm:0,efitype=4m,pre-enrolled-keys=0",
        "--scsi0", f"local-lvm:0,import-from={image},mbps=45", "--boot", "order=scsi0",
        "--agent", "enabled=1", "--serial0", "socket", check=False, timeout=240,
    )
    require(result.returncode == 0, result.stdout + result.stderr)
    print(f"CREATED isolated QEMU VM {args.vmid}", flush=True)


def verify_boot(args):
    command("qm", "start", args.vmid, timeout=90)
    try:
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            try:
                status = command("qm", "agent", args.vmid, "ping", timeout=10, check=False)
                if status.returncode == 0:
                    break
            except subprocess.TimeoutExpired:
                pass
            time.sleep(3)
        else:
            raise RuntimeError("The offline guest did not answer QEMU guest-agent ping")
        observed = json.loads(command("qm", "guest", "exec", args.vmid, "--", "cat", "/etc/os-release",
                                      timeout=30).stdout)
        info = observed.get("out-data", "")
        require(observed.get("exitcode") == 0 and args.os_release in info, "The guest OS release did not match")
        print(f"PASS QEMU guest agent reached the offline appliance ({args.os_release})", flush=True)
    finally:
        shutdown = command("qm", "shutdown", args.vmid, "--timeout", "30", timeout=40, check=False)
        if shutdown.returncode and command("qm", "status", args.vmid).stdout.strip() != "status: stopped":
            command("qm", "stop", args.vmid, timeout=35)
        require(command("qm", "status", args.vmid).stdout.strip() == "status: stopped", "The fixture did not stop")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("vmid", "name", "image", "sha256", "os-release"):
        parser.add_argument("--" + arg, required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    require(args.vmid.isdecimal() and 483 <= int(args.vmid) <= 499, "Use an approved temporary sandbox VMID")
    require(re.fullmatch(r"[a-z0-9][a-z0-9-]+", args.name) is not None, "Invalid VM name")
    image = Path(args.image)
    require(image.is_absolute() and image.resolve() == image and image.is_file(), "Invalid cached disk path")
    with image.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == args.sha256, "The disk checksum differs")
    current = configuration(args.vmid)
    if current:
        confirm_guest(args.vmid, current, args.name)
    for member in pool():
        if str(member.get("vmid")) == args.vmid or member.get("type") not in {"qemu", "lxc"}:
            continue
        manager = "qm" if member["type"] == "qemu" else "pct"
        status = command(manager, "status", str(member["vmid"])).stdout.strip()
        require(status == "status: stopped", "Another sandbox guest is running")
    available = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:")))
    require(available > 12 * 1024 * 1024, "Insufficient capacity for the offline appliance")
    if args.check:
        print("PASS offline image checksum, resource admission and guest identity")
        return
    if not current:
        create_guest(args, image)
        confirm_guest(args.vmid, configuration(args.vmid), args.name)
    verify_boot(args)


if __name__ == "__main__":
    main()
