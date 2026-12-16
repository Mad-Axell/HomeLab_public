#!/usr/bin/python3
"""Convert one Jellyfin root filesystem using a verified Proxmox backup."""

import argparse
import fcntl
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import time


def run(*arguments, capture=False, timeout=60):
    return subprocess.run(arguments, check=True, stdout=subprocess.PIPE if capture else None,
                          text=True, timeout=timeout)


def config(vmid):
    return dict(line.split(": ", 1) for line in run("pct", "config", vmid, capture=True).stdout.splitlines()
                if ": " in line and not line.startswith("#"))


def stopped(vmid):
    return run("pct", "status", vmid, capture=True).stdout.strip() == "status: stopped"


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def backup(vmid, directory):
    run("vzdump", vmid, "--mode", "stop", "--compress", "zstd", "--dumpdir", str(directory),
        "--remove", "0", timeout=600, capture=True)
    archives = list(directory.glob(f"vzdump-lxc-{vmid}-*.tar.zst"))
    check(len(archives) == 1, "The backup did not produce exactly one expected archive")
    archive = archives[0]
    archive.chmod(0o600)
    run("zstd", "-q", "-t", str(archive), timeout=180)
    required = {"etc/jellyfin/system.xml", "etc/jellyfin/encoding.xml", "var/lib/jellyfin/data/jellyfin.db"}
    with subprocess.Popen(["zstd", "-q", "-dc", str(archive)], stdout=subprocess.PIPE) as stream:
        with tarfile.open(fileobj=stream.stdout, mode="r|") as files:
            for entry in files:
                if entry.isfile() and entry.size:
                    required.discard(entry.name.removeprefix("./"))
        # Consume any archive padding so the decoder can exit normally.
        while stream.stdout.read(1024 * 1024):
            pass
        check(stream.wait(timeout=60) == 0, "Could not read the backup archive")
    check(not required, "The backup does not contain all Jellyfin configuration and database files")
    with archive.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    checksum = directory / "SHA256SUMS"
    checksum.write_text(f"{digest}  {archive.name}\n", encoding="ascii")
    checksum.chmod(0o600)
    print(f"Verified rollback backup {archive}", flush=True)
    return archive


def retire_guest_mount(vmid, source, guest_path, credentials):
    run("pct", "mount", vmid)
    root = Path("/var/lib/lxc") / vmid / "rootfs"
    try:
        run("findmnt", "--mountpoint", str(root), capture=True)
        fstab = root / "etc/fstab"
        conf = root / "etc/systemd/system/jellyfin.service.d/media.conf"
        past_credentials = root / credentials.lstrip("/")
        for path in (fstab, conf, past_credentials):
            check(path.resolve() == path, f"Unexpected path in restored guest: {path.name}")
        lines = fstab.read_text(encoding="utf-8").splitlines(keepends=True)
        selected = [line for line in lines if line.split()[:3] == [source, guest_path, "cifs"]]
        check(len(selected) == 1, "Could not identify the old guest CIFS mount")
        fstab.write_text("".join(line for line in lines if line != selected[0]), encoding="utf-8")
        past_credentials.unlink(missing_ok=True)
        if conf.exists():
            lines = conf.read_text(encoding="utf-8").splitlines(keepends=True)
            conf.write_text("".join(line for line in lines if not line.startswith("BindReadOnlyPaths=")), encoding="utf-8")
    finally:
        run("pct", "unmount", vmid)


def await_jellyfin(vmid, retry_start=False):
    expires = time.monotonic() + 85
    next_start = time.monotonic() + 8
    while time.monotonic() < expires:
        try:
            response = run("pct", "exec", vmid, "--", "curl", "-fs", "--max-time", "3",
                           "http://127.0.0.1:8096/health", capture=True, timeout=8)
            if response.stdout.strip() == "Healthy":
                return
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            pass
        if retry_start and time.monotonic() > next_start:
            run("pct", "exec", vmid, "--", "systemctl", "start", "--no-block", "jellyfin.service", timeout=10)
            next_start = time.monotonic() + 8
        time.sleep(2)
    raise RuntimeError("The Jellyfin health endpoint did not become ready")


def verify_candidate(args):
    current = config(args.vmid)
    check(current.get("unprivileged") == "1", "The restored container is not unprivileged")
    check(current.get("mp0") == args.mount, "The restored container has an unexpected media bind")
    device, *options = current.get("dev0", "").split(",")
    check(device.removeprefix("path=") == args.render and f"gid={args.render_gid}" in options,
          "The restored container has an unexpected render device")
    run("pct", "exec", args.vmid, "--", "test", "!", "-e", "/dev/dri/card0")
    run("pct", "exec", args.vmid, "--", "runuser", "-u", "jellyfin", "--",
        "/usr/lib/jellyfin-ffmpeg/vainfo", "--display", "drm", "--device", args.render, capture=True)
    await_jellyfin(args.vmid)


def restore(args, archive, storage, unprivileged, *options):
    run("pct", "restore", args.vmid, str(archive), "--force", "1", "--storage", storage,
        "--unprivileged", unprivileged, "--start", "0", *options, timeout=600, capture=True)


def add_host_guard(args):
    conf = Path(f"/etc/pve/lxc/{args.vmid}.conf")
    current = conf.read_text(encoding="utf-8")
    check("lxc.hook.pre-start:" not in current, "A different pre-start guard is already configured")
    with conf.open("a", encoding="utf-8") as stream:
        stream.write(f"lxc.hook.pre-start: {args.verifier}\n")


def convert(args):
    original = config(args.vmid)
    check(original.get("hostname") == args.hostname and "lock" not in original, "Unexpected or locked guest")
    run("timeout", "--kill-after=1", "5", args.verifier)
    check(stat.S_ISCHR(Path(args.render).stat().st_mode), "Render path is not a character device")
    if original.get("unprivileged") == "1":
        if not args.check:
            verify_candidate(args)
        print("ALREADY UNPRIVILEGED")
        return
    check(not any(re.fullmatch(r"(?:mp|dev|unused)\d+", key) for key in original),
          "Expected a single root filesystem without attached data devices")
    check(not stopped(args.vmid), "Expected Jellyfin to be running before conversion")
    check(shutil.disk_usage(args.backup_base).free >= 20 * 1024 ** 3, "Insufficient local backup space")
    if args.check:
        print("READY FOR VERIFIED BACKUP AND RESTORE")
        return

    storage = original["rootfs"].split(":", 1)[0].removeprefix("volume=")
    boot = original.get("onboot", "0")
    archive = None
    replaced = False
    directory = Path(tempfile.mkdtemp(prefix=f"jellyfin-ct{args.vmid}-restore-", dir=args.backup_base))
    try:
        run("pct", "shutdown", args.vmid, "--timeout", "45", timeout=60)
        check(stopped(args.vmid), "Guest failed to shut down before the backup")
        archive = backup(args.vmid, directory)
        replaced = True
        # With fast restore PVE derives the root disk from the archive.
        restore(args, archive, storage, "1", "--onboot", "0", "--features", "nesting=1")
        retire_guest_mount(args.vmid, args.source, args.guest_path, args.credentials)
        run("pct", "set", args.vmid, "--mp0", args.mount, "--dev0",
            f"{args.render},gid={args.render_gid},mode=0660,uid=0")
        add_host_guard(args)
        run("pct", "start", args.vmid)
        verify_candidate(args)
        run("pct", "set", args.vmid, "--onboot", boot)
    except BaseException:
        if replaced:
            if not stopped(args.vmid):
                run("pct", "shutdown", args.vmid, "--timeout", "30", timeout=45)
            check(stopped(args.vmid), "Candidate is still running; rollback backup is retained")
            restore(args, archive, storage, "0")
        if stopped(args.vmid):
            run("pct", "start", args.vmid)
            await_jellyfin(args.vmid, retry_start=True)
            print("The original Jellyfin container is healthy", flush=True)
        raise
    print("CONVERTED AND VERIFIED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("vmid", "hostname", "host-path", "guest-path", "source", "verifier",
                     "render", "render-gid", "credentials", "backup-base"):
        parser.add_argument(f"--{argument}", required=True)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    check(args.vmid.isdecimal(), "Invalid container ID")
    args.mount = f"{args.host_path},mp={args.guest_path},ro=1"
    if args.check:
        convert(args)
        return
    with open(f"/run/lock/jellyfin-lxc-{args.vmid}.lock", "a", encoding="ascii") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        convert(args)


if __name__ == "__main__":
    main()
