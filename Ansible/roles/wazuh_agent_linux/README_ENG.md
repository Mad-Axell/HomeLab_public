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

Monitors SSH, PAM, sudo and account metadata without sending file contents. Start and restart require a separately provisioned nonempty /var/ossec/etc/client.keys. Expects the manager at 127.0.0.1 TCP 1514.

Automatic enrollment and active response are disabled. No secret inputs. Configuration diff is suppressed. The debug tag shows summaries only.

Besides /var/log/wazuh-probe.log, the agent reads /run/wazuh-journal/events.log.
Every 5 s wazuh-journal.service reads the current boot via journalctl with
a cursor in /run/wazuh-journal/cursor.json. The initial window is 6 s.
It projects pam_unix failures for login, sshd, su and sudo plus sudo denials
“command not allowed” and “user NOT in sudoers”. Allowed _COMM values
include pamtester for the fixture. An empty logname preserves PAM decoding without forwarding the login. The new record contains time, process,
PID, reason, a validated user name and loginuid if present. No command
text or arguments. A successful read produces a timestamped heartbeat
once a minute. Temporary unrotated output is for short tests only.
A crash before committing the cursor may duplicate an event.
Handler Restart wazuh-journal timer reloads unit definitions.
Without an enrollment key both timer and agent stay stopped.

Requires Python 3 and systemd. Installs /usr/local/lib/wazuh-journal.py
and wazuh-journal service and timer units under /etc/systemd/system
without boot activation. Check mode skips a new timer. A previously
installed 4.14.12-1 amd64 build requires no media. Other builds are rejected.

## Inputs

- `wazuh_agent_linux_files` — internal resource map, do not override.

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
