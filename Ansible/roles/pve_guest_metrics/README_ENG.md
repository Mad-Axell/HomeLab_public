# pve_guest_metrics

Reads native local Proxmox guest state, LXC memory and root filesystem
capacity and free bytes. Reads LXC CPU usage in seconds from cgroup v2
and publishes the smaller of the effective CPU count and the configured quota.
CPU readings are omitted if the cgroup has no valid data.
One systemd timer runs every minute. It publishes only configured VMIDs via an
atomic replacement in the existing node_exporter textfile directory. It records
the last successful collection timestamp. If collection fails the preceding
file remains in place and consumers must reject stale readings.
The collector records guest state changes, uptime resets and kernel OOM events attributed to registered LXC guests under the journal identifier `homelab-lxc-lifecycle`. The previous state and kernel cursor are kept in `/var/lib/pve-guest-metrics`.

## Requirements

Run as root on Proxmox with Python 3, systemd and an existing node_exporter
textfile directory. The role uses the local read-only `pvesh get` commands and
needs no separate API authentication. LXC CPU accounting requires cgroup v2
with Proxmox guest groups under `/sys/fs/cgroup/lxc`.

| Input | Default | Purpose |
|---|---|---|
| `pve_guest_metrics_target` | `null` | Required node scrape target label |
| `pve_guest_metrics_guests` | `[]` | Mappings with integer `vmid`, `kind` (`lxc` or `qemu`), `alias`, and `lxc_target` (empty for VM). Listed LXC guests are expected to run. |
| `pve_guest_metrics_textfile_dir` | `/var/lib/prometheus/node-exporter` | Textfile directory already used by the exporter |
| `pve_guest_metrics_unit_files` | Service and timer | Internal list of packaged units |
| `pve_guest_metrics_debug_mode` | `false` | Change summary under the `debug` tag |

```yaml
- role: pve_guest_metrics
  pve_guest_metrics_target: "192.0.2.10:9100"
  pve_guest_metrics_guests:
    - {vmid: 401, kind: "lxc", alias: "web", lxc_target: "192.0.2.41:9100"}
```

Manages `/usr/local/bin/pve-guest-metrics`, `/etc/pve-guest-metrics.json`,
a service, an enabled timer and `pve-guests.prom`. The handler reloads systemd
unit definitions. Check/diff previews the files and cannot execute the timer
or query Proxmox through the yet-to-be-installed collector.
