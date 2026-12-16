# keycloak_provision role

Reconciles one Keycloak realm and the objects inside it through the Admin
REST API (the `community.general.keycloak_*` modules). The role is
controller-side work: it targets whatever host runs the play, usually
`localhost`.

## What it does

- Validates input: non-empty API URL, auth user, secret variable names and a
  target realm other than `master`.
- Keeps the realm present and enabled.
- Keeps the declared top-level groups present (never removes groups).
- Reconciles users: existence, `enabled`, group membership,
  `required_actions` and, when `password_var` is set, the password
  credential.

  `CONFIGURE_TOTP` in `required_actions` is automatically dropped once the
  user owns an OTP credential, so repeat runs never force a re-enrollment.
- Reconciles confidential OIDC clients: redirect URIs, web origins,
  post-logout redirect URIs, the client secret and protocol mappers. Clients
  are created with `standard_flow_enabled`, no implicit/direct grants and
  `full_scope_allowed: false` unless overridden per item.

## Requirements

- `community.general` collection (the `keycloak_realm`, `keycloak_group`,
  `keycloak_user` and `keycloak_client` modules; they use the Ansible URL
  module internally, no extra Python dependencies).
- A reachable Keycloak Admin API (`keycloak_provision_url`) — point it at
  the backend listener so provisioning does not depend on the proxy route.
- A provisioning identity allowed to manage the target realm: the bootstrap
  administrator of the `keycloak` role works through `admin-cli`.

## Managed resources

- The realm `keycloak_provision_realm` (created when absent, kept enabled).
- Top-level groups, realm users and OIDC clients listed in the
  corresponding variables. Objects absent from the lists are left alone.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `keycloak_provision_url` | string | yes | `null` | Base URL of the Keycloak server. |
| `keycloak_provision_auth_realm` | string | no | `"master"` | Realm used for the admin login. |
| `keycloak_provision_auth_client_id` | string | no | `"admin-cli"` | Client for the direct-grant login. |
| `keycloak_provision_auth_user` | string | yes | `null` | Provisioning username. |
| `keycloak_provision_auth_password_var` | string | yes | `null` | Name of the secrets variable with the admin password. |
| `keycloak_provision_validate_certs` | boolean | no | `true` | Verify the API TLS certificate. |
| `keycloak_provision_realm` | string | yes | `null` | Managed realm name (not `master`). |
| `keycloak_provision_realm_display_name` | string | no | realm name | Realm display name. |
| `keycloak_provision_realm_options` | dict | no | `{}` | Extra `keycloak_realm` options. |
| `keycloak_provision_groups` | list | no | `[]` | Items with `name`. |
| `keycloak_provision_users` | list | no | `[]` | Items with `username`, optional `email`, `first_name`, `last_name`, `enabled`, `groups` (dicts with `name`), `required_actions`, `password_var`. |
| `keycloak_provision_clients` | list | no | `[]` | Items with `client_id`, optional `name`, `secret_var`, `redirect_uris`, `web_origins`, `post_logout_redirect_uris`, `protocol_mappers`, `direct_access_grants_enabled`, `service_accounts_enabled`, `frontchannel_logout`, `attributes`. |
| `keycloak_provision_debug_mode` | boolean | no | `false` | Debug change messages. |
| `keycloak_provision_recovery_codes_enabled` | boolean | no | `false` | Enables recovery enrollment for new users and adds the recovery authenticator as an alternative second factor in the realm's built-in browser flow. |

## Secret external inputs

Referenced by name only; the playbook loads `VARS/secrets.yml`:

- the variable named by `keycloak_provision_auth_password_var`;
- every `password_var` in `keycloak_provision_users`;
- every `secret_var` in `keycloak_provision_clients`.

All API calls run under `no_log`.

## Example

```yaml
- hosts: localhost
  gather_facts: false
  vars_files:
    - ../VARS/secrets.yml
  vars:
    keycloak_provision_url: "http://keycloak.svc.example:8080"
    keycloak_provision_auth_user: admin
    keycloak_provision_auth_password_var: keycloak_admin_password
    keycloak_provision_realm: dragons-nest
    keycloak_provision_groups:
      - name: admins
      - name: users
    keycloak_provision_users:
      - username: mad
        password_var: keycloak_user_mad_password
        groups:
          - name: admins
        required_actions: [CONFIGURE_TOTP]
    keycloak_provision_clients:
      - client_id: oauth2-proxy
        secret_var: vault_keycloak_oauth2_proxy_secret
        redirect_uris:
          - "https://auth.example/oauth2/callback"
        web_origins:
          - "https://auth.example"
        protocol_mappers:
          - name: groups
            protocol: openid-connect
            protocolMapper: oidc-group-membership-mapper
            config:
              full.path: "false"
              id.token.claim: "true"
              access.token.claim: "true"
              userinfo.token.claim: "true"
              claim.name: groups
  roles:
    - role: keycloak_provision
```

## Limitations

- Realm management is limited to presence, display name and the enabled
  flag plus `keycloak_provision_realm_options`; apart from recovery codes the role does not model
  flows, themes or SMTP.
- Check mode reports changes the modules can predict; client secret
  reconciliation is reported by the API, not by value comparison.
- The role never removes objects; removal is out of scope.

Set `keycloak_provision_manage_realm: false` to require an existing enabled realm and apply only the resources selected by the playbook. The default `true` manages the realm itself.
