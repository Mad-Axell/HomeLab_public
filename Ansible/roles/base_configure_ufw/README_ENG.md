# configure_ufw

This role installs, configures, and enables UFW on Debian/Ubuntu. It applies the selected default policies and explicitly supplied rules before enabling the firewall.

## What it does

- Installs the `ufw` package.
- Sets default policies and the logging level.
- Applies rules and enables UFW.

## Requirements

- Debian or Ubuntu.
- `become: true`.
- The `community.general` collection pinned in the project-level `requirements.yml`.

## Managed resources

- Packages: `ufw`.
- Files: UFW configuration files managed by the UFW module.
- Services: UFW.
- Users/groups: none.
- Firewall/API objects: UFW policies and rules.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `configure_ufw_debug_mode` | boolean | no | `false` | Reports whether configuration changed. |
| `configure_ufw_default_incoming_policy` | string | no | `"deny"` | Default incoming policy. |
| `configure_ufw_default_outgoing_policy` | string | no | `"allow"` | Default outgoing policy. |
| `configure_ufw_default_routed_policy` | string | no | `"deny"` | Default routed (forwarded) policy; gateways need `configure_ufw_route_rules` to keep transit working. |
| `configure_ufw_route_rules` | list | no | `[]` | Routed (transit) rules with `rule` and optional `interface_in`, `interface_out`, `from_ip`, `to_ip`, `port`, `proto`, `comment`, `delete`. Return traffic is already accepted by conntrack in `ufw-before-forward`. |
| `configure_ufw_logging` | string | no | `"low"` | UFW logging level. |
| `configure_ufw_rules` | list | yes | `null` | Rules with `rule`, `port`, `proto`, and optional `direction` (in/out), `interface`, `from_ip`, `to_ip`, `comment`, `delete` (defaults to `false`). |

## Usage

```yaml
---
- name: Configure UFW
  hosts: debian
  become: true
  roles:
    - role: base_configure_ufw
      vars:
        configure_ufw_rules:
          - rule: "allow"
            port: "22"
            proto: "tcp"
            from_ip: "192.168.1.0/24"
            comment: "SSH from LAN"
```

Use `ansible.builtin.import_role` with `name: base_configure_ufw` and
`tasks_from: rules` to apply the ordered list to an existing UFW
installation. Use `delete: true` to remove one matching rule. List its
replacements first to keep the allowed traffic covered.

## Check mode and diff mode

Package and rule tasks support `--check --diff` within the limits of `community.general.ufw`. Enabling a firewall changes host state and must be run with rules that preserve administrative access.
When the executable is absent, check mode previews the package installation and defers the policy, rules and enablement to the real run.

## Dependencies

- `community.general`

## Notes

- `configure_ufw_rules` deliberately has no working default: the role stops before changes if rules are not declared.

Service rules default to `in`. Destination and interface are optional. Routed rules accept `delete: true` for explicit removal. Do not pass empty addresses. Omitting a rule does not remove it. The UFW module does not provide a full diff. Serialize writes.
