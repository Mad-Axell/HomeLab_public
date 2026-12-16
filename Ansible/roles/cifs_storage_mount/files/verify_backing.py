#!/usr/bin/python3
"""Verify one encrypted CIFS mount and optionally test its write path."""

import argparse
import os
import secrets
import signal
import stat
import subprocess
import sys


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def mount_at(path, source, read_only):
    result = subprocess.run(
        ["findmnt", "-rn", "-o", "ID,SOURCE,FSTYPE,OPTIONS", "--mountpoint", path],
        capture_output=True, check=False, text=True, timeout=3,
    )
    fields = result.stdout.split()
    require(result.returncode == 0 and len(fields) == 4, "Expected exactly one mounted backing")
    mount_id, actual_source, filesystem, options = fields
    expected_options = {"vers=3.1.1", "seal", "nosuid", "nodev", "noexec", "ro" if read_only else "rw"}
    require(actual_source == source and filesystem == "cifs", "Unexpected CIFS source or filesystem type")
    require(expected_options.issubset(options.split(",")), "Unexpected CIFS security or access mode")
    return mount_id


def require_mount(fd, mount_id):
    with open(f"/proc/self/fdinfo/{fd}", encoding="ascii") as info:
        mounted = any(line.split() == ["mnt_id:", mount_id] for line in info)
    require(mounted, "The selected filesystem changed during verification")


def read_marker(root, mount_id, expected):
    fd = os.open(".homelab-storage-id", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=root)
    with os.fdopen(fd, "rb") as marker:
        require_mount(marker.fileno(), mount_id)
        require(stat.S_ISREG(os.fstat(marker.fileno()).st_mode), "Backing marker is not a regular file")
        require(marker.read(513).decode("utf-8").strip() == expected, "Backing marker does not match")


def probe_write(root, mount_id, uid, gid):
    area = ".homelab-health"
    created = False
    try:
        os.mkdir(area, 0o700, dir_fd=root)
        created = True
    except FileExistsError:
        pass
    directory = os.open(area, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
    try:
        require_mount(directory, mount_id)
        info = os.fstat(directory)
        require((info.st_uid, info.st_gid) == (uid, gid), "Unexpected owner of the storage probe directory")
        name = f"probe-{secrets.token_hex(16)}"
        token = secrets.token_bytes(64)
        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        try:
            with os.fdopen(fd, "wb") as stream:
                require_mount(stream.fileno(), mount_id)
                stream.write(token)
                stream.flush()
                os.fsync(stream.fileno())
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
            with os.fdopen(fd, "rb") as stream:
                require_mount(stream.fileno(), mount_id)
                require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "Probe file was replaced")
                require(stream.read(65) == token, "CIFS write probe did not round-trip")
        finally:
            os.unlink(name, dir_fd=directory)
    finally:
        os.close(directory)
    return created


def verify(args):
    mount_id = mount_at(args.path, args.source, args.read_only)
    root = os.open(args.path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        require_mount(root, mount_id)
        info = os.fstat(root)
        require((info.st_uid, info.st_gid) == (args.uid, args.gid), "Unexpected CIFS filesystem owner")
        read_marker(root, mount_id, args.marker)
        space = os.fstatvfs(root)
        require(not args.write or space.f_bavail * space.f_frsize >= 64, "No writable space for the CIFS probe")
        created = args.write and probe_write(root, mount_id, args.uid, args.gid)
        require(mount_at(args.path, args.source, args.read_only) == mount_id, "The CIFS mount was replaced")
        print(f"Verified CIFS mount {mount_id}")
        if created:
            print("Created the verified CIFS probe directory")
    finally:
        os.close(root)


def expire(_signal, _frame):
    raise TimeoutError("CIFS backing verification timed out")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--path", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--marker", required=True)
    parser.add_argument("--uid", required=True, type=int)
    parser.add_argument("--gid", required=True, type=int)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--read-only", action="store_true")
    modes.add_argument("--write", action="store_true")
    args = parser.parse_args()
    try:
        signal.signal(signal.SIGALRM, expire)
        signal.alarm(5)
        verify(args)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        print(f"CIFS backing rejected: {error}", file=sys.stderr)
        return 1
    finally:
        signal.alarm(0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
