"""Download one immutable HTTPS artifact while the host ACL is leased."""
import fcntl
import hashlib
import ipaddress
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import urlparse


def run(*args, data=None, timeout=30):
    proc = subprocess.run(args, input=data, capture_output=True, text=True, timeout=timeout)
    if proc.returncode:
        raise RuntimeError(args[0]+" failed: "+str(proc.returncode)+" "+proc.stderr[-130:])
    return proc.stdout


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(expected, content):
    require(fw.read_text()==expected, "host firewall changed concurrently")
    run("perl","-MPVE::Tools=file_set_contents","-e",
        "local $/;my $s=<STDIN>;file_set_contents($ARGV[0],$s);",str(fw),data=content)
    require(fw.read_text()==content, "host firewall write")


url, digest, src, dest = sys.argv[1:]
u=urlparse(url)
require(u.scheme=="https" and u.hostname and not u.username and not u.password and u.port in (None,443)
        and re.fullmatch(r"[a-z0-9.-]+",u.hostname) and re.fullmatch("[a-f0-9]{64}",digest),"invalid URL or digest")
require(ipaddress.IPv4Address(dest).is_global and ipaddress.IPv4Address(src).is_private,"invalid addresses")
os.umask(0o077)
lock=open("/run/lock/ansible-vpn-cache.lock","a")
fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
store=Path("/var/cache/ansible-artifacts")
if not store.exists():
    store.mkdir(mode=0o755)
    store.chmod(0o755)
require(not store.is_symlink() and store.stat().st_uid==0,"untrusted cache")
artifact=store/digest
part=store/(digest+".part")
require(not artifact.exists() and not artifact.is_symlink() and not part.is_symlink(),"unexpected cache state")
fw=Path("/etc/pve/local/host.fw")
before=fw.read_text()
require(before.startswith("# Managed by Ansible: proxmox_host_firewall") and before.count("\nOUT DROP\n")==1
        and "enabled/running" in run("pve-firewall","status"),"host policy not recognized")
rule=f"OUT ACCEPT -source {src}/32 -dest {dest}/32 -p tcp -dport 443"
require(rule not in before,"duplicate rule")
candidate=before.replace("\nOUT DROP\n","\n"+rule+"\nOUT DROP\n")
try:
    write(before,candidate)
    for _ in range(20):
        if any(f'-s {src}/32 -d {dest}/32' in row and '--dport 443' in row and ('-j ACCEPT' in row or '-j RETURN' in row)
               for row in run("iptables-save","-t","filter").splitlines()):
            break
        time.sleep(1)
    else:
        raise RuntimeError("no active PVE permit")
    if part.exists() and sha(part)==digest:
        pass
    else:
        run("curl","-4","--fail","--silent","--show-error","--proto","=https",
            "--connect-timeout","12","--max-time","470","--retry","2","--retry-max-time","490",
            "--continue-at","-","--interface",src,"--resolve",u.hostname+":443:"+dest,
            "--output",str(part),url,timeout=535)
    if sha(part)!=digest:
        part.unlink()
        raise RuntimeError("invalid digest")
    part.chmod(0o644)
    part.rename(artifact)
    print("verified")
finally:
    current=fw.read_text()
    if current.count("\n"+rule+"\n")==1:
        write(current,current.replace("\n"+rule+"\n","\n"))
    require(rule not in fw.read_text(),"PVE lease cleanup failed")
    for _ in range(20):
        if not any(f'-s {src}/32 -d {dest}/32' in row and '--dport 443' in row
                   for row in run("iptables-save","-t","filter").splitlines()):
            break
        time.sleep(1)
    else:
        raise RuntimeError("PVE permit still active")
