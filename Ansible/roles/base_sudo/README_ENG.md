# base_sudo

## Actions and resources

Sets timestamp_timeout=0, passwd_tries=1, use_pty and env_reset for one local user in /etc/sudoers.d/70-ansible-<name> with mode 0440. Grants no commands and does not override NOPASSWD or later settings. Runs visudo before writing, on the candidate and on the complete tree including the file. Restores the backup or removes a new file if final validation fails. The file is owned by this role. Review the old policy separately when changing the username.

## Requirements and variables

Debian 13, sudo, getent, root privileges, standard includedir and a tested console. No external secrets, collections or handlers.

| Name | Type | Default | Purpose |
|---|---|---|---|
| base_sudo_user | string | null | Required local name with UID 1000–65533 |
| base_sudo_recovery_confirmed | boolean | false | Confirm independent recovery before writing |
| base_sudo_debug_mode | boolean | false | Change summary with debug tag |

## Example

```yaml
- name: Apply a scoped sudo policy
  hosts: operators
  become: true
  roles:
    - role: base_sudo
      vars:
        base_sudo_user: "operator"
        base_sudo_recovery_confirmed: true
```

## Check / diff

Validates inputs and current policy. Predicts a write with content diff suppressed. Checking the resulting file and actual password prompt requires a real run and a separate sudo test.
