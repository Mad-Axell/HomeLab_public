# zabbix_api

Adds an HTTPS site to an existing Zabbix nginx on Debian. Only the listed
IPv4 sources can POST to `/api_jsonrpc.php`. Requests are passed to the
existing loopback Zabbix for native authentication. Other exposed paths
return HTTP 404. When the site or TLS files change, a handler checks
the nginx configuration and reloads the service.

| Variable | Default | Purpose |
|---|---|---|
| `zabbix_api_address` | `null` | Required IPv4 listener address |
| `zabbix_api_port` | `80` | Port shared by network HTTPS and loopback HTTP |
| `zabbix_api_clients` | `[]` | Required list of IPv4 source addresses |
| `zabbix_api_certificate` | `null` | Required PEM certificate chain |
| `vault_zabbix_api_tls_key` | external secret | Certificate private key |
| `zabbix_api_debug_mode` | `false` | Change summary under the `debug` tag |

```yaml
roles:
  - role: zabbix_api
    vars:
      zabbix_api_address: "192.0.2.10"
      zabbix_api_clients: ["192.0.2.20"]
      zabbix_api_certificate: "{{ issued_certificate }}"
```

TLS files are `/etc/nginx/zabbix-api.crt` and `/etc/nginx/zabbix-api.key`.
The site is `/etc/nginx/conf.d/zabbix-api.conf`. Check mode forecasts file
installation. TLS file diffs are suppressed.
