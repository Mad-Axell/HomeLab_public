# base_apparmor

Checks AppArmor and the PID 1 seccomp filter in LXC.

## Actions and resources

Uses systemd-detect-virt to verify the boundary. On a host reads the AppArmor enabled module parameter. For LXC delegates reads to the PVE parent. Resolves the init PID via lxc-info, checks the enforcing outer lxc-VMID_ profile and Seccomp 2 via host procfs, and rejects a PID change. Missing evidence or confinement stops the run. Does not load profiles or modify services or files. PID 1 does not prove coverage of all child processes.

## Requirements

Linux, systemd and readable procfs on PVE or sysfs on the host. Requires gathered facts and become. No secret inputs or additional collections.

## Variables

| Name | Type | Default | Purpose |
|---|---|---|---|
| `base_apparmor_scope` | string | `null` | Required host or lxc |
| `base_apparmor_node` | string | `null` | Required PVE inventory alias with become for LXC |
| `base_apparmor_vmid` | integer | `null` | Required CT identifier for LXC |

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
        base_apparmor_node: "{{ hostvars[inventory_hostname].proxmox.node }}"
        base_apparmor_vmid: "{{ hostvars[inventory_hostname].proxmox.vmid }}"
```

## Check / diff

Read-only probes run in `--check --diff`. File previews depend on module support. Sensitive content is excluded from reports.
