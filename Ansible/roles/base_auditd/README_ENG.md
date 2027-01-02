# base_auditd

Checks host auditd and optionally installs the service and a rules file.

## Actions and resources

Refuses containers. Queries systemd and auditctl, compares daemon PID, lost records, queue, disk policy and a multiset of active ansible_integrity rules (architecture, file/directory, action, permissions and key). A match cannot exclude earlier suppressing rules. Management installs auditd with policy-rc.d 101. Starting an inactive service requires approval and an empty mutable kernel without a listener. Review all distribution rules first. A systemd dependency may run augenrules --load including the distribution reset directive. Stages /etc/audit/rules.d/60-ansible-integrity.rules mode 0600 for b32 and b64 after startup. End directory names with /. Normal runs do not explicitly load the staged file. Boot may load it.

Only tasks_from: sandbox with the audit_fixture console plugin accepts an isolated KVM guest named audit-fixture with lo only. After a normal managed run, verifies the exact staged file, loads it only into an empty enabled kernel, checks the active set and a successful fchmod event on a temporary file under /etc/ssh, then removes the file. Requires /etc/ssh/ in the policy. Conflicting rules stop the test. No global reset or automatic rollback. No external delivery test. Debug prints only aggregate evidence.

## Requirements

Debian or Ubuntu x86_64 host with systemd. Requires auditctl privileges. Requires gathered facts and become. No secret inputs or additional collections.

## Variables

| Name | Type | Default | Purpose |
|---|---|---|---|
| `base_auditd_manage` | boolean | `false` | Install service and persist rules |
| `base_auditd_paths` | list | `defaults/main.yml` | Account files, sudo, PAM, SSH and audit paths in /etc |
| `base_auditd_debug_mode` | boolean | `false` | Summary tagged debug |
| base_auditd_wa_calls | string | defaults/main.yml | Accepted complete perm=wa expansion for audit 4.0.2. Other explicit lists report drift. |
| base_auditd_start_approved | boolean | false | Authorize first start and distribution loader |
| base_auditd_exercise_approved | boolean | false | Authorize the offline exercise only |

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

Python 3, systemctl and auditctl are required for coverage. The sandbox also uses ausearch and the private console plugin. Check mode skips the event and live load. Without auditctl it can only predict package installation.
