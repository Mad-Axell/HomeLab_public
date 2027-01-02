"""Read-only inventory by default. Activation is restricted to the offline fixture."""
from collections import Counter
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import time

os.environ["LC_ALL"] = "C"
key = "ansible_integrity"
paths = json.loads(sys.argv[1])
policy = Path("/etc/audit/rules.d/60-ansible-integrity.rules")
ctl = "/usr/sbin/auditctl"


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def read(*cmd):
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    require(result.returncode == 0, "Failed to query or activate audit policy")
    return result.stdout.strip()


def normalize(line):
    parts = shlex.split(line)
    if len(parts) % 2:
        return None
    attrs = {}
    for flag, value in zip(parts[::2], parts[1::2]):
        if flag == "-F" and "=" in value:
            field, value = value.split("=", 1)
        elif flag in ("-a", "-k", "-S"):
            field = {"-a": "action", "-k": "key", "-S": "calls"}[flag]
        else:
            return None
        if field in attrs:
            return None
        attrs[field] = value
    calls = attrs.pop("calls", "all")
    if calls != "all" and Counter(calls.split(",")) != Counter(sys.argv[3].split()):
        return None
    if attrs.pop("action", "") != "always,exit":
        return None
    if set(attrs.get("perm", "")) != {"w", "a"}:
        return None
    attrs["perm"] = "wa"
    if "dir" in attrs:
        attrs["dir"] = attrs["dir"].rstrip("/")
    return tuple(sorted(attrs.items()))


def line(path, arch):
    kind = "dir" if path.endswith("/") else "path"
    return f"-a always,exit -F arch={arch} -F {kind}={path} -F perm=wa -k {key}"


def report():
    state = dict(row.split()[:2] for row in read(ctl, "-s").splitlines() if len(row.split()) >= 2)
    raw = read(ctl, "-l").splitlines()
    rules = [row for row in raw if row and row != "No rules"]
    active = Counter(normalize(row) for row in rules if key in row)
    pid = read("systemctl", "show", "auditd.service", "-p", "MainPID", "--value")
    return dict(listener_matches=pid != "0" and pid == state.get("pid"),
                enabled=int(state["enabled"]), lost=int(state["lost"]),
                backlog=int(state["backlog"]), backlog_limit=int(state["backlog_limit"]),
                rules_total=len(rules), tagged=sum(active.values()),
                missing=sum((expected - active).values()), unexpected=sum((active - expected).values()),
                staged_exact=policy.is_file() and policy.read_text().splitlines() == desired)


def exercise():
    require(read("systemd-detect-virt") == "kvm" and read("hostname") == "audit-fixture"
            and os.listdir("/sys/class/net") == ["lo"], "Offline fixture required")
    state = report()
    require(state["enabled"] == 1 and state["listener_matches"] and state["lost"] == 0
            and state["staged_exact"] and not policy.is_symlink(), "Unsafe initial state")
    loaded = state["rules_total"] == 0
    if loaded:
        read(ctl, "-R", str(policy))
    state = report()
    require(state["missing"] == state["unexpected"] == 0 and state["rules_total"] == len(desired),
            "Partial or conflicting audit policy, automatic replacement refused")
    with tempfile.NamedTemporaryFile(dir="/etc/ssh", prefix=".audit-fixture-") as target:
        identity = os.fstat(target.fileno())
        device = f"{os.major(identity.st_dev):02x}:{os.minor(identity.st_dev):02x}"
        os.fchmod(target.fileno(), 0o640)
        # fchmod acts on a descriptor. Correlate PATH and SYSCALL by event, not filename.
        for _ in range(25):
            r = subprocess.run(["ausearch", "--input-logs", "-p", str(os.getpid()), "-sc", "fchmod",
                                "-k", key, "--raw"], capture_output=True, text=True, timeout=8)
            paths_seen, calls_seen = set(), set()
            for row in r.stdout.splitlines():
                match = re.search(r"msg=audit[(]([0-9.:]+)[)]", row)
                if not match:
                    continue
                fields = row.split()
                if ("type=PATH" in fields and f"inode={identity.st_ino}" in fields and f"dev={device}" in fields):
                    paths_seen.add(match[1])
                if ("type=SYSCALL" in fields and f"pid={os.getpid()}" in fields and
                        "success=yes" in fields and 'key="' + key + '"' in row):
                    calls_seen.add(match[1])
            if r.returncode == 0 and paths_seen & calls_seen:
                break
            time.sleep(.4)
        else:
            raise SystemExit("Missing fchmod audit event")
    end = report()
    require(end["listener_matches"] and end["lost"] == end["missing"] == end["unexpected"] == 0,
            "Listener, rule or record loss after probe")
    return dict(end, loaded_now=loaded, fchmod_event=True)


require(paths and all(re.fullmatch(r"/etc/[a-zA-Z0-9_][a-zA-Z0-9_.-]*/?", p) for p in paths),
        "Invalid audit paths")
desired = [line(p, a) for p in paths for a in ("b64", "b32")]
expected = Counter(map(normalize, desired))
require(sys.argv[2] in ("report", "exercise"), "Invalid operation")
print(json.dumps(exercise() if sys.argv[2] == "exercise" else report()))
