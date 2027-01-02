# base_auditd

Checks host auditd and optionally installs the service and a rules file.

## Actions and resources

Rejects containers. With auditctl available reads kernel status and counts rules tagged ansible_integrity. Management installs the auditd package and enables and starts the service. Writes /etc/audit/rules.d/60-ansible-integrity.rules for b32 and b64 writes and attribute changes. End directory names with /. Does not flush or reload global rules. Load new rules and compare auditctl -l in a separate window. Counts alone cannot prove equivalence. With a missing package check mode only predicts installation.

## Requirements

Debian or Ubuntu x86_64 host with systemd. Requires auditctl privileges. Requires gathered facts and become. No secret inputs or additional collections.

## Variables

| Name | Type | Default | Purpose |
|---|---|---|---|
| `base_auditd_manage` | boolean | `false` | Install service and persist rules |
| `base_auditd_paths` | list | `defaults/main.yml` | Account files, sudo, PAM, SSH and audit paths in /etc |
| `base_auditd_debug_mode` | boolean | `false` | Summary tagged debug |

## Example

```yaml
---
- name: Inspect Linux controls
  hosts: linux_group
  gather_facts: true
  become: true
  roles:
    - role: base_auditd
      vars:
        base_auditd_manage: false
```

## Check / diff

Read-only probes run in `--check --diff`. File previews depend on module support. Sensitive content is excluded from reports.
