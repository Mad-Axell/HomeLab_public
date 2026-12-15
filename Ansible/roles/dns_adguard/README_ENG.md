# dns_adguard

This role installs AdGuard Home, creates a minimal DNS configuration, and manages its systemd service on Debian.

## What it does

- Downloads and installs AdGuard Home.
- **Seeds** the DNS and web-interface configuration — only when none exists yet.
- Manages the `AdGuardHome` service; configuration changes notify a restart handler.

> ⚠ **The role deliberately does not manage the configuration of a running
> instance.** After the first start AdGuard Home owns `AdGuardHome.yaml` and
> rewrites it with its full state: blocklists, allowlists, DNS rewrites, client
> list, filtering rules and the admin password hash. The role's template holds
> only the minimum needed to start once, so writing it again would **delete all
> of that**. The task is therefore guarded by
> `force: {{ dns_adguard_config_force }}`, false by default.
>
> Consequence: `dns_adguard_dns_port`, `dns_adguard_web_port`,
> `dns_adguard_admin_user` and `dns_adguard_upstream_dns` apply **at creation
> only**. Change them on a running instance through the AdGuard Home API or web
> interface. A role run prints an explicit message about this, so an unchanged
> run is not mistaken for an applied one.
>
> Resetting an instance to a bare configuration is possible on purpose:
> `-e dns_adguard_config_force=true`. That destroys its current state.

Set string lists `local_ptr_upstreams`, `private_networks`, `bootstrap_dns`,
`fallback_dns` and `ratelimit_whitelist`, the integer `ratelimit`,
and boolean fields `use_private_ptr_resolvers`,
`hostsfile_enabled`, `cache_enabled`, `enable_dnssec` and `aaaa_disabled`
through `dns_adguard_seed_dns_options`. Supply fields supported by your
version. Use `false` to disable a setting and `[]` to clear a list.
Provide the tested input schema version in `dns_adguard_seed_schema_version`
for a nonempty mapping. The configuration migrator uses this version.
It does not select the application release. These fields apply when writing the seed.

## Requirements

- Debian or Ubuntu, `become: true`, and access to the release archive URL.
- Required `vault_dns_adguard_admin_password_hash` secret from `VARS/secrets.yml`.

## Managed resources

- Packages: none.
- Files: `/opt/AdGuardHome`, the systemd unit, and `AdGuardHome.yaml` (the last one at creation only, see the warning above).
- Services: `AdGuardHome`.
- Users/groups: none.
- Firewall/API objects: none.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `dns_adguard_debug_mode` | boolean | no | `false` | Reports whether the role changed anything. |
| `dns_adguard_archive_url` | string | no | official URL | AdGuard Home archive. |
| `dns_adguard_archive_sha256` | string / null | no | `null` | Publisher SHA-256 as 64 hex characters. When set, the role downloads and verifies the archive before extraction. Downloads use a 30-second timeout and bounded retries. |
| `dns_adguard_verified_archive_path` | string | no | `{{ dns_adguard_install_dir }}/.install-archive.tar.gz` | Temporary file for the verified archive. Removed after successful extraction. |
| `dns_adguard_install_dir` | string | no | `"/opt/AdGuardHome"` | Installation directory. The role applies mode 0755 on creation and preserves existing permissions on repeat runs. |
| `dns_adguard_service_name` | string | no | `"AdGuardHome"` | systemd service name. |
| `dns_adguard_service_state` | string | no | `"started"` | Stable service state. |
| `dns_adguard_service_enabled` | boolean | no | `true` | Enables service at boot. |
| `dns_adguard_config_force` | boolean | no | `false` | Overwrite an existing `AdGuardHome.yaml`. **Destroys the instance state**; deliberate resets only. |
| `dns_adguard_dns_port` | integer | no | `53` | DNS port. Creation only. |
| `dns_adguard_web_port` | integer | no | `3000` | Web-interface port. Creation only. |
| `dns_adguard_admin_user` | string | no | `"admin"` | Web-interface user. Creation only. |
| `dns_adguard_upstream_dns` | list | no | `["127.0.0.1:5335"]` | Upstream DNS servers. Creation only. |
| `vault_dns_adguard_admin_password_hash` | string | yes | - | Administrator password hash from Vault. |
| `dns_adguard_seed_dns_options` | mapping | no | `{}` | Additional initial DNS fields. Includes `ratelimit` (nonnegative integer) and `ratelimit_whitelist` (list of individual IP address strings). |
| `dns_adguard_seed_filters` | list | no | `[]` | Initial HTTPS filter entries with `name`, unique `url`, and boolean `enabled`. The template assigns unique numeric IDs in list order. |
| `dns_adguard_seed_user_rules` | list | no | `[]` | Initial custom filtering rules, including local DNS exceptions. |
| `dns_adguard_seed_schema_version` | integer or null | with nonempty seed options | `null` | Input schema version for the seed. |
| `dns_adguard_seed_dns_option_types` | mapping | internal | See defaults | Supported DNS fields and value types. |
| `dns_adguard_api_username` | string or null | with `dns_api` | `null` | Existing user with access to the AdGuard Home administration API. |
| `vault_dns_adguard_api_password` | string | with `dns_api` | – | API password provided by the caller's secret variables. |
| `dns_adguard_api_dns_options` | mapping | with `dns_api` | `{}` | DNS fields returned by the installed version's API and their desired values. |

## Usage

```yaml
---
- name: Configure AdGuard Home
  hosts: dns
  become: true
  roles:
    - role: dns_adguard
      vars:
        dns_adguard_upstream_dns: ["127.0.0.1:5335"]
```

For runtime settings call `ansible.builtin.import_role` with `name: dns_adguard`
and `tasks_from: dns_api`. The role reads the current values and posts fields
that differ to the AdGuard Home API on loopback at `dns_adguard_web_port`.
AdGuard Home reconfigures its DNS listener when the API requires it.

## Check mode and diff mode

Check mode skips downloading and extracting the verified archive on a fresh install. Registering the systemd service also has check-mode limitations. The configuration template uses `no_log: true` and `diff: false`, so the secret hash is not displayed.

The `dns_api` entry point reads current settings during check mode and
reports planned field names. During apply it reads the settings again
and verifies the result. Credentials and API values are omitted from Ansible
output.

An empty bootstrap list is also checked in the persisted configuration.
AdGuard Home can populate default bootstrap servers in its runtime view
even when the saved list is empty.

## Dependencies

- None
