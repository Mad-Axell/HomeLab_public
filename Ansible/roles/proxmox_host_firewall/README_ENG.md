# proxmox_host_firewall

This role builds datacenter and host rules for a standalone Proxmox VE 9 node.
It supports the classic `pve-firewall` backend.

## Policy

- Limits `local_network` to the host IPv4 /32. The `management` IP set contains only supplied administrator addresses.
- Gives administrators TCP 22 and 8006 and diagnostic ICMP echo. The controller gets a separate TCP 22 and 8006 rule.
- Uses exact TCP/UDP rules and a final deny in both directions. The explicit deny precedes built-in Proxmox console, SPICE and migration allowances.
- Compiles both files in a temporary directory with the native PVE Perl compiler before publication. Temporary files are cleaned up.
- With a repository list, queries A records through the supplied IPv4 DNS resolver, follows the answer's CNAME chain, and admits only public IPv4 addresses on the configured port. A service periodically refreshes these sets under the publication lock. On DNS failure it preserves the live sets and reports the error in the journal.

## Requirements

Standalone Proxmox VE 9 with the classic firewall, native Perl modules and administrative access. Publication requires a confirmed administrator source and an independent recovery route. DNS, NTP, storage, monitoring and any other required egress belong in the approved profile.

The repository profile requires `/usr/bin/dig` from `bind9-dnsutils`, Python 3, and connectivity to the configured resolver. Lookups run on the node, including in check mode. The `proxmox-firewall-repositories.timer` invokes the service every 25 seconds. Publication installs the unit files and updater. A handler reloads systemd's unit definitions after unit file changes.

The role manages `/etc/pve/firewall/cluster.fw` and `/etc/pve/nodes/<node>/host.fw`. Files without its marker are preserved. Initial datacenter activation requires separate review if guest firewall files already exist. The role leaves vNICs, network settings and application rules outside its scope.

## Variables

| Variable | Type | Default | Purpose |
|---|---|---|---|
| `proxmox_host_firewall_address` | string or null | `null` | Required host IPv4 |
| `proxmox_host_firewall_controller_address` | string or null | `null` | Required controller IPv4 |
| `proxmox_host_firewall_https_proxy_address` | string or null | `null` | Exact proxy IPv4 for incoming TCP 8006 to the node's management address |
| `proxmox_host_firewall_recovery_address` | string or null | `null` | Single extra IPv4 for TCP 8006 to the node in the full profile. Does not join management. Null omits the rule |
| `proxmox_host_firewall_admin_sources` | list[string] | `[]` | Verified IPv4 sources required for publication |
| `proxmox_host_firewall_rules` | list[dict] | `[]` | `direction` IN/OUT, IPv4 `address`, `protocol` tcp/udp, integer `port`. Additional inbound rules cannot grant reserved management ports |
| `proxmox_host_firewall_repositories` | list[dict] | `[]` | Approved `fqdn` and `port` (80 or 443) pairs |
| `proxmox_host_firewall_repository_resolver` | string or null | `null` | DNS IPv4 for the repository profile |
| `proxmox_host_firewall_repository_refresh_path` | string | See defaults | Repository set updater path |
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
        proxmox_host_firewall_repository_resolver: "192.0.2.53"
        proxmox_host_firewall_repositories:
          - {fqdn: "deb.debian.org", port: 80}
```

By default the role validates without publication, including under `--check`. To preview the native file diff in check mode, supply the whole policy and set `proxmox_host_firewall_apply: true`. A real run requires an approved window with verified recovery. The role backs up existing owned files before changes. The native PVE service consumes the written configuration. The role keeps its service state unchanged.

Compilation checks syntax, deny placement, and repository set bindings to the exact ports. Compilation and diff previews in check mode do not start the timer. Publication uses the native PVE file writer for both files in pmxcfs and keeps prior versions under `/var/backups/proxmox-host-firewall`. Allowed and denied source connectivity, service health and vNIC policy have separate acceptance checks.

The `https_proxy` task file compiles the live policy with only that incoming rule added.
It publishes the host file using the same backup and lock, and checks for a concurrent
change to the original host file before writing. The full policy includes the same rule
when the proxy address is set.
