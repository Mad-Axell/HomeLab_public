# step_ca role

Installs step-ca (smallstep) from pinned `.deb` GitHub releases and performs
the one-shot CA initialization with an ACME provisioner.

## What it does

- Downloads `step-cli` and `step-ca` `.deb` packages from GitHub releases
  (pins in defaults) and installs them via `apt`.
- Writes the CA key password file `{{ step_ca_state_dir }}/password.txt`
  (0600) — required by `step ca init` and by every service start (the packaged
  systemd unit reads it to decrypt the CA keys).
- Runs `step ca init --acme` once: creates root+intermediate keys,
  `config/ca.json`, the JWK provisioner `{{ step_ca_provisioner_name }}` and
  the ACME provisioner `{{ step_ca_acme_provisioner_name }}`.
- Enables and starts `step-ca.service`, verifies the ACME directory endpoint.

## Requirements

- Debian-like target with systemd; egress to github.com /
  objects.githubusercontent.com.
- `vault_step_ca_password` — the CA key password secret (the playbook loads
  the secrets file; it is not declared in defaults).

## Managed resources

- `/tmp/step-{cli,ca}_*-1_amd64.deb` — downloaded packages.
- `{{ step_ca_state_dir }}` (`/etc/step-ca`): `password.txt`, `config/ca.json`,
  `secrets/`, `certs/`, `db/` — all CA key material.
- systemd: `step-ca.service` enabled+started.

## Variables

See `defaults/main.yml` — every entry is commented. Key ones:
`step_ca_version` / `step_ca_step_cli_version` (version pins),
`step_ca_dns_name` (required, CA DNS name), `step_ca_listen_port`,
`step_ca_name`, `step_ca_provisioner_name`, `step_ca_acme_provisioner_name`,
`step_ca_state_dir`, `step_ca_debug_mode`.

Required secret inputs: `vault_step_ca_password`.

## Example

```yaml
- hosts: ca
  roles:
    - role: step_ca
      vars:
        step_ca_dns_name: "ca.dragons-nest.home.arpa"
```

## Limitations

- `step ca init` is one-shot: skipped when `config/ca.json` exists
  (re-initialization is a manual CA-replacement procedure).
- Changing `vault_step_ca_password` after init does not re-encrypt CA keys —
  treat it as a destructive operation outside the role.
- `--check --diff`: dpkg/stat checks are honest, the uri verification and
  init step follow module check-mode behavior.
