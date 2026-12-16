# base_trust_ca role

Installs a PEM internal CA certificate into
`/usr/local/share/ca-certificates/<base_trust_ca_name>.crt` and refreshes the
system trust store via `update-ca-certificates` (the handler fires only on a
file change or a missing trust-store link).

## What it does

- Validates input: Debian family, non-empty PEM with `BEGIN CERTIFICATE`.
- Writes the trust anchor under `/usr/local/share/ca-certificates/`.
- Runs `update-ca-certificates` through a handler when the file changes or the trust-store link is missing.

## Requirements

- Debian-like target.
- `base_trust_ca_cert` — PEM content of the CA root certificate (a public
  certificate, not a secret; the playbook fetches it from the CA host).

## Managed resources

- `/usr/local/share/ca-certificates/<base_trust_ca_name>.crt`
- The aggregated `/etc/ssl/certs/` store (via `update-ca-certificates`).

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `base_trust_ca_cert` | string | yes | `null` | PEM of the CA root certificate. |
| `base_trust_ca_name` | string | no | `"internal-ca"` | Anchor file name without extension. |
| `base_trust_ca_debug_mode` | boolean | no | `false` | Debug change messages. |

## Example

```yaml
- hosts: fleet
  pre_tasks:
    - name: Fetch the internal CA root
      ansible.builtin.slurp:
        path: "/etc/step-ca/certs/root_ca.crt"
      delegate_to: ca
      register: root_result
    - name: Expose the root to the role
      ansible.builtin.set_fact:
        base_trust_ca_cert: "{{ root_result.content | b64decode }}"
  roles:
    - role: base_trust_ca
      vars:
        base_trust_ca_name: "dragons-nest-internal-ca"
```

## Handlers

- `Update ca certificates` — `/usr/sbin/update-ca-certificates`.

## Limitations

- Debian-like targets only (`update-ca-certificates` store).
- One certificate per run; anchor removal is not implemented.
- Check mode is supported; the handler does not run in check.
