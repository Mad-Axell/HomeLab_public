# proxmox_vm_enroll

In peers_only, optional `proxmox_vm_enroll_peers.scraper` takes a private IPv4 `source` outside the VM subnet and a `state` of present, absent or preserve for inbound TCP 9100. Changes require the full peer policy without temporary rules. Preserve retains an existing permit.

## Outbound SSH during adoption

With peers_only enabled, optionally set `proxmox_vm_enroll_peers.bootstrap_ssh`
to `{destination: "192.168.44.20", state: present}` (empty map by default).
The destination must be one of the registered sources. All inbound rules,
including any requested temporary source, must already match. Verify the device
identity separately. No DAD probe is sent. Only one VM-to-peer TCP 22 rule
is added. Run again with state absent immediately after the attempt, even on
failure. There is no automatic expiration. Removal does not restore access
on verification failure or terminate existing sessions. Apply checks the
live outbound chain. Check mode predicts the change without publishing.

## Temporary source

With peers_only and the complete baseline already installed, pass an optional
map under `proxmox_vm_enroll_peers` such as
`temporary: {source: "192.168.44.20", state: present}`. Empty by default.
Adds one private IPv4 outside the VM subnet for the same services without arping.
Pass absent for removal. Checks the active chain after applying and leaves
established sessions alone. Check mode only predicts changes. Regular deployment
stops on drift while the permit exists.

Enroll a staged Proxmox NoCloud VM with SSH attestation over the serial console.

## Requirements and changes

Run as root on PVE with classic pve-firewall, Python 3, PVE Perl, iputils arping and ssh-keygen. The controller needs ssh-keyscan, ssh-keygen and an existing SSH directory. Requires a static VM with serial0, disconnected single filtered NIC, ciupgrade=0, onboot=0, scsi0, ide2 cloudinit and a proxmox_lxc_firewall managed LXC on the same node.
Computed dictionaries proxmox_vm_enroll_vm and proxmox_vm_enroll_ctl resolve hostvars. The VM needs ansible_host, proxmox.node/type/vmid, proxmox_vm_disk_size and network with mac, bridge, prefix, null vlan_tag, firewall, gateway and dns_servers. The LXC needs ansible_host and proxmox node/type/vmid, the admin needs ansible_host. External vault_proxmox_vm_enroll_public_key must contain the public key.

Creates the VM firewall and adds only outbound SSH to this VM in the controller rules. Allows SSH from LXC, HTTPS from admin, DNS to the first resolver and NTP to the gateway. Sets Cloud-Init, starts VM, records ED25519 fingerprint at /var/lib/ansible-enroll-<VMID>.fingerprint and enables the link. Pins the verified key in operator known_hosts. A missing fingerprint keeps the link down pending console review. Will not re-enroll a stopped guest with a saved pin.

## Check mode

Validates inputs, state, current firewall compilation and IP via DAD without publishing. Diff hidden. New policy validation, console and SSH require apply. Tag debug reports changes only. No handlers.

## Variables

| Input | Type | Default | Purpose |
|---|---|---|---|
| `proxmox_vm_enroll_target_host` | str | `null` | VM inventory alias |
| `proxmox_vm_enroll_controller_host` | str | `null` | Ansible LXC alias |
| `proxmox_vm_enroll_admin_host` | str | `null` | Admin workstation alias |
| `proxmox_vm_enroll_recovery_address` | str or null | `null` | Additional IPv4 for the same HTTPS port. Null omits the rule. For a running VM, provision the rule before enrollment validation |
| `proxmox_vm_enroll_ui_port` | int | `null` | Admin HTTPS port |
| `proxmox_vm_enroll_login` | str | `"debian"` | Cloud image SSH user |
| `proxmox_vm_enroll_debug_mode` | bool | `false` | Report changes |
| `proxmox_vm_enroll_peers` | dict | `{}` | sources list of IPv4 addresses and services mapping tcp and/or udp to ports |
| `proxmox_vm_enroll_peers_only` | bool | false | Add only the complete peer permits to an enrolled running VM |

Normal enrollment accepts an installed complete permit set but does not publish it on first boot. Peer-only mode requires an existing pinned running guest, exact baseline or final policy, iptables-save and free source addresses via arping before adding rules. Only <VMID>.fw changes. Inserts one /32 per source and service before IN DROP, checks compilation and the tap chain and attempts rollback on failure. No VM startup or SSH changes. Check cannot test live enforcement of new rules.

## Usage

```yaml
- hosts: hypervisor
  become: true
  vars_files: [../VARS/secrets.yml]
  roles:
    - role: proxmox_vm_enroll
      vars:
        proxmox_vm_enroll_target_host: application
        proxmox_vm_enroll_controller_host: automation
        proxmox_vm_enroll_admin_host: workstation
        proxmox_vm_enroll_ui_port: 443
```
