# oidc_session_proxy

Runs a loopback proxy behind an OAuth2 gateway. It sends the access token to
the issuer's introspection endpoint for each request and requires an active
session for the configured client and group. Long-lived requests, including
WebSocket upgrades, are checked every second and closed on revocation or on
an unavailable issuer. An introspection request times out after two seconds.

The proxy verifies the issuer's and upstream's HTTPS certificates against
their independently supplied CA files. It removes the gateway access token,
identity headers and gateway cookies before sending a request upstream.
The gateway must strip incoming access-token headers and provide its own
X-Forwarded-Access-Token header only after successful authentication.

## Requirements

Debian, systemd, access to the Debian Go package, a confidential OIDC client
whose audience and group claims are returned by introspection, and two CA files.
Provide the confidential credential as `vault_oidc_session_proxy_client_secret`.

## Inputs

| Variable | Type | Default / purpose |
| --- | --- | --- |
| `oidc_session_proxy_listen` | string | `127.0.0.1:4181`, loopback only |
| `oidc_session_proxy_issuer` | string | Required HTTPS issuer URL |
| `oidc_session_proxy_issuer_ca` | string | Required issuer CA file |
| `oidc_session_proxy_upstream` | string | Required HTTPS upstream URL |
| `oidc_session_proxy_upstream_ca` | string | Required upstream CA file |
| `oidc_session_proxy_client_id` | string | Required confidential client ID |
| `oidc_session_proxy_group` | string | Required exact group |
| `oidc_session_proxy_cookie_name` | string | `_oauth2_proxy`, removed with its split chunks |
| `oidc_session_proxy_service` | string | `oidc-session-proxy`, unit and service account |
| `oidc_session_proxy_service_state` | string | `started`, stable service and boot state |
| `oidc_session_proxy_config_dir` | string | `/etc/oidc-session-proxy` |
| `oidc_session_proxy_install_dir` | string | `/opt/oidc-session-proxy` |
| `oidc_session_proxy_cache_dir` | string | `/var/cache/oidc-session-proxy` |
| `oidc_session_proxy_source_sha` | string | Internal source fingerprint |
| `oidc_session_proxy_debug_mode` | boolean | `false`, enables the `debug` task |

The role manages the Go toolchain package, a system user and group, the source,
binary, configuration with mode `0640`, build cache and systemd service.
A handler restarts the service after installing a changed binary, configuration
or unit. Check mode previews file changes and skips compilation and service
actions. The configuration containing the client secret produces no diff.

```yaml
roles:
  - role: oidc_session_proxy
    vars:
      oidc_session_proxy_issuer: "https://idp.example.org/realms/admin"
      oidc_session_proxy_issuer_ca: "/usr/local/share/ca-certificates/idp.crt"
      oidc_session_proxy_upstream: "https://service.example.org:8443"
      oidc_session_proxy_upstream_ca: "/usr/local/share/ca-certificates/service.crt"
      oidc_session_proxy_client_id: "admin-gateway"
      oidc_session_proxy_group: "admins"
```

The default upstream is verified HTTPS. Set `oidc_session_proxy_private_http: true` only for an isolated legacy HTTP appliance. Its upstream URL must use a literal RFC1918 IPv4 address, with `oidc_session_proxy_upstream_ca: null`. Issuer HTTPS verification remains mandatory.
