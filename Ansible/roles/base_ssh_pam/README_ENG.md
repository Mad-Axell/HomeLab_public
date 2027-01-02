# base_ssh_pam

Checks SSH, PAM and Wazuh service state. Access changes are separate.

## Actions and resources

report reads sshd -T, checks common-auth in sshd and sudo and reports local agent status without enrollment. ssh backs up and writes /etc/ssh/sshd_config.d/00-ansible-access.conf. Caps MaxAuthTries at four, disables empty passwords, X11 and user environment, and sets VERBOSE. Checks combined sshd -T before handler Apply verified SSH policy. Reloads an active standalone service with CanReload=yes. With a single active ssh.socket, Accept=no, Triggers=ssh.service and service KillMode=process it restarts only ssh.service. New connections may briefly pause. Unknown activation models stop the role before writing. File validation cannot guarantee handler success. Recover via console if the handler fails. Restores the old file or removes the new one on validation failure. Test Match contexts separately. pam backs up /etc/pam.d/sshd and adds optional pam_faildelay.so requesting three seconds for PAM failures. Existing delays are preserved. Test a new login before closing the original session. No password, key, global PAM or sudo changes. Check mode cannot confirm login or service reload.

## Requirements

Debian or Ubuntu, OpenSSH Server, PAM, sudo and systemd. Writes require UsePAM yes, standard chains and tested console access. Requires gathered facts and become. No secret inputs or additional collections.

## Variables

| Name | Type | Default | Purpose |
|---|---|---|---|
| `base_ssh_pam_mode` | string | `report` | One of report, ssh, pam |
| `base_ssh_pam_recovery_confirmed` | boolean | `false` | Confirm recovery access before changes |
| `base_ssh_pam_debug_mode` | boolean | `false` | Summary tagged debug |

## Example

```yaml
---
- name: Inspect Linux controls
  hosts: linux_group
  gather_facts: true
  become: true
  roles:
    - role: base_ssh_pam
      vars:
        base_ssh_pam_mode: "report"
```

## Check / diff

Read-only probes run in `--check --diff`. File previews depend on module support. Sensitive content is excluded from reports.
