# zabbix_reader

Creates a User-type Zabbix role with an explicit API method allowlist, a
user group with read-only rights on selected host groups, and a dedicated
user. Requires Zabbix 7 with the `community.zabbix` collection and a
configured TLS `httpapi` administrative connection. The declared host groups
must already exist. Existing user passwords are preserved on repeat runs.

| Variable | Default | Purpose |
|---|---|---|
| `zabbix_reader_username` | `null` | Required managed account |
| `zabbix_reader_role_name` | `Monitoring API readers` | Dedicated role and user group |
| `zabbix_reader_hostgroup_rights` | `[]` | Entries with `host_group` and `permission: read-only` |
| `zabbix_reader_methods` | See defaults | Exact permitted methods |
| `vault_zabbix_reader_password` | External secret | Reader account password |
| `zabbix_reader_debug_mode` | `false` | Change summary under the `debug` tag |

```yaml
roles:
  - role: zabbix_reader
    vars:
      zabbix_reader_username: "monitoring-reader"
      zabbix_reader_hostgroup_rights:
        - {host_group: "Linux servers", permission: "read-only"}
```

Check mode uses the collection's API checks. No application services are
restarted. A newly planned role or group does not yet exist during check
mode, so dependent objects are handled on apply.
