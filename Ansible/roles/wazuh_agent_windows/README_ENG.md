# wazuh_agent_windows

Check Windows subscriptions and optionally stage a disabled agent.

Python 3 on the controller checks the XML and exact ID sets for Security,
Defender, Sysmon and PowerShell by default. Requires ansible.windows 3.5.0.
Verify actual XPath matching on Windows separately. Disabling preview requires a
disposable offline Windows VM, administrative control transport, facts, configured
Sysmon, four enabled channels, no active adapters and no running agent.
Checks Authenticode and SHA-256 for MSI 4.14.12, installs it, disables WazuhSvc
and replaces ossec.conf in the default x86 directory on C:.
No enrollment, Sysmon installation, process creation events or command text.
Check mode skips service and file when predicting a new install. No handlers.

Automatic enrollment and active response are disabled. No secret inputs. Configuration diff is suppressed. The debug tag shows summaries only.

## Inputs

- `wazuh_agent_windows_preview` (true) — local validation only.
- `wazuh_agent_windows_msi` (null) — absolute MSI path for staging.
- `wazuh_agent_windows_sha256` — internal digest in defaults, do not override.
- `wazuh_agent_windows_debug_mode` (false) — change summaries.

## Example

```yaml
- hosts: localhost
  gather_facts: false
  roles:
    - role: wazuh_agent_windows
      vars:
        wazuh_agent_windows_preview: true
```
