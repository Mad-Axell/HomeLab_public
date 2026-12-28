# unifi_os_server

Installs a new UniFi OS Server from a local cache through Ansible.

Requires Debian amd64, root, systemd, Podman with pasta and vendor prerequisites installed in advance. The Linux x64 file must exist at /var/cache/ansible-artifacts/<sha256> on an inventory host with SSH access, trusted ed25519 host key and standard ansible_user, ansible_password and ansible_python_interpreter variables. No role-specific secrets.
Only if both server.conf and the uosserver service are absent, relays the file through a temporary Ansible directory to guest /var/tmp. Verifies SHA256 and version before running the unattended vendor installer with pasta. Cleans up both temporary copies and retains the source. Inconsistent installation markers stop execution. Existing servers are never upgraded.
The installer manages /var/lib/uosserver, a system user, Podman and the service. Enables and starts uosserver.service and waits up to 300 seconds for local TCP 11143. TCP does not validate TLS or login. Setup wizard, cloud, adoption and firewall rules are outside this role.
Check/diff inspects installation markers and an existing service, skipping transfer, installer and wait. Installer output is hidden. The debug tag only reports changes. No handlers or external collections.

## Variables

| Input | Type | Default | Purpose |
|---|---|---|---|
| `unifi_os_server_node` | string | `null` | Inventory host with the verified cache |
| `unifi_os_server_checksum` | string | `null` | Vendor SHA256 digest in lowercase hex |
| `unifi_os_server_version` | string | `null` | Expected installer version |
| `unifi_os_server_ui_port` | integer | `11143` | Expected local HTTPS listener port |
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
