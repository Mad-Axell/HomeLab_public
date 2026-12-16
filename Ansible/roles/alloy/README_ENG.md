# alloy

Setting `alloy_audit_loki_url` enables the mTLS profile. It sends
warnings and errors to operations and selected authentication and
management journal entries to audit. Credential-like lines are dropped.
Both writers use a WAL with a 12-hour segment age. The role requires
mTLS settings when a Loki client certificate already exists.

| Additional input | Default | Purpose |
|---|---|---|
| `alloy_deb_source` | `null` | Verified Debian package on the controller |
| `alloy_audit_loki_url` | `null` | Audit HTTPS push URL and mTLS profile flag |
| `alloy_mtls_certificate` | `null` | Sender's certificate chain |
| `alloy_mtls_ca` | `null` | CA certificate used to verify the gateway |
| `vault_alloy_mtls_key` | External secret | Sender private key |
| `alloy_dns_log_file` | `null` | Restricted, prefiltered DNS log read by Alloy |
| `alloy_dns_loki_url` | `null` | Separate HTTPS write route for the DNS security tenant |
| `alloy_guest_lifecycle_enabled` | `false` | Forward structured guest lifecycle events using their guest labels |
| `alloy_stream_service` | `inventory_hostname` | Service label |
| `alloy_stream_target` | `inventory_hostname` | Source label |

The role installs Grafana Alloy — the supported successor of Promtail — on
Debian from the official Grafana APT repository (`apt.grafana.com`) and
configures it as a log collection agent: the systemd journal and
`/var/log/*.log` files are pushed to Loki over the push API. Debian ships no
`alloy` package, so the vendor repository is the installation source.

## What it does

- Validates the platform (Debian) and the required `alloy_loki_url` before
  any change.
- Installs `ca-certificates` and `python3-apt`, downloads the Grafana
  signing key into `/etc/apt/keyrings`, and registers the `apt.grafana.com`
  repository through `signed-by` (no deprecated `apt-key`).
- Installs the `alloy` package and its packaged systemd unit.
- Creates `/var/log/journal` when missing and the Alloy data directory
  (`/var/lib/alloy/data`) holding the WAL, file positions and component
  state.
- Adds the `alloy` user to the `adm` and `systemd-journal` groups so the
  agent can read `/var/log` and journald.
- Renders `/etc/default/alloy`: `CONFIG_FILE`, `CUSTOM_ARGS` with the
  metrics listen address, `--storage.path` and `--disable-reporting=true`.
- Renders the systemd drop-in `limits.conf` with `MemoryMax` (and an
  optional `CPUQuota`).
- Renders `/etc/alloy/config.alloy` (River format): `loki.source.journal`
  and `loki.source.file` sources, the `unit` relabel from
  `__journal__systemd_unit`, extra journal jobs from
  `alloy_extra_journal_jobs`, and a `loki.write` endpoint with the default
  WAL. The file is checked with `alloy validate` before it is put in place.
- Manages the `alloy` service (steady state `started`/`stopped`); restart
  and daemon-reload run only through handlers on changes.

## Requirements

- Target OS: Debian (`ansible_facts.os_family == "Debian"`).
- Privileges: `become: true` — the role installs packages, writes under
  `/etc`, and manages systemd.
- Network: host reachability of `apt.grafana.com` (for installation) and
  Loki (for log delivery).
- A reachable Loki push API endpoint in `alloy_loki_url`.

## Managed resources

- Packages: `ca-certificates`, `python3-apt`, `alloy`
- Files: `/etc/apt/keyrings/grafana.asc`, `grafana.list` (apt repo),
  `/var/log/journal`, `/var/lib/alloy/data`, `/etc/default/alloy`,
  `/etc/systemd/system/alloy.service.d/limits.conf`, `/etc/alloy/config.alloy`
- Services: `alloy`
- Users/groups: the `alloy` user receives the `adm` and `systemd-journal`
  groups
- Firewall/API objects: none

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `alloy_loki_url` | string | yes | `null` | Loki push API endpoint; the role fails before changes without it. |
| `alloy_repository_url` | string | no | `"https://apt.grafana.com"` | Grafana APT repository URL. |
| `alloy_repository_suite` | string | no | `"stable"` | Repository suite. |
| `alloy_repository_component` | string | no | `"main"` | Repository component. |
| `alloy_repository_arch` | string | no | `"amd64"` | Pinned APT architecture. |
| `alloy_repository_key_url` | string | no | `"https://apt.grafana.com/gpg-full.key"` | Signing key URL. |
| `alloy_keyring_directory` | string | no | `"/etc/apt/keyrings"` | Keyring directory. |
| `alloy_keyring_file` | string | no | `"grafana.asc"` | Key file name (shared with the promtail role). |
| `alloy_prerequisite_packages` | list | no | `["ca-certificates", "python3-apt"]` | Packages needed before the repository. |
| `alloy_packages` | list | no | `["alloy"]` | Packages installed from the Grafana repository. |
| `alloy_http_listen_address` | string | no | `"0.0.0.0"` | Metrics endpoint listen address. |
| `alloy_http_listen_port` | int | no | `9080` | Metrics endpoint listen port. |
| `alloy_storage_path` | string | no | `"/var/lib/alloy/data"` | WAL, positions, component state. |
| `alloy_journal_path` | string | no | `"/var/log/journal"` | journald directory. |
| `alloy_journal_max_age` | string | no | `"12h"` | First-read journal lookback. |
| `alloy_varlog_path` | string | no | `"/var/log/*.log"` | varlogs file glob. |
| `alloy_instance_label` | string | no | `{{ ansible_facts.nodename }}` | Value of the `instance` label. |
| `alloy_extra_journal_jobs` | list | no | `[]` | Extra journal jobs; keys: `name`, `keep_source_label`, `target_label`, optional `job_label`, `keep_regex`, `path`, `max_age`. |
| `alloy_memory_max` | string | no | `"256M"` | systemd `MemoryMax`. |
| `alloy_cpu_quota` | string or null | no | `null` | systemd `CPUQuota`; null omits it. |
| `alloy_service_user` | string | no | `"alloy"` | Service account name. |
| `alloy_user_groups` | list | no | `["adm", "systemd-journal"]` | Supplementary groups. |
| `alloy_config_path` | string | no | `"/etc/alloy/config.alloy"` | Managed configuration path. |
| `alloy_env_path` | string | no | `"/etc/default/alloy"` | Unit environment file. |
| `alloy_dropin_directory` | string | no | `"/etc/systemd/system/alloy.service.d"` | Drop-in directory for limits. |
| `alloy_service_name` | string | no | `"alloy"` | Service name. |
| `alloy_service_state` | string | no | `"started"` | Steady state: `started`/`stopped`. |
| `alloy_service_enabled` | bool | no | `true` | Start service on boot. |
| `alloy_debug_mode` | bool | no | `false` | Debug output after changes. |

## Usage

```yaml
---
- name: Install the logs agent
  hosts: monitored_hosts
  become: true
  roles:
    - role: alloy
      vars:
        alloy_loki_url: "http://loki.example.invalid:3100/loki/api/v1/push"
```

## Handlers

- `Reload systemd manager` — `daemon_reload` when the drop-in changes.
- `Restart Alloy` — restarts the service when the env file, drop-in,
  configuration, or group membership changes.

## Check mode and diff mode

The role supports:

```bash
ansible-playbook playbook.yml --check --diff
```

All file tasks show a diff naturally. `apt`, `get_url` and
`systemd_service` predict changes correctly in check mode.

## Dependencies

- None

## Notes

- Alloy buffers entries in a WAL inside `alloy_storage_path` and catches up
  with Loki after a temporary outage; `MemoryMax` only bounds the live
  working set.
- File and journal read positions live in `alloy_storage_path` and are not
  migrated from Promtail: on agent replacement the journal is re-read back
  to `alloy_journal_max_age` and the current `/var/log/*.log` files are
  re-sent. Plan a one-time event duplication during migration.
- `alloy_keyring_file` matches the promtail role's key file: both roles
  idempotently manage the same key and the same apt repository.
- The role uses no secrets; a `vars_files` include of `VARS/secrets.yml`
  in the playbook is not required for it.
