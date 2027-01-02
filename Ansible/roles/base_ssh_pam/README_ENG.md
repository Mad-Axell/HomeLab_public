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

## Offline exercise

Only `tasks_from: sandbox` over community.proxmox.proxmox_pct_remote. Requires an isolated unprivileged Debian 13 LXC with lo only, PCT root, gathered facts, AppArmor and seccomp, systemd, OpenSSH with PAMServiceName and this role's baseline snippet, Python 3, sudo with base_sudo policy, pamtester, pam_faillock and pam_pwquality with a dictionary. Check the boundary and console first. Both additional inputs are strings defaulting to null. base_ssh_pam_test_user is a dedicated local disposable user with a single ! in the shadow password field, no supplemental groups, SSH keys or sudo permissions. Its password will be replaced and finally reset to a locked state. base_ssh_pam_quality_module is an absolute path to a trusted root-controlled pam_pwquality.so.

A separate sandbox-access PAM service tests a minimum length of 14, three classes, three failures in 300 seconds and a 60-second password lock. Tests rejection, console reset of an isolated tally and automatic recovery after a second lock with a 62-second wait. Listeners run as transient systemd services. The audit-send-errors-N marker counts pam_faillock errors sending to Linux Audit. PASS covers functional checks and the local journal. Verify Audit and Wazuh delivery separately. A temporary loopback sshd switches to key-only after a successful login. Verifies scope of sudo by permitting id -u, rejecting id -g and testing absence of caching. Reads journal events after a cursor. The disposable key, password and grant never leave the guest. Finally removes temporary /etc/pam.d/sandbox-access, /etc/sudoers.d/81-sandbox-access and test data in /run. Journal events, a lock file and test password change records remain. Inspect those paths and account lock via console after forced interruption. Regular access policy is unchanged. Check mode checks prerequisites only. Temporary probes do not count as persistent changes. The debug tag provides a summary without log contents.

```yaml
- name: Test offline access
  hosts: offline_fixture
  tasks:
    # Validate a disposable user after checking the console.
    # Проверяем одноразового пользователя после проверки консоли.
    - name: Test the independent listener
      ansible.builtin.import_role:
        name: base_ssh_pam
        tasks_from: sandbox
      vars:
        base_ssh_pam_recovery_confirmed: true
        base_ssh_pam_test_user: "probe"
        base_ssh_pam_quality_module: "/usr/lib/x86_64-linux-gnu/security/pam_pwquality.so"
```
