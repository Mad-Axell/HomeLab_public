#!/usr/bin/python3
"""Write a minimal Prometheus textfile from local checks."""
from concurrent.futures import ThreadPoolExecutor
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time


def run(argv, environment=None, stdin=None):
    try:
        process = subprocess.run(
            argv,
            env=os.environ | (environment or {}),
            check=False,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=9,
            text=True,
        )
        return process.returncode == 0, process.stdout
    except (OSError, ValueError, UnicodeError, subprocess.TimeoutExpired):
        return False, ""


def quote(text):
    return json.dumps(str(text), ensure_ascii=False)


def metric(name, labels, value):
    values = ",".join(f"{key}={quote(text)}" for key, text in labels.items())
    return f"{name}{{{values}}} {value}"


def values_from_json(stdout, spec):
    data = json.loads(stdout)
    for key in spec.get("collection", []):
        data = data.get(key, {})
    if isinstance(data, list) and spec.get("label_field"):
        name_field = spec["label_field"]
        data = {str(item[name_field]): item for item in data if isinstance(item, dict) and item.get(name_field)}
    if not isinstance(data, dict):
        return
    for subject, item in sorted(data.items()):
        if spec.get("field"):
            if not isinstance(item, dict):
                continue
            item = item.get(spec["field"])
        if type(item) in (int, float) and math.isfinite(item):
            yield subject, item


def evaluate_probe(probe, base):
    passed, stdout = run(probe["argv"], probe.get("environment"), probe.get("stdin"))
    passed = passed and all(re.search(pattern, stdout, re.MULTILINE) for pattern in probe.get("expect", []))
    readings, results = [], []
    subject = probe.get("subject", "local")
    if probe.get("check", True):
        labels = base | {"signal": probe["signal"], "subject": subject}
        readings.append(metric("homelab_service_check_status", labels, int(passed)))
        results.append(passed)
    if not passed:
        return readings, results
    families = set(probe.get("prometheus_families", []))
    if families:
        samples = families | {name + suffix for name in families for suffix in ("_bucket", "_sum", "_count")}
        for line in stdout.splitlines():
            if line.startswith(("# HELP ", "# TYPE ")):
                if line.split(maxsplit=3)[2] in families:
                    readings.append(line)
            elif line and re.split(r"[{ \t]", line, maxsplit=1)[0] in samples:
                readings.append(line)
    for pattern in probe.get("observations", []):
        result = re.search(pattern["pattern"], stdout, re.MULTILINE)
        if result is None:
            continue
        try:
            value = float(result.group(1)) * pattern.get("factor", 1)
        except (ValueError, IndexError):
            continue
        if math.isfinite(value):
            labels = base | {"signal": pattern["signal"], "subject": subject}
            readings.append(metric("homelab_service_observation", labels, value))
    for spec in probe.get("json_signals", []):
        try:
            records = list(values_from_json(stdout, spec))
        except (ValueError, AttributeError):
            records = []
        for name, value in records:
            labels = base | {"signal": spec["signal"], "subject": name}
            if "above" in spec:
                ok = value > spec["above"]
                readings.append(metric("homelab_service_check_status", labels, int(ok)))
                results.append(ok)
            else:
                readings.append(metric("homelab_service_observation", labels, value))
    return readings, results


def check_mount(base, config, mount):
    found, result = run([
        "/usr/bin/findmnt", "--mountpoint", mount["path"], "--uniq",
        "--noheadings", "--raw", "--output", "TARGET,SOURCE,FSTYPE,OPTIONS",
    ])
    fields = result.strip().split(maxsplit=3)
    if len(fields) == 4:
        target, source, fstype, options = fields
        found = (
            found
            and target == mount["path"]
            and re.fullmatch(mount["source"], source) is not None
            and fstype == mount["fstype"]
            and mount["mode"] in options.split(",")
        )
    else:
        found = False
    labels = base | {"lxc_target": config["lxc_target"], "mount": mount["path"]}
    return metric("homelab_lxc_mount_status", labels, int(found)), found


def recording_metrics(config, base, healthy_mounts):
    settings = config["recordings"]
    root = Path(settings["root"])
    lines, checks = [], []
    for camera in settings["cameras"]:
        newest = None
        if healthy_mounts:
            dirs = sorted(root.glob(f"*/*/{camera}"), reverse=True)
            for directory in dirs:
                times = []
                for item in directory.glob("*.mp4"):
                    try:
                        times.append(item.stat().st_mtime)
                    except FileNotFoundError:
                        continue
                if times:
                    newest = max(times)
                    break
        labels = base | {"subject": camera}
        age = time.time() - newest if newest is not None else None
        ok = age is not None and -5 <= age <= settings["maximum_age"]
        lines.append(metric("homelab_service_check_status", labels | {"signal": "camera_recording"}, int(ok)))
        if newest is not None:
            lines.append(metric(
                "homelab_service_observation", labels | {"signal": "archive_age"}, max(0, age)
            ))
        checks.append(ok)
    return lines, checks


def write_results(lines, directory):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=directory, prefix=".service-metrics-", delete=False
    ) as output:
        temporary = Path(output.name)
        try:
            output.write("\n".join(lines) + "\n")
            output.flush()
            os.fchmod(output.fileno(), 0o644)
            os.replace(temporary, Path(directory) / "service-metrics.prom")
        finally:
            temporary.unlink(missing_ok=True)


def collect(config):
    base = {"scope": "production", "service": config["service"]}
    recorded = int(time.time())
    lines, checks = [], []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for readings, results in pool.map(lambda probe: evaluate_probe(probe, base), config.get("probes", [])):
            lines.extend(readings)
            checks.extend(results)
    mount_checks = [check_mount(base, config, mount) for mount in config.get("mounts", [])]
    lines.extend(line for line, _ in mount_checks)
    if config.get("recordings"):
        readings, results = recording_metrics(config, base, all(ok for _, ok in mount_checks))
        lines.extend(readings)
        checks.extend(results)
    if checks:
        status = 1 if all(checks) else (2 if any(checks) else 0)
        lines.append(metric("homelab_service_status", base, status))
        lines.append(metric("homelab_service_check_timestamp_seconds", base, recorded))
    if config.get("mounts"):
        labels = base | {"lxc_target": config["lxc_target"]}
        lines.append(metric("homelab_lxc_mount_timestamp_seconds", labels, recorded))
    return lines


def main():
    config = json.loads(Path("/etc/service-metrics.json").read_text(encoding="utf-8"))
    lines = collect(config)
    for companion in config.get("companions", []):
        lines.extend(collect(companion))
    write_results(lines, config["directory"])


if __name__ == "__main__":
    main()
