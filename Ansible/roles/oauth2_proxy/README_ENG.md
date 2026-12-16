# oauth2_proxy role

Installs a pinned oauth2-proxy release from GitHub and runs it under a
dedicated system account as an OIDC gate for Traefik forwardAuth. Secrets
(client secret, cookie secret) are written to a 0600 environment file and
referenced by variable name only.

## What it does

- Validates input: Debian family, issuer URL, redirect URL, cookie domain
  and the two secret variable names.
- Creates `oauth2-proxy` system user/group and `/etc/oauth2-proxy`.
- Downloads `oauth2-proxy-v<version>.linux-<arch>.tar.gz`, unpacks the
  binary into `/opt/oauth2-proxy-v<version>/` and links it to
  `/usr/local/bin/oauth2-proxy`; a version marker under
  `/etc/oauth2-proxy/` makes upgrades idempotent.
- Renders `oauth2-proxy.cfg` (keycloak-oidc provider, `static://202`
  upstream, `set_xauthrequest`, PKCE S256, secure cookies scoped to the
  cookie domain, groups claim, optional `allowed_groups`).
- Renders `oauth2-proxy.env` (0600) with `OAUTH2_PROXY_CLIENT_SECRET` and
  `OAUTH2_PROXY_COOKIE_SECRET`.
- Installs a hardened systemd unit and verifies `GET /ping` on the
  listener.

## Requirements

- Debian-like target.
- Outbound HTTPS to github.com (direct or via the egress path the host
  already has).
- The OIDC issuer must be reachable and TLS-trusted — on this fleet the
  `base_trust_ca` role has already placed the internal CA root.

## Managed resources

- `/opt/oauth2-proxy-v<version>/oauth2-proxy` and
  `/usr/local/bin/oauth2-proxy`.
- `/etc/oauth2-proxy/{oauth2-proxy.cfg,oauth2-proxy.env,.installed-version}`.
- `oauth2-proxy.service` systemd unit; `oauth2-proxy` system account.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `oauth2_proxy_version` | string | no | `"7.15.6"` | Pinned release. |
| `oauth2_proxy_arch` | string | no | `"amd64"` | Asset architecture. |
| `oauth2_proxy_download_url` | string | no | derived | Tarball URL. |
| `oauth2_proxy_download_checksum` | string\|null | no | `null` | get_url checksum. |
| `oauth2_proxy_trusted_proxy_ips` | list of strings | no | `[]` | Proxies allowed to set forwarded headers. When empty the upstream defaults apply. |
| `oauth2_proxy_http_address` | string | no | `"0.0.0.0:4180"` | Listener. |
| `oauth2_proxy_oidc_issuer_url` | string | yes | `null` | OIDC issuer URL. |
| `oauth2_proxy_client_id` | string | no | `"oauth2-proxy"` | OIDC client id. |
| `oauth2_proxy_client_secret_var` | string | yes | `null` | Name of the client-secret variable. |
| `oauth2_proxy_cookie_secret_var` | string | yes | `null` | Name of the cookie-secret variable (32-byte base64). |
| `oauth2_proxy_redirect_url` | string | yes | `null` | Public `…/oauth2/callback` URL. |
| `oauth2_proxy_cookie_domain` | string | yes | `null` | Cookie scope, e.g. `.example.com`. |
| `oauth2_proxy_whitelist_domain` | string | no | cookie domain | Allowed redirect domains. |
| `oauth2_proxy_email_domains` | list | no | `["*"]` | Accepted email domains. |
| `oauth2_proxy_groups_claim` | string | no | `"groups"` | Group membership claim. |
| `oauth2_proxy_allowed_groups` | list | no | `[]` | Allowed realm groups; empty = any authenticated user. |
| `oauth2_proxy_scope` | string | no | `"openid profile email"` | OIDC scope. |
| `oauth2_proxy_pass_access_token` | boolean | no | `false` | Forward the authenticated access token to the upstream. |
| `oauth2_proxy_set_xauthrequest` | boolean | no | `true` | Return identity headers from the auth endpoint. Disable it for private access-token forwarding. |
| `oauth2_proxy_cookie_refresh` | string | no | `null` | Refresh interval with an explicit duration unit. |
| `oauth2_proxy_cookie_expire` | string | no | `null` | Browser cookie lifetime with an explicit duration unit. |
| `oauth2_proxy_service_name` | string | no | `"oauth2-proxy"` | systemd unit name. |
| `oauth2_proxy_service_state` | string | no | `"started"` | Steady service state. |
| `oauth2_proxy_debug_mode` | boolean | no | `false` | Debug change messages. |

## Secret external inputs

Referenced by name only; the playbook loads `VARS/secrets.yml`:

- the variable named by `oauth2_proxy_client_secret_var`;
- the variable named by `oauth2_proxy_cookie_secret_var`.

## Handlers

- `Restart oauth2-proxy` — fired by config, env file or unit changes.

## Example

```yaml
- hosts: oauth2-proxy
  vars_files:
    - ../VARS/secrets.yml
  roles:
    - role: oauth2_proxy
      vars:
        oauth2_proxy_oidc_issuer_url: "https://keycloak.example/realms/dragons-nest"
        oauth2_proxy_redirect_url: "https://auth.example/oauth2/callback"
        oauth2_proxy_cookie_domain: ".example.com"
        oauth2_proxy_client_secret_var: vault_keycloak_oauth2_proxy_secret
        oauth2_proxy_cookie_secret_var: vault_oauth2_proxy_cookie_secret
        oauth2_proxy_allowed_groups: ["admins"]
```

## Limitations

- Cookie sessions only; a Redis session store is not modelled.
- A single global `allowed_groups` set — per-route group splits require a
  second instance with its own port and config.
- Check mode skips extraction, first-start and restart operations, and any
  files that require a service account missing on a fresh host.

`oauth2_proxy_cookie_name` optionally sets a dedicated cookie name. `oauth2_proxy_binary_path` defaults to `/usr/local/bin/oauth2-proxy`. Set a separate executable path, unit, user, config and release directories, and version marker when running a second instance.
