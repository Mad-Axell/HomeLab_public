# alertmanager

Installs the Debian `prometheus-alertmanager` package and configures a standalone service. The package is installed with auto-start suppressed. The role validates routing with `amtool check-config`, writes service arguments, disables the cluster listener and enables the daemon. A non-loopback listener requires server TLS and either basic authentication or verified client certificates.

## Requirements

Debian with the package available, facts gathered and privilege escalation. For TLS the caller supplies existing certificate and key paths readable by the service account. Firewall policy, certificate issuance and receiver setup are provided by the caller.

## Inputs

| Variable | Type | Default | Purpose |
| --- | --- | --- | --- |
| `alertmanager_listen_address` | IPv4 string | `127.0.0.1` | API bind address |
| `alertmanager_listen_port` | integer | `9093` | API TCP port |
| `alertmanager_configuration` | mapping | `null` | Required Alertmanager route and receivers |
| `alertmanager_web_configuration` | mapping | `{}` | Optional native TLS and authentication |
| `alertmanager_debug_mode` | boolean | `false` | Enables the change report under the `debug` tag |

The caller passes webhook credentials and password hashes in the respective configuration mappings from its secret store. The role hides these task results and diffs.

## Example

```yaml
- role: alertmanager
  vars:
    alertmanager_configuration:
      route:
        receiver: isolated
      receivers:
        - name: isolated
```

The example binds to loopback and has no notification destination. The role manages `/etc/prometheus/alertmanager.yml`, optionally `/etc/prometheus/alertmanager-web.yml`, `/etc/default/prometheus-alertmanager` and the package service. The package owns its persistent storage under `/var/lib/prometheus/alertmanager`. File changes notify the restart handler. There are no role dependencies. In check mode an existing validator checks the routing file. On a clean host only package installation is previewed until `amtool` exists. The service is left running as configured during a check.
