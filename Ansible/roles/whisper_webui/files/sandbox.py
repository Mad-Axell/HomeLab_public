#!/usr/bin/python3
"""Verify offline faster-whisper inference in a disposable Proxmox LXC."""

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import unquote


GUEST = """\
import hashlib, json, os, re, subprocess, sys, tarfile, time
from pathlib import Path

base = Path('/opt/stt-fixture')
root = base / sys.argv[1]
stamp = root / 'installed'
os.environ.update(HF_HUB_OFFLINE='1', HF_HUB_DISABLE_TELEMETRY='1', OMP_NUM_THREADS='2')
if not stamp.exists():
    with tarfile.open(base / 'bundle.tar.gz') as archive:
        archive.extractall(root, filter='data')
    manifest = json.loads((root / 'manifest.json').read_text())
    for name, expected in manifest.items():
        with (root / name).open('rb') as asset:
            if hashlib.file_digest(asset, 'sha256').hexdigest() != expected:
                raise RuntimeError(f'Asset digest mismatch: {name}')
    wheel = next((root / 'wheels').glob('pip-*.whl'))
    pip_env = dict(os.environ, PYTHONPATH=str(wheel))
    subprocess.run([sys.executable, '-m', 'pip', '--isolated', 'install', '--no-index',
                    '--disable-pip-version-check', '--find-links', str(root / 'wheels'),
                    '--target', str(root / 'python'), 'faster-whisper==1.2.1', 'av==16.1.0'],
                   env=pip_env, stdout=subprocess.DEVNULL, check=True, timeout=180)
    stamp.touch()
    print('INSTALLED pinned STT assets', flush=True)
sys.path.insert(0, str(root / 'python'))
from faster_whisper import WhisperModel

model_path = root / 'model'
try:
    WhisperModel(str(root / 'missing-model'), device='cpu', compute_type='int8',
                 local_files_only=True)
except (ValueError, FileNotFoundError, RuntimeError):
    print('PASS missing model rejected offline', flush=True)
else:
    raise RuntimeError('A missing local model was accepted')

model = WhisperModel(str(model_path), device='cpu', compute_type='int8', cpu_threads=2,
                     local_files_only=True)
start = time.monotonic()
segments, info = model.transcribe(str(root / 'fixture.wav'), language='ru', beam_size=2)
words = set(re.findall(r'[^\\W\\d_]+', ' '.join(s.text.lower() for s in segments)))
expected = {'проверка', 'речи', 'тест', 'лаборатории'}
if len(expected & words) < 3:
    raise RuntimeError('Russian synthetic phrase did not meet the recognition threshold')
elapsed = time.monotonic() - start
print(f'PASS Russian synthetic speech, {info.duration:.1f} s audio in {elapsed:.1f} s', flush=True)
"""


def run(*argv, timeout=35, check=True):
    return subprocess.run(argv, check=check, timeout=timeout, capture_output=True, text=True)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def main():
    vmid, pool, owner, ttl, storage, template, digest = sys.argv[1:]
    archive = Path(f"/var/lib/vz/template/iso/stt-fixture-{digest}.tar.gz")
    with archive.open("rb") as file:
        require(hashlib.file_digest(file, "sha256").hexdigest() == digest, "Offline archive SHA-256 mismatch")

    resources = json.loads(run("pvesh", "get", f"/pools/{pool}", "--output-format", "json").stdout)["members"]
    for member in resources:
        other = str(member.get("vmid", ""))
        if other and other != vmid and not member.get("template"):
            tool = {"lxc": "pct", "qemu": "qm"}.get(member["type"])
            require(tool and run(tool, "status", other).stdout.strip() == "status: stopped",
                    f"Sandbox guest {other} must be stopped before STT")

    host = "stt-native-fixture"
    cfg = run("pct", "config", vmid, check=False)
    if cfg.returncode:
        require("does not exist" in cfg.stderr, cfg.stderr)
        now = datetime.now(timezone.utc)
        expiry = now + timedelta(hours=int(ttl))
        note = f"owner={owner}\npurpose={host}\ncreated_at={now.isoformat()}\nexpires_at={expiry.isoformat()}"
        creation = run("pct", "create", vmid, template, "--rootfs", f"{storage}:8",
                       "--unprivileged", "1", "--pool", pool, "--memory", "4096", "--swap", "0",
                       "--cores", "2", "--cpulimit", "2", "--cpuunits", "50", "--hostname", host,
                       "--onboot", "0", "--tags", "sandbox", "--description", note, timeout=240, check=False)
        require(creation.returncode == 0, creation.stderr or creation.stdout)
        print(f"CREATED sandbox CT{vmid}; expiry {expiry.isoformat()}", flush=True)

    cfg = dict(line.split(": ", 1) for line in run("pct", "config", vmid).stdout.splitlines()
               if ": " in line and not line.startswith("#"))
    require(cfg.get("hostname") == host and cfg.get("unprivileged") == "1" and cfg.get("onboot") == "0",
            "The selected guest is not the isolated STT fixture")
    require(not any(k.startswith(("net", "mp", "dev", "lxc.")) for k in cfg), "Unexpected NIC, mount or device")
    require(cfg.get("rootfs", "").startswith(storage + ":"), "Unexpected fixture storage")
    require(cfg.get("memory") == "4096" and cfg.get("cores") == "2" and cfg.get("cpuunits") == "50",
            "Unexpected STT resource limits")
    require("sandbox" in cfg.get("tags", "").split(";"), "Missing sandbox tag")
    resources = json.loads(run("pvesh", "get", f"/pools/{pool}", "--output-format", "json").stdout)["members"]
    require(any(str(member.get("vmid", "")) == vmid for member in resources), "The guest is outside the sandbox pool")
    note = unquote(cfg["description"])
    require(f"owner={owner}" in note.splitlines() and f"purpose={host}" in note.splitlines(), "Unexpected lease owner")
    expiry = next(line.split("=", 1)[1] for line in note.splitlines() if line.startswith("expires_at="))
    require(datetime.fromisoformat(expiry) > datetime.now(timezone.utc), "The STT lease has expired")
    require(run("pct", "status", vmid).stdout.strip() == "status: stopped", "Fixture must start from a stopped state")

    try:
        run("pct", "start", vmid, timeout=75)
        for _ in range(20):
            if run("pct", "exec", vmid, "--", "test", "-x", "/usr/bin/python3", check=False).returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("The offline guest did not provide its Debian Python runtime")
        root = "/opt/stt-fixture"
        run("pct", "exec", vmid, "--", "mkdir", "-p", root)
        if run("pct", "exec", vmid, "--", "test", "-f", f"{root}/{digest}/installed", check=False).returncode:
            run("pct", "push", vmid, str(archive), f"{root}/bundle.tar.gz", timeout=160)
        probe = run("pct", "exec", vmid, "--", "/usr/bin/python3", "-c", GUEST, digest, timeout=280, check=False)
        print(probe.stdout, end="", flush=True)
        require(probe.returncode == 0, probe.stderr or "Offline STT probe failed")
    finally:
        if run("pct", "status", vmid).stdout.strip() == "status: running":
            result = run("pct", "shutdown", vmid, "--timeout", "25", check=False, timeout=40)
            if result.returncode:
                run("pct", "stop", vmid, timeout=45)
        require(run("pct", "status", vmid).stdout.strip() == "status: stopped", "Fixture failed to stop")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
