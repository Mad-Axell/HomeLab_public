# proxmox_recovery_access

## Behavior

Checks the local route and three ARP replies against the expected MAC. Adds one inbound TCP permit per target before the existing IN DROP. Both endpoints use /32. Checks the active IPv4 filter and rolls back its own writes on publication or verification errors unless a concurrent change prevents restoration. The MAC check is a precondition. Routing and filtering use IP addresses. Application authentication remains required.

## Requirements and dependencies

Run as root with the exact node alias as --limit. Use classic pve-firewall, Python 3, Perl PVE::Tools, iputils arping, iproute2 and iptables-save. Only ansible.builtin is required. The node alias must equal its short hostname. Targets need ansible_host. Local guests need proxmox.node, type (vm or lxc), vmid, and static filtered net0 on the source bridge. The VM uses ipconfig0. No role secrets.

## Managed resources

Existing host.fw and guest firewall files owned by proxmox_host_firewall, proxmox_vm_enroll or proxmox_lxc_firewall. Backups under /var/backups/pve-recovery-*, advisory lock under /run/lock. No handlers. The role only adds permits. Keep full policy generators aligned and review removal separately.

## Variables

| Input | Type | Default | Required | Meaning |
|---|---|---|---|---|
| proxmox_recovery_access_binding | dict | null | yes | Source IPv4 address and mac |
| proxmox_recovery_access_targets | list | null | yes | One host alias and integer port per policy |
| proxmox_recovery_access_debug_mode | bool | false | no | Report changed rules and backup path |

## Usage

Use --limit hypervisor with corresponding inventory records and a verified local source.

```yaml
- hosts: hypervisor
  gather_facts: false
  become: true
  roles:
    - role: proxmox_recovery_access
      vars:
        proxmox_recovery_access_binding:
          address: "192.0.2.35"
          mac: "02:00:00:00:00:35"
        proxmox_recovery_access_targets:
          - {host: hypervisor, port: 8006}
          - {host: automation, port: 22}
        proxmox_recovery_access_debug_mode: true
```

## Check mode and diff mode

Checks the current compilation, source and rule placement without publishing. With debug enabled, --check --diff shows proposed additions. Only apply compiles the changed files and verifies convergence. The debug tag alone does not run reconciliation.
