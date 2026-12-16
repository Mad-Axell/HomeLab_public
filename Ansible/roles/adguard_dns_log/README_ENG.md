# adguard_dns_log

Reads new entries from the native AdGuard JSON log. It writes only the source
client, domain, query type, result and query time into a group-readable
restricted spool. The group has no access to the original log. The timer runs
every ten seconds and persists an inode and offset. A fresh deployment starts
with at most the last 128 KiB of the native log. The spool is rotated at 8 MiB with one preceding file.

Requires systemd, Python 3, a root-owned AdGuard query log and the reader
group. Sending and access control are configured by the log collector and
its gateway.

| Input | Default | Purpose |
|---|---|---|
| `adguard_dns_log_source` | `null` | Required native query log path |
| `adguard_dns_log_reader_group` | `alloy` | Group allowed to read the restricted spool |
| `adguard_dns_log_units` | Service and timer | Internal list of unit files |
| `adguard_dns_log_debug_mode` | `false` | Safe change summary with tag `debug` |

```yaml
- role: adguard_dns_log
  adguard_dns_log_source: "/var/lib/adguard/querylog.json"
```

Manages the reader, source configuration, timer, spool and cursor. The
handler reloads systemd. Check mode previews managed files without reading the
query log.
