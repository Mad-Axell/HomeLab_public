# zabbix_reader

Creates a User-type Zabbix role with an explicit API method allowlist, a
user group with read-only rights on selected host groups, and a dedicated
user. Requires Zabbix 7 with the `community.zabbix` collection and a
TLS administrative credentials. The role connects through `httpapi` on the controller. The declared host groups
must already exist. Existing user passwords are preserved on repeat runs.

| Variable | Default | Purpose |
|---|---|---|
| `zabbix_reader_api_url` | `null` | Base HTTPS API URL |
| `zabbix_reader_api_ca_path` | `null` | Optional CA bundle on the controller |
| `zabbix_reader_api_user` | `null` | Administrative API user |
| `vault_zabbix_reader_api_password` | External secret | Administrative API password |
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
      zabbix_reader_api_url: "https://zabbix.example"
      zabbix_reader_api_user: "Admin"
      zabbix_reader_username: "monitoring-reader"
      zabbix_reader_hostgroup_rights:
        - {host_group: "Linux servers", permission: "read-only"}
```

Check mode validates role inputs. The collection does not support check mode
for creating a role, so API objects are handled on apply. No application
services are restarted.
