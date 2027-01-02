"""Offline Debian LXC access acceptance. No externally supplied credentials."""
import contextlib
import shutil
import fcntl
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import signal
import socket
import subprocess as sp
import sys
import tempfile
import time

os.umask(0o077)
os.environ["LC_ALL"] = "C"
user, module, action = sys.argv[1:]
service = "sandbox-access"
grant = Path("/etc/sudoers.d/81-sandbox-access")
pam = Path("/etc/pam.d") / service
tally = Path("/run") / (service + "-tally")
events = []


def require(ok, label):
    if not ok:
        raise RuntimeError(label)


def run(*args, data="", check=True, timeout=12):
    result = sp.run(args, text=True, capture_output=True, input=data, timeout=timeout)
    if check:
        require(result.returncode == 0, Path(args[0]).name + " failed")
    return result


def write(path, content, mode=0o600):
    with path.open("x") as stream:
        stream.write(content)
    path.chmod(mode)


def guard():
    require(os.getuid() == 0 and run("systemd-detect-virt", "--container").stdout.strip() == "lxc", "LXC root")
    require({d["ifname"] for d in json.loads(run("ip", "-j", "link").stdout)} == {"lo"}, "network isolation")
    require(re.fullmatch("[a-z_][a-z0-9_-]{0,30}", user), "account format")
    account = pwd.getpwnam(user)
    require(1000 <= account.pw_uid < 65534 and os.getgrouplist(user, account.pw_gid) == [account.pw_gid], "fixture identity")
    require(run("passwd", "-S", user).stdout.split()[1] == "L", "locked fixture")
    require(run("getent", "shadow", user).stdout.split(":")[1] == "!", "non-disposable password field")
    require(not os.path.lexists(Path(account.pw_dir) / ".ssh"), "existing SSH material")
    require(not any(os.path.lexists(p) for p in (pam, grant, tally)), "stale test resources")
    mod = Path(module).resolve(strict=True)
    require(mod.name == "pam_pwquality.so" and re.fullmatch(r"/[a-zA-Z0-9._/-]+", module), "quality module")
    for p in (mod, *mod.parents):
        require(p.stat().st_uid == 0 and not p.stat().st_mode & 0o022, "module path permissions")
    require(run("sudo", "-l", "-U", user, "/usr/bin/id", "-u", check=False).returncode == 1, "unexpected grant")
    require(run("systemctl", "is-active", "ssh").stdout.strip() == "active", "normal SSH")
    require("pamservicename " + service in run("/usr/sbin/sshd", "-T", "-o", "PAMServiceName=" + service).stdout, "PAMServiceName")
    run("visudo", "-cq")
    for exe in ("pamtester", "faillock", "ssh-keygen", "ssh"):
        require(shutil.which(exe), "tool " + exe)
    if "isolated" not in events:
        events.append("isolated")


def auth(password):
    return run("pamtester", service, user, "authenticate", data=password + "\n", check=False)


def set_password(password):
    return run("pamtester", service, user, "chauthtok", data=(password + "\n") * 2, check=False)


def counts():
    out = run("faillock", "--dir", str(tally), "--user", user).stdout
    return sum(bool(re.search(r"\sV\s*$", row)) for row in out.splitlines())


def reset():
    run("faillock", "--dir", str(tally), "--user", user, "--reset")
    require(counts() == 0, "counter reset")


def exercise(tmp):
    key, known, control = tmp / "client", tmp / "known", tmp / "control"
    run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", str(key))
    (tmp / "client.pub").chmod(0o644)
    server = Path("/etc/ssh/ssh_host_ed25519_key.pub").read_text().split()
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    write(known, "[127.0.0.1]:" + port + " " + " ".join(server[:2]) + "\n")
    # sshd reads the public key as the test account. All private files are root-only.
    tmp.chmod(0o711)
    P = str(tmp)
    base = ["ssh", "-F", "/dev/null", "-p", port, "-i", str(key), "-o", "IdentitiesOnly=yes",
            "-o", "BatchMode=yes", "-o", "ConnectTimeout=4", "-o", "StrictHostKeyChecking=yes",
            "-o", "UserKnownHostsFile=" + str(known)]
    dest = user + "@127.0.0.1"

    def ssh(command, data="", held=False):
        return run(*base, "-S", str(control) if held else "none", dest, command, data=data, check=False)

    def verify_key(held=False):
        result = ssh("id -u; cat /proc/self/loginuid", held=held)
        values = result.stdout.split()
        uid = str(pwd.getpwnam(user).pw_uid)
        require(result.returncode == 0, "key command rc " + str(result.returncode))
        require(values and values[0] == uid, "wrong SSH identity")
        if values[1:] != [uid]:
            events.append("loginuid-unset" if "4294967295" in values else "loginuid-mismatch")
        else:
            events.append("loginuid-ok")

    @contextlib.contextmanager
    def listener(key_only):
        config = tmp / ("after" if key_only else "before")
        write(config, f"""ListenAddress 127.0.0.1
Port {port}
PidFile {P}/sshd.pid
HostKey /etc/ssh/ssh_host_ed25519_key
AuthorizedKeysFile {key}.pub
AllowUsers {user}
PermitRootLogin no
UsePAM yes
PAMServiceName {service}
PubkeyAuthentication yes
KbdInteractiveAuthentication no
PasswordAuthentication {'no' if key_only else 'yes'}
AuthenticationMethods {'publickey' if key_only else 'any'}
DisableForwarding yes
Include /etc/ssh/sshd_config.d/00-ansible-access.conf
""")
        daemon = ["/usr/sbin/sshd", "-f", str(config)]
        run(*daemon, "-t")
        state = run(*daemon, "-T").stdout.splitlines()
        require("maxauthtries 4" in state and "x11forwarding no" in state and
                "permitemptypasswords no" in state and "permituserenvironment no" in state and
                "loglevel verbose" in [v.lower() for v in state], "SSH baseline")
        unit = "sandbox-access-" + config.name
        run("systemd-run", "--quiet", "--collect", "--unit=" + unit,
            "--property=KillMode=process", "--property=RuntimeMaxSec=180s", *daemon, "-D")
        try:
            for _ in range(50):
                if (tmp / "sshd.pid").exists() and (tmp / "sshd.pid").read_text().strip() == run(
                        "systemctl", "show", unit, "-p", "MainPID", "--value").stdout.strip():
                    break
                time.sleep(.1)
            else:
                raise RuntimeError("listener timeout")
            verify_key()
            probe = run(*base, "-v", "-S", "none", "-o", "PubkeyAuthentication=no", dest, "true", check=False)
            offers = re.findall(r"Authentications that can continue: (.*)", probe.stderr)
            require(probe.returncode == 255 and offers and "publickey" in offers[0] and
                    (("password" in offers[0]) != key_only), "advertised SSH methods")
            yield
        finally:
            run("systemctl", "stop", unit)

    options = f"dir={tally} deny=3 fail_interval=300 unlock_time=60 silent"
    write(pam, f"""auth requisite pam_faillock.so preauth {options}
auth [success=1 default=bad] pam_unix.so nodelay
auth [default=die] pam_faillock.so authfail {options}
auth required pam_faillock.so authsucc {options}
account required pam_unix.so
session required pam_loginuid.so
session required pam_unix.so
password requisite {module} minlen=14 minclass=3 retry=1 enforce_for_root
password required pam_unix.so use_authtok yescrypt
""", 0o644)
    password = secrets.token_urlsafe(27) + "aZ9!"
    weak = set_password(secrets.token_hex(3))
    require(weak.returncode != 0 and "BAD PASSWORD" in weak.stderr + weak.stdout, "quality rejection")
    require(set_password(password).returncode == 0 and auth(password).returncode == 0, "strong password")
    events.append("pwquality")
    write(grant, user + " ALL=(root) PASSWD: /usr/bin/id -u\n", 0o440)
    run("visudo", "-cq")
    with listener(False):
        run(*base, "-S", str(control), "-M", "-fN", "-o", "ControlPersist=200", dest)
        events.append("initial-key")
    try:
        with listener(True):
            verify_key(True)
            events.append("key-only")
            for n in range(1, 4):
                require(auth(password + "-invalid").returncode != 0 and counts() == n, "PAM counter " + str(n))
            require(auth(password).returncode != 0 and counts() == 3, "PAM lock")
            verify_key()
            require(counts() == 3, "key must not clear tally")
            events.append("password-locked-key-kept")
            reset()
            require(auth(password).returncode == 0 and counts() == 0, "recovery login")
            verify_key(True)
            events.append("console-reset")
            # Exercise expiry separately. A working password must fail before the timer.
            for n in range(1, 4):
                require(auth(password + "-invalid").returncode != 0 and counts() == n, "expiry counter")
            require(auth(password).returncode != 0 and counts() == 3, "second PAM lock")
            time.sleep(62)
            require(auth(password).returncode == 0 and counts() == 0, "automatic unlock")
            verify_key(True)
            events.append("auto-unlock")
            result = ssh("sudo -k; sudo -S -p '' /usr/bin/id -u && sudo -n /usr/bin/id -u", password + "\n")
            require(result.returncode == 1 and result.stdout.split() == ["0"] and "password" in result.stderr, "sudo timestamp")
            denied = ssh("sudo -S -p '' /usr/bin/id -g", password + "\n")
            require(denied.returncode == 1 and "not allowed" in denied.stderr, "sudo scope")
            events.append("sudo")
    finally:
        if control.exists():
            run(*base, "-S", str(control), "-O", "exit", dest, check=False)


def main():
    guard()
    if action == "check":
        return
    require(action == "run", "action")
    with open("/run/sandbox-access.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        require(not any(os.path.lexists(p) for p in (pam, grant, tally)), "stale test resources")
        cursor = run("journalctl", "--show-cursor", "-n0", "--no-pager").stdout.split("-- cursor: ")[-1].strip()
        require(cursor, "journal cursor")
        tally.mkdir(mode=0o700)
        try:
            with tempfile.TemporaryDirectory(dir="/run", prefix="access-") as directory:
                exercise(Path(directory))
            run("journalctl", "--sync")
            logs = run("journalctl", "--after-cursor", cursor, "-o", "cat", "--no-pager",
                       "_COMM=sshd-session", "_COMM=sshd-auth", "_COMM=pamtester", "_COMM=sudo").stdout
            errors = sum("pam_faillock(" + service + ":auth): Error sending audit message" in line
                         for line in logs.splitlines())
            events.append("audit-send-errors-" + str(errors) if errors else "audit-delivery-unverified")
            for name, marker in (("publickey", "Accepted publickey for " + user),
                                 ("failure", f"pam_unix({service}:auth): authentication failure"),
                                 ("lock", f"pam_faillock({service}:auth): Consecutive login failures for user {user} account temporarily locked"),
                                 ("sudo", "pam_unix(sudo:session): session opened"),
                                 ("denied", "command not allowed")):
                found = any(marker in line and user in line for line in logs.splitlines())
                events.append(("log-" if found else "missing-") + name)
            require(logs.count("account temporarily locked") >= 2, "repeat lock event")
            require(not any(e.startswith(("loginuid-unset", "loginuid-mismatch", "missing-")) for e in events),
                    "audit evidence")
        finally:
            grant.unlink(missing_ok=True)
            pam.unlink(missing_ok=True)
            run("usermod", "-p", "!", user)
            (tally / user).unlink(missing_ok=True)
            tally.rmdir()
            run("visudo", "-cq")
            guard()
            events.append("clean")


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(2))
    try:
        main()
    except Exception as error:
        # Never forward a command, password, key, PAM conversation or journal line.
        print("FAIL", str(error) if type(error) is RuntimeError else type(error).__name__, *events)
        sys.exit(1)
    print("PASS", *events)
