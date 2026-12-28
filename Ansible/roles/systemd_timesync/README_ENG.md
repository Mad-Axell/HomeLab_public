# systemd_timesync

Sets a single static NTP server for systemd-timesyncd.

Requires root, systemd, installed systemd-timesyncd and static networking without DHCP time sources.
Creates /etc/systemd/timesyncd.conf.d/90-ansible.conf with no fallback servers, enables the service, restarts by handler on change and waits up to one minute for synchronization. The flush_handlers step also processes other pending notifications in the play.
Check/diff skips waiting and omits the file when its directory is missing. The debug tag only reports changes. No secrets or extra collections.

## Variables

| Input | Type | Default | Purpose |
|---|---|---|---|
| `systemd_timesync_server` | string | `null` | IPv4 address of the time server |
| `systemd_timesync_debug_mode` | boolean | `false` | Report changes |

## Usage

```yaml
- hosts: servers
  become: true
  roles:
    - role: systemd_timesync
      systemd_timesync_server: "192.0.2.1"
```
