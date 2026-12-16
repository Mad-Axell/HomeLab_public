# dahua_sip

Uses the Dahua configuration CGI over an authorized controller loopback relay. It reads the SIP table, checks the expected registrar, writes only the selected changed configuration, and verifies the returned fields. The caller must take a protected backup and include `restore.yml` in its failure handler. That entry point writes and verifies the fields saved from the live device immediately before the change.

| Input | Default | Description |
| --- | --- | --- |
| `dahua_sip_relay_port` | `null` | Required integer port of the controller loopback relay |
| `dahua_sip_values` | `{}` | Required map of `SIP.<field>` strings |
| `dahua_sip_expected_registrar` | `null` | Required previously verified registrar |
| `dahua_sip_apply` | `false` | Enables the write after a backup |
| `dahua_sip_reboot_after_write` | `false` | Reboots compatible firmware after a change or an automatic restore |
| `dahua_sip_debug_mode` | `false` | Enables a safe report with tag `debug` |

The caller supplies `vault_dahua_sip_username` and `vault_dahua_sip_password`. It can provide the SIP registration secret as one of the desired settings. Configuration responses and request results are hidden. The role changes device configuration. The optional firmware restart runs through a handler after a verified API write. Check mode reads and checks the SIP table and makes no write.

```yaml
- role: dahua_sip
  vars:
    dahua_sip_relay_port: 36140
    dahua_sip_expected_registrar: "192.0.2.1"
    dahua_sip_values:
      SIP.SIPServer: "192.0.2.2"
```
