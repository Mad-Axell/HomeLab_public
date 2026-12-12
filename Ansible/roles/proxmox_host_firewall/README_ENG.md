# proxmox_host_firewall

This role builds datacenter and host rules for a standalone Proxmox VE 9 node.
It supports the classic `pve-firewall` backend.

## Policy

- Limits `local_network` to the host IPv4 /32. The `management` IP set contains only supplied administrator addresses.
- Gives administrators TCP 22 and 8006 and diagnostic ICMP echo. The controller gets a separate TCP 22 and 8006 rule.
- Uses exact TCP/UDP rules and a final deny in both directions. The explicit deny precedes built-in Proxmox console, SPICE and migration allowances.
- Compiles both files in a temporary directory with the native PVE Perl compiler before publication. Temporary files are cleaned up.

## Requirements

Standalone Proxmox VE 9 with the classic firewall, native Perl modules and administrative access. Publication requires a confirmed administrator source and an independent recovery route. DNS, NTP, storage, monitoring and any other required egress belong in the approved profile.

The role manages `/etc/pve/firewall/cluster.fw` and `/etc/pve/nodes/<node>/host.fw`. Files without its marker are preserved. Initial datacenter activation requires separate review if guest firewall files already exist. The role leaves vNICs, network settings and application rules outside its scope.

## Variables

| Variable | Type | Default | Purpose |
|---|---|---|---|
| `proxmox_host_firewall_address` | string or null | `null` | Required host IPv4 |
| `proxmox_host_firewall_controller_address` | string or null | `null` | Required controller IPv4 |
| `proxmox_host_firewall_admin_sources` | list[string] | `[]` | Verified IPv4 sources required for publication |
| `proxmox_host_firewall_rules` | list[dict] | `[]` | `direction` IN/OUT, IPv4 `address`, `protocol` tcp/udp, integer `port`. Additional inbound rules cannot grant reserved management ports |
| `proxmox_host_firewall_apply` | bool | `false` | Write and activate in an approved change window |
| `proxmox_host_firewall_debug_mode` | bool | `false` | Validation and publication messages under the `debug` tag |
| `proxmox_host_firewall_ipv4_pattern`, `proxmox_host_firewall_marker` | string | See defaults | Internal address check and ownership marker |

## Example

```yaml
- hosts: hypervisors
  serial: 1
  gather_facts: true
  become: true
  roles:
    - role: proxmox_host_firewall
      vars:
        proxmox_host_firewall_address: "192.0.2.10"
        proxmox_host_firewall_controller_address: "192.0.2.13"
        proxmox_host_firewall_admin_sources: ["192.0.2.12"]
        proxmox_host_firewall_rules:
          - {direction: "OUT", address: "192.0.2.53", protocol: "udp", port: 53}
```

By default the role validates without publication, including under `--check`. To preview the native file diff in check mode, supply the whole policy and set `proxmox_host_firewall_apply: true`. A real run requires an approved window with verified recovery. The role backs up existing owned files before changes. The native PVE service consumes the written configuration. The role keeps its service state unchanged.

Compilation checks syntax and deny placement. Allowed and denied source connectivity, service health and vNIC policy have separate acceptance checks.
