# wazuh_agent_linux

Stage an offline Linux agent with file integrity monitoring.

Only for a fresh offline Debian 13 amd64 LXC guest with loopback,
root, facts, systemd, python3-apt, xz-utils and package dependencies
including lsb-release. Verifies SHA-256 of a staged 4.14.12-1 DEB,
installs it, replaces /var/ossec/etc/ossec.conf completely, validates
configuration and disables boot startup. For testing only.
Handler Restart wazuh-agent applies profile changes.
Fresh check mode skips configuration and service without the package.
Daemon validation requires a real run.

Monitors SSH, PAM, sudo and account metadata without sending file contents. Reads only test syslog /var/log/wazuh-probe.log. Start and restart require a separately provisioned nonempty /var/ossec/etc/client.keys. Expects the manager at 127.0.0.1 TCP 1514.

Automatic enrollment and active response are disabled. No secret inputs. Configuration diff is suppressed. The debug tag shows summaries only.

## Inputs

- `wazuh_agent_linux_sandbox` (false) — explicit offline guest authorization.
- `wazuh_agent_linux_deb` (null) — required absolute DEB path.
- `wazuh_agent_linux_sha256` — internal digest in defaults, do not override.
- `wazuh_agent_linux_debug_mode` (false) — change summaries.

## Example

```yaml
- hosts: fixture
  gather_facts: true
  roles:
    - role: wazuh_agent_linux
      vars:
        wazuh_agent_linux_sandbox: true
        wazuh_agent_linux_deb: "/mnt/wazuh-agent.deb"
```
