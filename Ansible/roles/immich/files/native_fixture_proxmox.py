#!/usr/bin/python3
"""Run the Docker storage fixture in a dedicated networkless Proxmox guest."""

import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import unquote


HOSTNAME = "immich-native-fixture"
GUEST_PATH = "/opt/immich-fixture"
PACKAGES = ("docker-ce.deb", "docker-ce-cli.deb", "containerd.io.deb", "docker-compose-plugin.deb", "SHA256SUMS")
IMAGES = ("immich-server.tar", "immich-machine-learning.tar", "immich-fixture-postgres.tar",
          "immich-fixture-valkey.tar", "SHA256SUMS", "immich-models.tar", "MODELS-SHA256SUMS")


def command(*args, check=True, timeout=40):
    return subprocess.run(args, check=check, timeout=timeout, text=True, capture_output=True)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def config(vmid):
    result = command("pct", "config", vmid, check=False)
    if result.returncode:
        require("does not exist" in result.stderr, result.stderr)
        return None
    return dict(line.split(": ", 1) for line in result.stdout.splitlines()
                if ": " in line and not line.startswith("#"))


def make_guest(args, data):
    pools = json.loads(command("pvesh", "get", "/pools", "--output-format", "json").stdout)
    if not any(pool["poolid"] == args.pool for pool in pools):
        command("pvesh", "create", "/pools", "--poolid", args.pool, "--comment", "Isolated service fixtures")
    now = datetime.now(timezone.utc)
    expires = now + timedelta(hours=args.ttl)
    note = (f"owner={args.owner}\npurpose=immich-native-fixture\n"
            f"created_at={now.isoformat()}\nexpires_at={expires.isoformat()}")
    result = command(
        "pct", "create", args.vmid, args.template, "--rootfs", f"{args.storage}:8",
        "--unprivileged", "1", "--features", "nesting=1,keyctl=1", "--pool", args.pool,
        "--memory", "2048", "--swap", "0", "--cores", "1", "--cpuunits", "50",
        "--hostname", HOSTNAME, "--onboot", "0", "--tags", "sandbox", "--description", note,
        "--mp0", f"{data},mp=/mnt/immich", check=False, timeout=240,
    )
    require(result.returncode == 0, result.stdout + result.stderr)
    print(f"CREATED isolated CT {args.vmid}; expires {expires.isoformat()}", flush=True)


def verify_guest(args, current, data):
    require(current["hostname"] == HOSTNAME and current.get("unprivileged") == "1"
            and current.get("onboot") == "0", "Existing fixture guest has an unexpected identity or boot mode")
    require(not any(key.startswith("net") and key[3:].isdigit() for key in current), "Fixture guest has a NIC")
    require(current.get("mp0") == f"{data},mp=/mnt/immich", "Fixture bind is different from the synthetic directory")
    require(set(key for key in current if key.startswith("mp") and key[2:].isdigit()) == {"mp0"},
            "The fixture has additional mount points")
    require(not any(key.startswith("dev") and key[3:].isdigit() for key in current), "Fixture has a host device")
    require("sandbox" in current.get("tags", "").split(";"), "Fixture tag is missing")
    guest = json.loads(command("pvesh", "get", f"/pools/{args.pool}", "--output-format", "json").stdout)
    require(any(str(member.get("vmid")) == args.vmid for member in guest["members"]), "Fixture pool does not match")
    description = unquote(current["description"])
    expiry = next(line.split("=", 1)[1] for line in description.splitlines() if line.startswith("expires_at="))
    require(datetime.fromisoformat(expiry) > datetime.now(timezone.utc), "Fixture lease has expired")


def guest_terminal(vmid):
    for _ in range(20):
        if command("pct", "exec", vmid, "--", "test", "-x", "/usr/bin/python3", check=False, timeout=4).returncode == 0:
            return
        time.sleep(1)
    raise RuntimeError("The offline guest did not provide its Debian Python runtime")


def test_guest(args, staging):
    command("pct", "start", args.vmid, timeout=75)
    try:
        guest_terminal(args.vmid)
        command("pct", "exec", args.vmid, "--", "mkdir", "-p", f"{GUEST_PATH}/packages")
        for name in PACKAGES:
            command("pct", "push", args.vmid, str(staging / name), f"{GUEST_PATH}/packages/{name}", timeout=90)
        command("pct", "push", args.vmid, str(staging / "native_fixture_guest.py"), f"{GUEST_PATH}/test.py")
        command("pct", "push", args.vmid, str(staging / "storage_controller.py"), f"{GUEST_PATH}/storage_controller.py")
        flags = []
        if args.application:
            command("pct", "push", args.vmid, str(staging / "native_fixture_application.py"),
                    f"{GUEST_PATH}/native_fixture_application.py")
            command("pct", "exec", args.vmid, "--", "mkdir", "-p", f"{GUEST_PATH}/images")
            for name in IMAGES:
                command("pct", "push", args.vmid, str(staging / "images" / name),
                        f"{GUEST_PATH}/images/{name}", timeout=160)
            flags.append("--application")
        check = command("pct", "exec", args.vmid, "--", "/usr/bin/python3", "-u",
                        f"{GUEST_PATH}/test.py", *flags, check=False, timeout=600 if flags else 360)
        print(check.stdout, end="", flush=True)
        require(check.returncode == 0, check.stderr or "The isolated Docker fixture failed")
    finally:
        result = command("pct", "shutdown", args.vmid, "--timeout", "25", check=False, timeout=40)
        if result.returncode:
            command("pct", "stop", args.vmid, timeout=30)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("vmid", "pool", "template", "storage", "staging", "owner"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--ttl", type=int, required=True)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--application", action="store_true")
    args = parser.parse_args()
    require(args.vmid.isdecimal(), "Invalid fixture VMID")
    require(483 <= int(args.vmid) <= 499, "Use a temporary VMID reserved for the sandbox")
    require(1 <= args.ttl <= 24, "The fixture lease must be bounded")
    staging = Path(args.staging)
    require(staging.resolve() == staging, "Staging path is not canonical")
    data = staging / "synthetic"
    current = config(args.vmid)
    if current:
        verify_guest(args, current, data)
        require(command("pct", "status", args.vmid).stdout.strip() == "status: stopped", "Fixture guest is already running")
    if args.check:
        print("PASS fixture identity and isolated resources")
        return
    subprocess.run(["sha256sum", "--check", "SHA256SUMS"], cwd=staging, check=True, timeout=45)
    data.mkdir(mode=0o700, exist_ok=True)
    require(data.resolve() == data and not os.path.ismount(data), "Synthetic fixture path is redirected")
    os.chown(data, 100000, 100000)
    marker = data / ".homelab-storage-id"
    require(not marker.is_symlink(), "Unexpected symlink in the synthetic fixture")
    if not marker.exists():
        marker.write_text("sandbox-immich:fixture\n", encoding="ascii")
        os.chown(marker, 100000, 100000)
    require(marker.read_text(encoding="ascii").strip() == "sandbox-immich:fixture", "Unexpected fixture marker")
    if not current:
        make_guest(args, data)
        verify_guest(args, config(args.vmid), data)
    if not args.application:
        test_guest(args, staging)
        return
    subprocess.run(["sha256sum", "--check", "SHA256SUMS", "MODELS-SHA256SUMS"],
                   cwd=staging / "images", check=True, timeout=120)
    current = config(args.vmid)
    original = current["memory"]
    available = int(next(line.split()[1] for line in Path("/proc/meminfo").read_text().splitlines()
                         if line.startswith("MemAvailable:")))
    require(available > 12 * 1024 * 1024, "The offline application fixture needs 12 GiB available on the host")
    command("pct", "set", args.vmid, "--memory", "4096")
    try:
        test_guest(args, staging)
    finally:
        command("pct", "set", args.vmid, "--memory", original)


if __name__ == "__main__":
    main()
