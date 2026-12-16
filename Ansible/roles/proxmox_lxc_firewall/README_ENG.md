# proxmox_lxc_firewall

The role checks the inventory identity of `net0` and compiles a candidate
with the native classic Proxmox firewall. The policy admits the specified
TCP/UDP flows, filters source MAC and IPv4 and denies other new connections in
both directions. The policy admits no IPv6 flows. A non-empty migration network
list enforces inbound and local outbound rules while preserving existing
WAN egress from the configured IPv4 address.

## Requirements

Proxmox VE 9 with the classic backend, one static IPv4 interface `net0`, and
root privileges on the node. Publication requires an active Datacenter
firewall, `firewall=1` on `net0`, and reviewed rules in both directions.
The role is intended for ordinary LXCs without forwarded traffic.

| Variable | Default | Purpose |
|---|---|---|
| `proxmox_lxc_firewall_vmid` | `null` | Container VMID. |
| `proxmox_lxc_firewall_cidr` | `null` | Exact interface IPv4 and prefix. |
| `proxmox_lxc_firewall_mac` | `null` | Inventory MAC. |
| `proxmox_lxc_firewall_bridge` | `null` | Inventory bridge name. |
| `proxmox_lxc_firewall_rules` | `[]` | List of `direction` (`IN`/`OUT`), `protocol` (`tcp`/`udp`/`icmp`), and `peer` (IPv4 CIDR). TCP/UDP requires an integer `port`. ICMP permits echo requests and omits `port`. |
| `proxmox_lxc_firewall_migration_internal_networks` | `[]` | Local IPv4 CIDRs for staged deployment. After explicit outbound allows, the role drops traffic to these networks and preserves egress from the configured IPv4 to other networks. An empty list enforces full default deny. |
| `proxmox_lxc_firewall_egress_address` | `null` | Exact IPv4 destination for `append_egress`. |
| `proxmox_lxc_firewall_egress_port` | `null` | Exact TCP destination port for `append_egress`. |
| `proxmox_lxc_firewall_apply` | `false` | Permit writing the guest file. |
| `proxmox_lxc_firewall_debug_mode` | `false` | Show a safe summary with the `debug` tag. |
| `proxmox_lxc_firewall_ipv4_pattern` | regexp | Internal IPv4 validation pattern. |
| `proxmox_lxc_firewall_marker` | comment | Internal file ownership marker. |

Use `tasks_from: append_egress` and `defaults_from: main` with the VMID, CIDR and TCP destination to insert an exact OUT rule into an existing managed guest ACL. It requires the managed file header, the source IP filter and an outbound drop. `--check --diff` previews the insertion. Keep the same TCP destination in the explicit rules if you regenerate the entire guest ACL with the main entry point.

Example variables for invoking the role on a Proxmox node:

```yaml
proxmox_lxc_firewall_vmid: 901
proxmox_lxc_firewall_cidr: "192.0.2.16/24"
proxmox_lxc_firewall_mac: "02:00:00:00:00:01"
proxmox_lxc_firewall_bridge: "vmbr0"
proxmox_lxc_firewall_rules:
  - {direction: "IN", protocol: "tcp", peer: "192.0.2.32/32", port: 443}
  - {direction: "OUT", protocol: "udp", peer: "192.0.2.53/32", port: 53}
```

The role requires no secrets, external roles, collections or handlers.
Publication uses the native PVE writer for the owned
`/etc/pve/firewall/<VMID>.fw` file and preserves the previous version under
`/var/backups/proxmox-lxc-firewall`. The interface configuration and UFW remain
outside the role's scope.

With `--check --diff`, compilation uses temporary files and a test
`firewall=1` flag. With `apply: true`, Ansible previews publication when
all prerequisites are met. Verify isolation and connectivity separately
after activation.
