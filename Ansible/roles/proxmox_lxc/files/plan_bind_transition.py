"""Prepare an exact bind change while preserving any Proxmox snapshot blocks."""

import json
import re
import sys
from pathlib import Path


path, remove_arg, add_arg = sys.argv[1:]
remove = set(json.loads(remove_arg))
add = json.loads(add_arg)
original = Path(path).read_text(encoding="utf-8")
match = re.search(r"(?m)^\[[^]\n]+\]$", original)
if match is None:
    active, snapshots = original, ""
else:
    active, snapshots = original[:match.start()], original[match.start():]

before = active.rstrip("\n").split("\n")
lines = [line for line in before if line not in remove]
for line in add:
    if "\n" in line or not re.match(r"^(?:mp[0-9]+|lxc\.mount\.entry|lxc\.hook\.pre-start): ", line):
        raise ValueError("An unmanaged configuration key was requested")
    key = line.split(":", 1)[0]
    if key.startswith("mp") and any(row.startswith(f"{key}:") and row != line for row in lines):
        raise ValueError(f"Unmanaged provisional mount in {key}")
    if line not in lines:
        lines.append(line)
desired = original
if lines != before:
    desired = "\n".join(lines) + "\n"
    if snapshots:
        desired += "\n" + snapshots
print(json.dumps({"changed": desired != original, "content": desired}))
