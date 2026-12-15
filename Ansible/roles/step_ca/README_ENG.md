# step_ca

## What it does

Installs the pinned Smallstep packages and imports a signed intermediate CA.
Validates the bundle on the Ansible controller before changing the target.
The offline root private key stays outside the controller bundle and the
service host. Provisioning stops if an existing legacy root key is found.
The role starts step-ca, applies an exact SAN allowlist and verifies the HTTPS
endpoint against the pinned root. ACME can be enabled for HTTP-01.

## Requirements

Debian amd64 with systemd. The controller needs Python and OpenSSL.
Run the offline ceremony first and verify the root SHA-256 fingerprint
through an independent channel. The protected, absolute bundle path on the
Ansible controller contains these regular files:

| File | Contents |
| --- | --- |
| `root_ca.crt` | One public offline root certificate in PEM |
| `intermediate_ca.crt` | One intermediate CA certificate signed by that root |
| `intermediate_ca_key` | Matching encrypted PKCS#8 private key |
| `provisioner.jwk` | Public JWK used by the local issuer workflow |
| `provisioner.jwe` | Encrypted provisioner key in compact JWE or native Smallstep flattened JSON |

The intermediate and JWE use the supplied `vault_step_ca_password`
for compatibility with the local issuer workflow. Bundle files and
passwords are supplied outside the role.

## Changed resources

The `step-cli` and `step-ca` packages, the service account and group,
the CA state directory, and `/etc/systemd/system/step-ca.service`.
The handler restarts step-ca when the service configuration or imported
material changes. Enabling the daemon and verifying its HTTPS endpoint are
part of the role.

## Variables

| Input | Default | Purpose |
| --- | --- | --- |
| `step_ca_version`, `step_ca_step_cli_version` | `0.30.2`, `0.31.0` | Pinned CA and CLI versions |
| `step_ca_deb_url`, `step_ca_step_cli_deb_url` | GitHub release assets | CA and CLI Debian packages |
| `step_ca_deb_sha256`, `step_ca_step_cli_deb_sha256` | SHA-256 of the pinned packages | Update the matching digest when the package changes |
| `step_ca_deb_cache_dir` | `/var/cache/step-ca` | Root-owned cache for verified packages |
| `step_ca_dns_name` | Required | Service hostname and TLS identity |
| `step_ca_listen_port` | `443` | HTTPS port |
| `step_ca_bundle_dir` | Required | Absolute protected path on the controller |
| `step_ca_root_sha256` | Required | Independently verified root SHA-256 fingerprint, 64 hex characters |
| `step_ca_allowed_dns_names`, `step_ca_allowed_ip_addresses` | `[]`, `[]` | Additional exact DNS names and IP addresses allowed for issuance |
| `step_ca_provisioner_name` | `admin` | JWK provisioner name |
| `step_ca_acme_enabled`, `step_ca_acme_provisioner_name` | `false`, `acme` | Enable the HTTP-01 provisioner and choose its name |
| `step_ca_state_dir` | `/etc/step-ca` | Configuration, certificates and database |
| `step_ca_user`, `step_ca_group` | `step-ca` | System account and group |
| `step_ca_password_file_mode` | `0600` | Mode of the local password file |
| `step_ca_claims_min`, `step_ca_claims_default`, `step_ca_claims_max` | `5m`, `168h`, `168h` | Leaf certificate lifetimes |
| `step_ca_debug_mode` | `false` | Enable the safe `debug` summary |
| `vault_step_ca_password` | Required secret | Decrypts the signer key and the issuer JWE |

## Usage

```yaml
roles:
  - role: step_ca
    vars:
      step_ca_dns_name: "ca.example.test"
      step_ca_bundle_dir: "{{ ca_bundle_path }}"
      step_ca_root_sha256: "{{ ca_root_pin }}"
      step_ca_allowed_dns_names:
        - "database.example.test"
```

Supply `ca_bundle_path`, `ca_root_pin` and `vault_step_ca_password` from
the calling play.

## Check mode and diff mode

When a fresh host still needs the CA group or account, check mode skips file
ownership changes that require those identities. The service restart handler
does not run in check mode.

The bundle checks run even in check mode. Package installation, material
import and the HTTPS probe run only in normal mode. Diffs are suppressed
for imported material and configuration containing an encrypted key.
