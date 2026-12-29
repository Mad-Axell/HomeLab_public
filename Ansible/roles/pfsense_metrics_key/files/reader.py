#!/usr/bin/python3
"""Read one firewall snapshot. Leave the stop file in place after any failure."""
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys


def main():
    address = str(ipaddress.IPv4Address(sys.argv[1]))
    stop = Path("/var/lib/service-metrics-pf.stop")
    os.close(os.open(stop, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    result = subprocess.run(
        ["/usr/bin/ssh", "-F", "/dev/null", "-T", "-n", "-i", "/etc/service-metrics-pf_ed25519",
         "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes", "-o", "IdentityAgent=none",
         "-o", "StrictHostKeyChecking=yes", "-o", "UserKnownHostsFile=/etc/service-metrics-pf_hosts",
         "-o", "GlobalKnownHostsFile=/dev/null", "-o", "HostKeyAlgorithms=ssh-ed25519",
         "-o", "ConnectTimeout=4", "-o", "ClearAllForwardings=yes", address, "metrics"],
        timeout=7, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
    )
    data = json.loads(result.stdout)
    if not data["gateways"] or not isinstance(data["pf"]["current_pf_states"], int):
        raise ValueError("Invalid snapshot")
    stop.unlink()
    print(json.dumps(data))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        sys.exit(1)
