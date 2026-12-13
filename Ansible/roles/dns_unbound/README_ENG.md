# dns_unbound

This role installs Unbound, creates a DNSSEC trust anchor, downloads root hints, and manages the local systemd service.

## What it does

- Installs `unbound` and `unbound-anchor`.
- Reuses the package-owned trust-anchor directive when it exists and verifies that it points to the requested root key. Adds the directive to the managed file when the package configuration is absent.
- Creates the root key when absent. Downloads root hints when refresh is enabled. Otherwise it uses a nonempty local file or Unbound's built-in hints.
- Checks the managed fragment and the full Unbound configuration. On a full-check failure it restores the prior fragment or removes a newly created one. Validated changes notify the handler for a running service.
- Migrates a Debian service that explicitly starts with the managed fragment to the complete validated configuration. An unfamiliar path requires a separate decision.

## Requirements

- Debian or Ubuntu.
- `become: true`. Access to the root-hints URL is required when refresh is enabled.

## Managed resources

- Packages: `unbound`, `unbound-anchor`.
- Files: root key, root hints, `/etc/unbound/unbound.conf.d/10-server.conf`, and its backup on change.
- Files: `/etc/default/unbound` and its backup when migrating the service configuration path.
- Services: `unbound`.
- Users/groups: none.
- Firewall/API objects: none.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `dns_unbound_debug_mode` | boolean | no | `false` | Reports whether the role changed anything. |
| `dns_unbound_service_name` | string | no | `"unbound"` | Service name. |
| `dns_unbound_service_state` | string | no | `"started"` | Stable service state. |
| `dns_unbound_service_enabled` | boolean | no | `true` | Enables service at boot. |
| `dns_unbound_listen_address` | string | no | `"127.0.0.1"` | Listener address. |
| `dns_unbound_listen_port` | integer | no | `5335` | Listener port. |
| `dns_unbound_num_threads` | integer | no | `2` | Worker thread count. |
| `dns_unbound_root_hints_url` | string | no | Internic URL | Root-hints URL. |
| `dns_unbound_refresh_root_hints` | boolean | no | `true` | Refresh root hints over HTTPS during this run. |
| `dns_unbound_config_path` | string | no | Debian path | Configuration path. |
| `dns_unbound_main_config_path` | string | internal | `"/etc/unbound/unbound.conf"` | Complete configuration checked and used by the service. |
| `dns_unbound_debian_defaults_path` | string | internal | `"/etc/default/unbound"` | Debian service environment file. |
| `dns_unbound_package_anchor_config_path` | string | internal | `"/etc/unbound/unbound.conf.d/root-auto-trust-anchor-file.conf"` | Package-owned trust-anchor configuration file. |
| `dns_unbound_root_key_path` | string | no | `"/var/lib/unbound/root.key"` | Trust-anchor path. It must agree with the package directive when that directive exists. |
| `dns_unbound_root_hints_path` | string | no | Debian path | Root-hints path. |
| `dns_unbound_resolver_policy` | mapping | no | `{}` | Local zones, DNS rebind protection ranges, and cache settings. |

`dns_unbound_resolver_policy` accepts `stub_zones` and `refused_zones` as lists of absolute zone names with trailing dots. A nonempty `stub_zones` requires `stub_address` with the authoritative resolver address. Stub zones bypass the cache and have no public recursion fallback. `private_addresses` lists CIDRs for DNS rebind protection. `ipv6` controls Unbound's IPv6 transport. `cache_min_ttl`, `cache_max_ttl`, and `serve_expired_ttl` accept integer seconds. Setting `serve_expired_ttl` enables stale public answers without resetting their expiration.

## Usage

```yaml
---
- name: Configure local recursive DNS
  hosts: dns
  become: true
  roles:
    - role: dns_unbound
      vars:
        dns_unbound_listen_port: 5335
```

## Check mode and diff mode

Trust-anchor creation and root-hints download have check-mode limitations.
A real run executes the full `unbound-checkconf` after rendering.
On a host without the package, check mode shows the fragment before the package directive is installed.
The service environment diff is disabled because adjacent settings may be sensitive.

## Dependencies

- None
