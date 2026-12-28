# unifi_os_server

Installs UniFi OS Server from a local cache and configures its web port.

Requires Debian amd64, root, systemd, Podman with pasta and vendor prerequisites installed in advance. The Linux x64 file must exist at /var/cache/ansible-artifacts/<sha256> on an inventory host with SSH access, trusted ed25519 host key and standard ansible_user, ansible_password and ansible_python_interpreter variables. No role-specific secrets.
Only if both server.conf and the uosserver service are absent, relays the file through a temporary Ansible directory to guest /var/tmp. Verifies SHA256 and version before running the unattended vendor installer with pasta. Cleans up both temporary copies and retains the source. Inconsistent installation markers stop execution. Existing servers are never upgraded.
The installer manages /var/lib/uosserver, a system user, Podman and the service. After version verification, sets WEB_PORT in /var/lib/uosserver/server.conf and restarts uosserver.service by handler on change. The flush_handlers step also processes other pending notifications. Enables and starts the service and waits up to 300 seconds for the configured local TCP listener. Then checks for healthy in uosserver status with 30 retries at 10 second intervals. Status output is hidden. These checks do not validate TLS or login. Setup wizard, cloud, adoption and firewall rules are outside this role.
Check/diff inspects installation markers and an existing service, skipping transfer, installer and wait. Installer output is hidden. The debug tag only reports changes. Diff for server.conf is hidden. No external collections.

## Variables

| Input | Type | Default | Purpose |
|---|---|---|---|
| `unifi_os_server_node` | string | `null` | Inventory host with the verified cache |
| `unifi_os_server_checksum` | string | `null` | Vendor SHA256 digest in lowercase hex |
| `unifi_os_server_version` | string | `null` | Expected installer version |
| `unifi_os_server_ui_port` | integer | `11143` | Managed HTTPS port from 1024 to 65535 |
| `unifi_os_server_debug_mode` | boolean | `false` | Report changes |

## Usage

```yaml
- hosts: controllers
  become: true
  roles:
    - role: unifi_os_server
      unifi_os_server_node: cache
      unifi_os_server_checksum: "{{ verified_release_sha256 }}"
      unifi_os_server_version: "6.0.24"
```
