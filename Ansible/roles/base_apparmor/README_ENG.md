# base_apparmor

Checks AppArmor and the PID 1 seccomp filter in LXC.

## Actions and resources

Uses systemd-detect-virt to verify the boundary. On a host reads the AppArmor enabled module parameter. In LXC checks for a named enforcing label in /proc/1/attr/current and Seccomp 2 in /proc/1/status. Missing evidence or confinement stops the run. Does not load profiles or modify services or files. PID 1 does not prove coverage of all child processes.

## Requirements

Linux, systemd and readable procfs in LXC or sysfs on the host. Requires gathered facts and become. No secret inputs or additional collections.

## Variables

| Name | Type | Default | Purpose |
|---|---|---|---|
| `base_apparmor_scope` | string | `null` | Required host or lxc |

## Example

```yaml
---
- name: Inspect Linux controls
  hosts: linux_group
  gather_facts: true
  become: true
  roles:
    - role: base_apparmor
      vars:
        base_apparmor_scope: "lxc"
```

## Check / diff

Read-only probes run in `--check --diff`. File previews depend on module support. Sensitive content is excluded from reports.
