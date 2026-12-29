# pfsense_metrics_key

Requires pfSense 2.9 with PHP, OpenSSH, one UID 0 owner and an existing
/root/.ssh directory. The Linux collector requires root, Python 3 and
OpenSSH. Install community.crypto 3.2.0. Both inventory hosts need verified
administrative Ansible access and IPv4 addresses in ansible_host.

| Input | Default | Purpose |
|---|---|---|
| pfsense_metrics_key_collector | null | Required collector inventory alias |
| pfsense_metrics_key_state | present | absent revokes only the exact rule |
| pfsense_metrics_key_debug_mode | false | Report changes under the debug tag |

Resources

- `/etc/service-metrics-pf_ed25519`, `/etc/service-metrics-pf_ed25519.pub`
- `/etc/service-metrics-pf_hosts`, `/usr/local/bin/service-metrics-pf`
- `/var/lib/service-metrics-pf.stop`
- pfSense `system/user`, `/root/.ssh/authorized_keys`, `/var/run/service-metrics-key.lock`

The role creates a dedicated Ed25519 key on the collector without rotation.
Only root holds the private key. No role secret inputs are required. The host
key comes from the trusted administrative session. The role saves a single
line with restrict, the source address and a forced command on pfSense. It
rejects requests other than metrics and returns only JSON gateway statistics
and the PF state count. Stored and active keys must agree. Revocation keeps
the collector files.

```yaml
- name: Provision the metrics key
  hosts: firewall
  become: true
  gather_facts: false
  roles:
    - role: pfsense_metrics_key
      vars:
        pfsense_metrics_key_collector: metrics_host
```

Run `/usr/local/bin/service-metrics-pf IPv4` as root. On failure the .stop
file prevents further connections. Verify access and keys independently,
then remove only this file and perform one probe. The role installs no timer
and has no handlers. Check mode validates the configuration under a lock
without publishing a key. An initial preview without an existing key cannot
compare key contents. Key diffs are suppressed. Test real SSH access separately.
