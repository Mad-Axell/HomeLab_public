# wazuh_manager

Run an offline Wazuh manager for rule testing.

Only for a fresh offline Debian 13 amd64 KVM guest with loopback,
root, facts, systemd, python3-apt, xz-utils and package dependencies
including lsb-release. Verifies SHA-256 of a staged 4.14.12-1 DEB,
installs it, replaces /var/ossec/etc/ossec.conf completely, validates
configuration and disables boot startup. For testing only.
Handler Restart wazuh-manager applies profile changes.
Fresh check mode skips configuration and service without the package.
Daemon validation requires a real run.

Receives events at 127.0.0.1 TCP 1514, writes alerts.json at level 3 and above. Built-in rules, no Indexer or Dashboard. Restricts the API to 127.0.0.1 via api/configuration/api.yaml.
Each real run verifies listeners 1514 and 55000, absence of listener 1515
and a level 5 alert for rule 5710 from a unique synthetic SSH failure via the
queue socket. This leaves an alert in the log. Agent delivery is untested.
IndexerConnector warnings may occur without an indexer.

Automatic enrollment and active response are disabled. No secret inputs. Configuration diff is suppressed. The debug tag shows summaries only.

## Inputs

- `wazuh_manager_sandbox` (false) — explicit offline guest authorization.
- `wazuh_manager_deb` (null) — required absolute DEB path.
- `wazuh_manager_sha256` — internal digest in defaults, do not override.
- `wazuh_manager_debug_mode` (false) — change summaries.

## Example

```yaml
- hosts: fixture
  gather_facts: true
  roles:
    - role: wazuh_manager
      vars:
        wazuh_manager_sandbox: true
        wazuh_manager_deb: "/mnt/wazuh-manager.deb"
```
