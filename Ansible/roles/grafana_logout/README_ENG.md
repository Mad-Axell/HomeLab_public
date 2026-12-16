# Grafana back-channel logout

Runs an internal HTTPS listener for a single Keycloak OIDC client. It validates RS256 logout events and bounds the lifetime and replay of each event. It maps the verified subject to the exact Grafana login and uses the native loopback Admin API to revoke that user's sessions. One event revokes all Grafana sessions for the mapped user. An event for a user absent from Grafana succeeds without changes.

The `grafana_tls` tag updates TLS files on the installed listener and
notifies the restart handler.

## Inputs

| Variable | Type | Default | Purpose |
| --- | --- | --- | --- |
| `grafana_logout_packages` | list | `python3-jwt`, `python3-cryptography` | Debian runtime packages |
| `grafana_logout_issuer` | string | `null` | Required realm HTTPS issuer |
| `grafana_logout_audience` | string | `null` | Required Grafana OIDC client ID |
| `grafana_logout_listen_address` | string | `null` | Required internal bind address |
| `grafana_logout_listen_port` | integer | `3001` | Internal HTTPS port |
| `grafana_logout_grafana_hostname` | string | `null` | Required DNS name in the Grafana TLS certificate |
| `grafana_logout_grafana_port` | integer | `3000` | Grafana API port on loopback |
| `grafana_logout_login_prefix` | string | `"keycloak-"` | Namespace Grafana uses when deriving login from subject |
| `grafana_logout_admin_user` | string | `null` | Required local Grafana server admin login |
| `grafana_logout_tls_certificate` | string | `null` | Required TLS certificate chain for the listener |
| `grafana_logout_ca_file` | string | `"/usr/local/share/ca-certificates/internal-ca.crt"` | CA for verifying the Grafana and Keycloak HTTPS endpoints |
| `grafana_logout_debug_mode` | boolean | `false` | Change summary under tag `debug` |

Provide `vault_grafana_logout_tls_key` and `vault_grafana_logout_admin_password` from the private inventory. The listener and Grafana must share the same subject-to-login mapping. Restrict its listener to the identity provider using the host firewall.

The role installs `/usr/local/lib/grafana-logout`, `/etc/grafana-logout` and the `grafana-logout` unit. systemd supplies the TLS key and API password as root-owned credentials. The process records accepted event IDs in its state directory. Unit, code and configuration changes notify the restart handler. Check mode previews packages, unit and directories and skips new credential artifacts if their directories do not yet exist.

```yaml
- role: grafana_logout
  vars:
    grafana_logout_issuer: "https://id.example.test/realms/admin"
    grafana_logout_audience: "grafana"
    grafana_logout_listen_address: "192.0.2.42"
    grafana_logout_grafana_hostname: "grafana.example.test"
    grafana_logout_admin_user: "admin"
    grafana_logout_tls_certificate: "{{ issued_certificate }}"
```
