"""Check CA inputs without importing a root signing key or changing any files."""

import argparse
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import subprocess
import sys


def openssl(*arguments):
    return subprocess.run(
        ["openssl", *arguments], check=True, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    ).stdout


def require(condition):
    if not condition:
        raise ValueError("Invalid offline CA bundle")


def compact_jwe(source):
    encrypted = source.read_text(encoding="utf-8").strip()
    if encrypted.startswith("{"):
        fields = ("protected", "encrypted_key", "iv", "ciphertext", "tag")
        flattened = json.loads(encrypted)
        require(isinstance(flattened, dict) and set(flattened) == set(fields))
        require(all(isinstance(flattened[field], str) for field in fields))
        encrypted = ".".join(flattened[field] for field in fields)
    require(re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){4}", encrypted))
    return encrypted


def validate(bundle, fingerprint, ip_names):
    require(bundle.is_absolute() and bundle.is_dir())
    require(not any(
        name in entry.name.lower()
        for entry in bundle.iterdir()
        for name in ("root_ca_key", "root-ca.key", "root.key")
    ))
    root, signer, signer_key, jwk, jwe = (
        bundle / name for name in (
            "root_ca.crt", "intermediate_ca.crt", "intermediate_ca_key",
            "provisioner.jwk", "provisioner.jwe",
        )
    )
    for source in (root, signer, signer_key, jwk, jwe):
        require(source.is_file() and not source.is_symlink())

    for cert in (root, signer):
        pem = cert.read_bytes()
        require(pem.count(b"-----BEGIN CERTIFICATE-----") == 1 and b"PRIVATE KEY" not in pem)
        require(b"CA:TRUE" in openssl("x509", "-in", str(cert), "-noout", "-ext", "basicConstraints"))
    require(signer_key.read_bytes().strip().startswith(b"-----BEGIN ENCRYPTED PRIVATE KEY-----"))
    root_der = openssl("x509", "-in", str(root), "-outform", "DER")
    signer_der = openssl("x509", "-in", str(signer), "-outform", "DER")
    require(hashlib.sha256(root_der).hexdigest() == fingerprint.lower())
    require(root_der != signer_der)
    openssl("verify", "-check_ss_sig", "-CAfile", str(root), str(root), str(signer))
    root_pub = openssl("x509", "-in", str(root), "-pubkey", "-noout")
    signer_pub = openssl("x509", "-in", str(signer), "-pubkey", "-noout")
    key_pub = openssl(
        "pkey", "-in", str(signer_key), "-passin", "env:STEP_CA_VALIDATION_PASSWORD", "-pubout",
    )
    require(root_pub != signer_pub and key_pub == signer_pub)

    provisioner = json.loads(jwk.read_text(encoding="utf-8"))
    require(isinstance(provisioner, dict))
    require(provisioner.get("kty") in {"EC", "RSA", "OKP"} and provisioner.get("kid"))
    require(not {"d", "p", "q", "dp", "dq", "qi", "oth", "k"} & provisioner.keys())
    encrypted_provisioner_key = compact_jwe(jwe)
    for address in json.loads(ip_names):
        ipaddress.ip_address(address)
    return encrypted_provisioner_key


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("fingerprint")
    parser.add_argument("ip_names")
    parser.add_argument("--emit-provisioner", action="store_true")
    args = parser.parse_args()
    try:
        require(bool(os.getenv("STEP_CA_VALIDATION_PASSWORD")))
        encrypted_provisioner_key = validate(args.bundle, args.fingerprint, args.ip_names)
        if args.emit_provisioner:
            print(encrypted_provisioner_key)
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        sys.exit("Offline CA bundle validation failed.")
