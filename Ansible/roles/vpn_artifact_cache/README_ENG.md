# vpn_artifact_cache

Download a verified HTTPS artifact on Proxmox through a temporary pfSense VPN route.

## Requirements and changes

Run on pfSense as UID 0 using native PHP and root SSH access to PVE. The node requires ansible_host, ansible_user, ansible_password, ansible_python_interpreter, proxmox.type=host, classic pve-firewall managed by proxmox_host_firewall, Python 3.11+, systemd, curl and PVE Perl modules. Supply a verified CDN IP, named gateway and existing WAN rule. No role secrets. Installs /var/run/ansible-artifact-lease.php on pfSense and adds a temporary route-to/block pair to config.xml for the precise IPv4 pair and TCP443. Releases in always and independently after 840 seconds. Removes and verifies the PVE exception in finally. Host crashes require checking host rules manually. Pins only the curl request, validating TLS and SHA256. Cache /var/cache/ansible-artifacts keyed by SHA256, partial .part files can remain for resumption.

## Check mode

Validates inputs and cache, predicts helper installation. Live firewall checks, transfer and rollback require apply. Diff does not show runtime rules. Tag debug reports outcome only. No handlers.

## Variables

| Input | Type | Default | Purpose |
|---|---|---|---|
| `vpn_artifact_cache_node` | str | `null` | PVE inventory alias |
| `vpn_artifact_cache_url` | str | `null` | HTTPS installer URL |
| `vpn_artifact_cache_checksum` | str | `null` | Expected SHA256 hex digest |
| `vpn_artifact_cache_address` | str | `null` | Verified CDN IPv4 for this run |
| `vpn_artifact_cache_interface` | str | `null` | pfSense source network interface ID |
| `vpn_artifact_cache_gateway` | str | `null` | pfSense VPN gateway name |
| `vpn_artifact_cache_anchor` | str | `null` | Existing WAN rule description |
| `vpn_artifact_cache_debug_mode` | bool | `false` | Report changes |

## Usage

```yaml
- hosts: firewall
  gather_facts: false
  roles:
    - role: vpn_artifact_cache
      vars:
        vpn_artifact_cache_node: hypervisor
        vpn_artifact_cache_url: "{{ approved_url }}"
        vpn_artifact_cache_checksum: "{{ release_sha256 }}"
        vpn_artifact_cache_address: "{{ verified_ipv4 }}"
        vpn_artifact_cache_interface: lan
        vpn_artifact_cache_gateway: VPN_GW
        vpn_artifact_cache_anchor: Web updates
```
