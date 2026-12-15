# step_ca_issue

Issues a server certificate on a smallstep step-ca host (the `step_ca`
role) through the JWK provisioner and drops the result into
`/etc/step-ca/out/<service>/`: `<service>.crt`, `<service>.key` and
`root_ca.crt`. The consuming service playbook fetches the material via
`slurp`.

## Actions

- Asserts the required variables before the first mutating task.
- Checks an existing certificate: if it outlives
  `step_ca_issue_renew_margin_seconds`, issuance is skipped (idempotence).
- Creates the output directory `/etc/step-ca/out/<service>/`.
- Runs `step ca certificate` against the local CA API; `STEPPATH` points
  at the CA state, so `ca-url`, `root` and `fingerprint` come from
  `config/defaults.json`.
- Copies `root_ca.crt` next to the leaf so the output directory is
  self-contained.

## Requirements

- Runs on the CA host (`hosts: ca` or `delegate_to: ca`): needs
  `/usr/bin/step`, a running `step-ca` and the provisioner password file.
- The CA must accept the requested `--not-after` (see
  `step_ca_claims_max` in the `step_ca` role).

## Variables

| Variable | Type | Required | Default | Purpose |
|---|---|---|---|---|
| `step_ca_issue_service` | string or null | yes | `null` | Short service name: output directory and file names. |
| `step_ca_issue_common_name` | string or null | yes | `null` | Certificate common name (usually the service DNS name). |
| `step_ca_issue_sans` | list | no | `[]` | Subject alternative names; each becomes a repeated `--san`. |
| `step_ca_issue_out_dir` | string | no | `/etc/step-ca/out/<service>` | Issuance output directory. |
| `step_ca_issue_not_after` | string | no | `"2160h"` | Certificate lifetime (`--not-after`). |
| `step_ca_issue_renew_margin_seconds` | integer | no | `2592000` | Reissue when less than this margin remains. |
| `step_ca_issue_provisioner` | string | no | `"admin"` | JWK provisioner name. |
| `step_ca_issue_password_file` | string | no | `/etc/step-ca/password.txt` | Provisioner password file on the CA host. |
| `step_ca_issue_steppath` | string | no | `/etc/step-ca` | STEPPATH (config/defaults.json: ca-url/root/fingerprint). |
| `step_ca_issue_debug_mode` | boolean | no | `false` | Debug output on changes. |

## Example

```yaml
- name: Issue the PostgreSQL server certificate on the CA host
  ansible.builtin.include_role:
    name: "step_ca_issue"
  delegate_to: "ca"
  vars:
    step_ca_issue_service: "postgresql"
    step_ca_issue_common_name: "postgresql.svc.dragons-nest.home.arpa"
    step_ca_issue_sans:
      - "postgresql.svc.dragons-nest.home.arpa"
      - "172.25.40.151"
```

## Limitations

- The key is issued on the CA host and stays in the output directory; the
  role does not transport material — that is the service playbook's job.
- Check mode reads the remaining lifetime of an existing certificate. It skips
  issuance and skips copying the root if the destination directory is new.
  Real runs repair a missing key and reissue inside the renewal margin.
