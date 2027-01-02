# base_update_debian

This role refreshes the APT index and installed Debian packages separately from application package installation.

## What it does

- Refreshes the APT index using the configured cache lifetime.
- Upgrades installed packages with the selected APT mode.

## Requirements

- Debian/Ubuntu with gathered Ansible facts.
- `become: true`.

## Managed resources

- Packages: any installed package can be upgraded.
- Files: the APT index in `/var/lib/apt/lists`.
- Automatic mode requires systemd and working Debian or Ubuntu security sources. Installs `unattended-upgrades`, writes `/etc/apt/apt.conf.d/99zz-ansible-security` and enables and starts `apt-daily.timer` and `apt-daily-upgrade.timer`.
- Replaces the unattended origin lists with the current release security pocket. Automatic reboot is disabled. Package upgrades may restart services. Verify with `apt-config dump` and `unattended-upgrade --dry-run` in the guest. Check mode cannot confirm delivery. Tag `debug` reports changes when debugging is enabled.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `base_update_debian_debug_mode` | boolean | no | `false` | Reports whether the role changed anything. |
| `base_update_debian_cache_valid_time` | integer | no | `86400` | APT index cache lifetime in seconds. |
| `base_update_debian_upgrade_mode` | string | no | `"dist"` | APT mode: `safe`, `full`, or `dist`. |
| `base_update_debian_upgrade_packages` | boolean | no | `true` | Upgrade installed packages on this run. |
| `base_update_debian_security_auto` | boolean | no | `false` | Enable daily security updates. False leaves existing policy untouched. |

## Usage

```yaml
---
- name: Update Debian host
  hosts: debian_hosts_group
  become: true
  roles:
    - role: base_update_debian
      vars:
        base_update_debian_security_auto: true
```

## Check mode and diff mode

`ansible.builtin.apt` supports `--check`; package upgrades do not provide a meaningful content diff.

## Dependencies

- None.
