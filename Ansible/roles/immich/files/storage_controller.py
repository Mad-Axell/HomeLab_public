#!/usr/bin/python3
"""Own one Docker Compose project's storage checks and writer lifecycle."""

import argparse
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
from threading import Event


PROBE_INTERVAL = 10
PROBE_DEADLINE = 5
RECOVERY_SUCCESSES = 3
FENCE_FAILURES = 2
GENERATION_PREFIX = "Verified CIFS mount "


class StorageProbe:
    def __init__(self, argv):
        self.argv = argv
        self.worker = None

    def generation(self):
        if self.worker is not None:
            if self.worker.poll() is None:
                return None
            self.worker.communicate()
        self.worker = subprocess.Popen(
            self.argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
        )
        try:
            output, _ = self.worker.communicate(timeout=PROBE_DEADLINE)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(self.worker.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            print("Storage probe exceeded the deadline", flush=True)
            return None
        if self.worker.returncode != 0:
            print("Storage probe rejected the backing", flush=True)
            return None
        return next((line[len(GENERATION_PREFIX):] for line in output.splitlines()
                     if line.startswith(GENERATION_PREFIX)), None)


class ComposeStorage:
    def __init__(self, profile):
        self.project = profile["project"]
        self.compose = ["docker", "compose", "--project-directory", profile["directory"], "--project-name", self.project]
        self.state = Path(profile["state_directory"])
        self.hold = self.state / "writer-fence-required"
        self.probe = StorageProbe(profile["probe"])
        self.services = set(profile["services"])
        self.stop = Event()

    def docker(self, *argv, timeout=8):
        worker = subprocess.Popen(
            argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True,
        )
        try:
            output, _ = worker.communicate(timeout=timeout)
        except subprocess.TimeoutExpired as error:
            try:
                os.killpg(worker.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.hold.write_text("A Docker operation exceeded its deadline.\n", encoding="utf-8")
            raise RuntimeError(f"Docker operation timed out ({argv[1]})") from error
        if worker.returncode:
            raise RuntimeError(f"Docker operation failed ({argv[1]}), exit {worker.returncode}")
        return output.strip()

    def writers(self):
        return self.docker("docker", "ps", "-q", "--filter", f"label=com.docker.compose.project={self.project}").splitlines()

    def running_services(self):
        output = self.docker(
            "docker", "ps", "--filter", f"label=com.docker.compose.project={self.project}",
            "--format", '{{.Label "com.docker.compose.service"}}',
        )
        return set(output.splitlines())

    def fence(self):
        try:
            writers = self.writers()
            if writers:
                self.docker("docker", "stop", "--time", "20", *writers, timeout=25)
            if self.writers():
                raise RuntimeError("Docker still reports active project writers")
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            self.hold.write_text("Unable to prove that all project writers stopped.\n", encoding="utf-8")
            raise RuntimeError("Storage recovery held until the writer fence can be verified") from error

    def watch(self):
        generation = None
        evidence = None
        successes = 0
        failures = 0
        self.fence()
        if self.hold.exists():
            raise RuntimeError("An earlier writer fence requires recovery")
        try:
            while not self.stop.is_set():
                current = self.probe.generation()
                if current is None:
                    successes = 0
                    failures += 1
                else:
                    successes = successes + 1 if current == evidence else 1
                    evidence = current
                    failures = 0
                if generation and (failures >= FENCE_FAILURES or current and current != generation
                                   or self.running_services() != self.services):
                    self.fence()
                    print("Stopped Compose writers after loss or replacement of storage", flush=True)
                    generation = None
                    successes = 0
                if generation is None and successes >= RECOVERY_SUCCESSES and not self.stop.is_set():
                    self.docker(*self.compose, "up", "-d", "--force-recreate", "--no-build", timeout=22)
                    generation = current
                    print("Recreated Compose services on verified storage", flush=True)
                self.stop.wait(PROBE_INTERVAL)
        finally:
            self.fence()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    args = parser.parse_args()
    controller = ComposeStorage(json.loads(args.profile.read_text(encoding="utf-8")))
    for signum in (signal.SIGTERM, signal.SIGINT):
        signal.signal(signum, lambda _signal, _frame: controller.stop.set())
    with (controller.state / "controller.lock").open("a", encoding="ascii") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        controller.watch()


if __name__ == "__main__":
    main()
