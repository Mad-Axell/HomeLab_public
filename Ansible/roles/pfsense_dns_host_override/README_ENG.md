# pfsense_dns_host_override

Adds a single IPv4 host override to the native pfSense DNS Resolver and reloads
Unbound. The apply operation writes a native pfSense configuration revision.
If the reload fails, the role removes the new entry and reloads the resolver
again. An existing name at a different address, a duplicate, or an alias of
the same name must be resolved separately.

## Requirements

pfSense with Unbound enabled, root access over verified SSH, and its native
PHP interpreter. The role uses the native resolver configuration functions.

| Variable | Type | Default / purpose |
| --- | --- | --- |
| `pfsense_dns_host_override_record` | map | Required fields `host`, `domain`, `ip`; optional `descr`. |
| `pfsense_dns_host_override_php` | string | `/usr/local/bin/php`. |
| `pfsense_dns_host_override_apply` | boolean | `false`; permits the single-record change on a real run. |
| `pfsense_dns_host_override_debug_mode` | boolean | `false`; show the exact safe change, tag `debug`. |

A normal run without the apply flag and every `--check` run show the proposed
record without changing the persistent configuration. `--diff` never prints
the firewall XML. Reapplying an existing record with the requested IP
completes without a write or reload.

```yaml
roles:
  - role: pfsense_dns_host_override
    vars:
      pfsense_dns_host_override_record:
        host: "app"
        domain: "example.home.arpa"
        ip: "192.0.2.10"
        descr: "Application frontend"
```

An optional record field `state: absent` retires only an exact FQDN and expected IPv4 address. A record with attached aliases requires an explicit migration.

An optional `replace_from` requires the existing FQDN to point to that IPv4 address before replacing it.
