#!/usr/bin/python3
"""Exercise a real, networkless Docker Compose writer in a disposable LXC."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time


ROOT = Path("/opt/immich-fixture")
PACKAGES = ("docker-ce.deb", "docker-ce-cli.deb", "containerd.io.deb", "docker-compose-plugin.deb")


def command(*args, env=None, check=True, timeout=30):
    result = subprocess.run(args, env=env, timeout=timeout, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if check and result.returncode:
        raise RuntimeError(f"{args[0]} {args[1]} exited with code {result.returncode}\n{result.stdout.strip()}")
    return result


def build_rootfs(directory):
    root = directory / "rootfs"
    for binary, destination in (("/bin/dash", "/bin/sh"), ("/bin/sleep", "/bin/sleep")):
        target = root / destination.lstrip("/")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(binary, target)
        for line in command("ldd", binary).stdout.splitlines():
            path = next((token for token in line.split() if token.startswith("/")), None)
            if path:
                library = root / path.lstrip("/")
                library.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, library)
    archive = directory / "image.tar"
    with tarfile.open(archive, "w") as stream:
        stream.add(root, arcname=".")
    return archive


def write_project(path, data):
    path.write_text(f"""services:
  writer:
    image: homelab-fixture:local
    pull_policy: never
    network_mode: none
    restart: "no"
    command:
      - /bin/sh
      - -eu
      - -c
      - 'test -r /data/.homelab-storage-id; printf verified > /data/compose-write; sleep 300'
    volumes:
      - type: bind
        source: {data}
        target: /data
        bind:
          create_host_path: false
""", encoding="utf-8")


def start_daemon(kernel, socket, env, log):
    log.write_text("", encoding="utf-8")
    with log.open("ab") as output:
        daemon = subprocess.Popen(
            ["dockerd", "--host", socket, "--data-root", str(kernel / "data"),
             "--exec-root", str(Path(env["XDG_RUNTIME_DIR"]) / "exec"), "--pidfile", str(kernel / "docker.pid"),
             "--iptables=false", "--ip6tables=false", "--ip-masq=false", "--bridge=none"],
            env=env, stdout=output, stderr=subprocess.STDOUT,
        )
    try:
        for _ in range(25):
            if daemon.poll() is not None:
                raise RuntimeError("The isolated Docker daemon exited")
            if command("docker", "info", env=env, check=False, timeout=4).returncode == 0:
                return daemon
            time.sleep(1)
        raise RuntimeError("The isolated Docker daemon did not become ready")
    except Exception as error:
        stop_daemon(daemon)
        evidence = "\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-24:])
        raise RuntimeError(f"{error}\n{evidence}") from error


def stop_daemon(daemon):
    if daemon.poll() is None:
        daemon.terminate()
        daemon.wait(timeout=45)


def prove_compose(env, directory):
    source = Path("/mnt/immich")
    marker = source / ".homelab-storage-id"
    assert marker.read_text(encoding="ascii").strip() == "sandbox-immich:fixture"
    project = directory / "compose.yml"
    write_project(project, source)
    base = ["docker", "compose", "-f", str(project), "-p", "immich-native-fixture"]
    command(*base, "up", "-d", env=env)
    container = command(*base, "ps", "-q", env=env).stdout.strip()
    assert container, "The fixture writer was not started"
    inspected = json.loads(command("docker", "inspect", container, env=env).stdout)[0]
    assert inspected["HostConfig"]["NetworkMode"] == "none"
    assert inspected["HostConfig"]["RestartPolicy"]["Name"] in ("", "no")
    mount = next(item for item in inspected["Mounts"] if item["Destination"] == "/data")
    assert mount["Source"] == str(source) and mount["Type"] == "bind" and mount["RW"]
    sentinel = source / "compose-write"
    for _ in range(20):
        if sentinel.exists() and sentinel.read_text(encoding="ascii") == "verified":
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("The nested container did not write through the synthetic bind")
    sentinel.unlink()
    print("PASS unprivileged nested Docker and writable synthetic /data bind", flush=True)

    missing = directory / "missing"
    negative = directory / "compose-missing.yml"
    write_project(negative, missing)
    result = command("docker", "compose", "-f", str(negative), "-p", "immich-negative",
                     "up", "-d", env=env, check=False)
    assert result.returncode and "does not exist" in result.stdout and not missing.exists(), result.stdout
    print("PASS Compose refused a missing host path without creating one", flush=True)
    return base


def wait_for(predicate, seconds, message):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(1)
    raise RuntimeError(message)


def prove_storage_controller(env, directory, compose):
    source = Path("/mnt/immich")
    marker = source / ".homelab-storage-id"
    initial = marker.read_text(encoding="ascii")
    state = directory / "state"
    state.mkdir()
    probe = """
import pathlib, subprocess, sys
path=pathlib.Path(sys.argv[1])
if (path / ".homelab-storage-id").read_text(encoding="ascii").strip() != "sandbox-immich:fixture":
    sys.exit(1)
mount=subprocess.check_output(["findmnt","-rn","-o","ID","--mountpoint",str(path)],text=True).strip()
print(f"Verified CIFS mount {mount}")
"""
    profile = directory / "controller.json"
    profile.write_text(json.dumps({
        "project": "immich-native-fixture",
        "directory": str(directory),
        "state_directory": str(state),
        "services": ["writer"],
        "probe": ["/usr/bin/python3", "-c", probe, str(source)],
    }), encoding="utf-8")
    log = directory / "controller.log"
    with log.open("wb") as stream:
        guard = subprocess.Popen(
            ["/usr/bin/python3", "-u", str(ROOT / "storage_controller.py"), str(profile)],
            stdout=stream, stderr=subprocess.STDOUT, env=env,
        )

    def writer():
        return command(*compose, "ps", "-q", "--status", "running", env=env).stdout.strip()

    try:
        first = wait_for(writer, 50, "The storage controller did not start a verified writer")
        marker.write_text("synthetic-wrong-backing\n", encoding="ascii")
        wait_for(lambda: not writer(), 57, "The writer was not fenced after backing verification failed")
        print("PASS the controller stopped the writer after loss of storage identity", flush=True)
        marker.write_text(initial, encoding="ascii")
        wait_for(lambda: writer() not in ("", first), 52, "The writer was not recreated after storage recovery")
        print("PASS the controller recreated the writer after storage recovered", flush=True)
    except Exception as error:
        raise RuntimeError(f"{error}\n{log.read_text(encoding='utf-8', errors='replace')}") from error
    finally:
        marker.write_text(initial, encoding="ascii")
        stop_daemon(guard)
        if writer():
            raise RuntimeError("The controller left a writer running after shutdown")
        (source / "compose-write").unlink(missing_ok=True)


def main():
    package_dir = ROOT / "packages"
    subprocess.run(["sha256sum", "--check", "SHA256SUMS"], cwd=package_dir, timeout=30, check=True)
    binaries = ROOT / "binaries"
    binaries.mkdir(exist_ok=True)
    for name in PACKAGES:
        command("dpkg-deb", "-x", str(package_dir / name), str(binaries), timeout=80)
    compose = next((binaries / "usr").glob("lib*/docker/cli-plugins/docker-compose"))
    with tempfile.TemporaryDirectory(prefix="docker-run-", dir=ROOT) as workspace:
        directory = Path(workspace)
        plugin = directory / "client/cli-plugins/docker-compose"
        plugin.parent.mkdir(parents=True)
        plugin.symlink_to(compose)
        # Docker can leave a network namespace bind mounted until the guest
        # stops. Keep the exec state on the guest's volatile /run filesystem.
        runtime = Path(tempfile.mkdtemp(prefix="immich-docker-", dir="/run"))
        sock = f"unix://{directory / 'docker.sock'}"
        env = os.environ | {"PATH": f"{binaries / 'usr/bin'}:{os.environ['PATH']}",
                            "DOCKER_HOST": sock, "DOCKER_CONFIG": str(plugin.parent.parent),
                            "XDG_RUNTIME_DIR": str(runtime)}
        daemon_args = (directory, sock, env, directory / "daemon.log")
        daemon = start_daemon(*daemon_args)
        try:
            print(command("docker", "version", "--format", "{{.Server.Version}}", env=env).stdout.strip(), flush=True)
            print(command("docker", "compose", "version", env=env).stdout.strip(), flush=True)
            if "--application" in sys.argv:
                from native_fixture_application import prove_application

                prove_application(env, directory)
                return
            command("docker", "import", str(build_rootfs(directory)), "homelab-fixture:local", env=env)
            base = prove_compose(env, directory)
        finally:
            stop_daemon(daemon)
        daemon = start_daemon(*daemon_args)
        try:
            running = command(*base, "ps", "-q", "--status", "running", env=env).stdout.strip()
            assert not running, "The fixture writer restarted without its controller"
            print("PASS the writer remained stopped after a Docker daemon restart", flush=True)
            prove_storage_controller(env, directory, base)
        finally:
            stop_daemon(daemon)


if __name__ == "__main__":
    main()
