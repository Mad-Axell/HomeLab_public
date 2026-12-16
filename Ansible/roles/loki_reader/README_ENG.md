# loki_reader

Set `loki_reader_dns_writer` to an approved writer alias to enable `/dns/loki/api/v1/push`. Only that certificate and source address can write `dns-<alias>`. Include that tenant in `loki_reader_audit_tenant`. The default `null` disables the route.

On a dedicated Debian Loki host, installs nginx and the PyJWT loopback
verifier. The verifier checks RS256 signature against the issuer's HTTPS
signing keys, audience, OAuth client, time and token type. The audit route
also requires the configured group. The proxy admits a specified Grafana
IPv4 address and assigns each route its own tenant. It forwards queries,
labels, series and version endpoints to loopback Loki.

| Variable | Default | Purpose |
|---|---|---|
| `loki_reader_address` | `null` | Listener IPv4 |
| `loki_reader_port` | `3100` | Network HTTPS and loopback Loki port |
| `loki_reader_auth_port` | `13100` | Local token verifier port |
| `loki_reader_client_address` | `null` | Grafana source IPv4 |
| `loki_reader_issuer` | `null` | Exact HTTPS issuer |
| `loki_reader_audience` | `null` | Token audience |
| `loki_reader_oauth_client` | `null` | Permitted OAuth client |
| `loki_reader_admin_group` | `null` | Required audit group |
| `loki_reader_operations_tenant` | `null` | Tenant for `/operations` |
| `loki_reader_audit_tenant` | `null` | Tenant for `/audit` |
| `loki_reader_writer_bindings` | `{}` | Sender alias to certificate CN and exact source IPv4 |
| `loki_reader_certificate` | `null` | PEM chain |
| `loki_reader_ca_file` | `/usr/local/share/ca-certificates/internal-ca.crt` | CA file for issuer HTTPS |
| `loki_reader_debug_mode` | `false` | Summary under tag `debug` |
| `vault_loki_reader_tls_key` | External secret | TLS private key |

```yaml
roles:
  - role: loki_reader
    vars:
      loki_reader_address: "192.0.2.10"
      loki_reader_client_address: "192.0.2.20"
      loki_reader_issuer: "https://idp.example.net/realms/internal"
      loki_reader_audience: "loki-query"
      loki_reader_oauth_client: "grafana"
      loki_reader_admin_group: "admins"
      loki_reader_operations_tenant: "operations"
      loki_reader_audit_tenant: "audit"
      loki_reader_certificate: "{{ issued_certificate }}"
```

The role writes `/etc/loki-reader` and `/etc/nginx/conf.d/loki-reader.conf`.
Handlers restart the verifier and check and reload nginx. When sender
bindings are declared, push requires mTLS. The writer tenant is mapped from
the certificate, source IP and `ops` or `audit` path. Reader tenants can
be combined using `|`. On a fresh host,
check mode forecasts dependencies and defers files whose directories are
not present. TLS file diffs are suppressed.
