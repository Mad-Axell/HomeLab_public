#!/usr/bin/env python3
"""Verify the recording mount and optionally launch Frigate on the verified bind."""

import argparse
import os
import secrets
import subprocess
import sys
from pathlib import Path


def mountinfo_field(value):
    for character, escape in (("\\", r"\134"), (" ", r"\040"), ("\t", r"\011"), ("\n", r"\012")):
        value = value.replace(character, escape)
    return value


def verified_mount(path, filesystem, source, expected_root="/"):
    mounts = []
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        attributes, _, backing = line.partition(" - ")
        mount_id, _, _, root, target, options, *_ = attributes.split()
        if target == mountinfo_field(path):
            mounts.append((mount_id, root, options, backing.split()))
    if len(mounts) != 1:
        raise RuntimeError("expected one dedicated recording mount at the configured path")
    mount_id, root, options, (actual_filesystem, actual_source, super_options) = mounts[0]
    if (
        root != mountinfo_field(expected_root)
        or actual_filesystem != filesystem
        or actual_source != mountinfo_field(source)
    ):
        raise RuntimeError("recording mount backing does not match the configured filesystem and source")
    if "rw" not in options.split(",") or "rw" not in super_options.split(","):
        raise RuntimeError("recording mount is not writable")
    return mount_id


def require_mount(fd, mount_id):
    fields = Path(f"/proc/self/fdinfo/{fd}").read_text().splitlines()
    if f"mnt_id:\t{mount_id}" not in fields:
        raise RuntimeError("recording mount changed during verification")


def probe(path, filesystem, source, expected_root="/"):
    mount_id = verified_mount(path, filesystem, source, expected_root)
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root_fd = os.open(path, directory_flags)
    try:
        require_mount(root_fd, mount_id)
        try:
            os.mkdir(".homelab-health", mode=0o700, dir_fd=root_fd)
        except FileExistsError:
            pass
        probe_dir = os.open(".homelab-health", directory_flags, dir_fd=root_fd)
        try:
            require_mount(probe_dir, mount_id)
            nonce = secrets.token_hex(16).encode()
            name = ".frigate-start-" + nonce.decode()
            fd = os.open(name, os.O_CREAT | os.O_EXCL | os.O_RDWR | os.O_NOFOLLOW, 0o600, dir_fd=probe_dir)
            try:
                require_mount(fd, mount_id)
                with os.fdopen(fd, "w+b", closefd=False) as handle:
                    handle.write(nonce)
                    handle.flush()
                    os.fsync(handle.fileno())
                    handle.seek(0)
                    if handle.read(len(nonce) + 1) != nonce:
                        raise RuntimeError("recording mount did not return the probe data")
            finally:
                os.close(fd)
                os.unlink(name, dir_fd=probe_dir)
        finally:
            os.close(probe_dir)
    finally:
        os.close(root_fd)
    if verified_mount(path, filesystem, source, expected_root) != mount_id:
        raise RuntimeError("recording mount changed before application start")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--probe", action="store_true")
    mode.add_argument("--start", metavar="ENTRYPOINT")
    parser.add_argument("--root", default="/", help="Expected root within the backing filesystem")
    parser.add_argument("path")
    parser.add_argument("filesystem")
    parser.add_argument("source")
    args = parser.parse_args()
    try:
        if args.probe:
            probe(args.path, args.filesystem, args.source, args.root)
        else:
            mount_id = verified_mount(args.path, args.filesystem, args.source, args.root)
            if args.start:
                child = subprocess.Popen(
                    [
                        sys.executable, __file__, "--probe", "--root", args.root,
                        args.path, args.filesystem, args.source,
                    ]
                )
                try:
                    if child.wait(timeout=5):
                        raise RuntimeError("recording mount failed its I/O probe")
                except subprocess.TimeoutExpired:
                    child.kill()
                    raise RuntimeError("recording mount exceeded the five-second I/O deadline") from None
                if verified_mount(args.path, args.filesystem, args.source, args.root) != mount_id:
                    raise RuntimeError("recording mount was replaced during the startup probe")
                os.execv(args.start, [args.start])
    except (OSError, RuntimeError) as error:
        print(f"Frigate storage guard: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
