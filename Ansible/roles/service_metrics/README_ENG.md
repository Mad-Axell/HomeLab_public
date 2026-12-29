# service_metrics

The UniFi OS probe pins the certificate on every loopback connection, reads Network with a dedicated local read-only account and logs out. Pass JSON on stdin to `/usr/local/bin/service-metrics-unifi` with port, fingerprint (lowercase SHA-256), site, devices (alias to MAC), username and password from `vault_service_metrics_unifi_username` and `vault_service_metrics_unifi_password`. Both secrets are required when enabled. Missing devices report zero adoption and connected status. Zero clients is valid.

Publishes local service observations, functional results and mount status in
an atomic node_exporter textfile. The timer runs once a minute. Functional
results are 1 for success, 0 for failure and 2 for a mixture of successes and
failures. The time of the last probe is separate.

Requires Linux with Python 3, systemd and the configured node_exporter
textfile directory. The programs referenced by the profile must be installed.
The service runs as root to use local command and mount interfaces. Profiles
must contain trusted local read-only commands.

| Input | Default | Purpose |
|---|---|---|
| `service_metrics_profile` | `null` | Required application profile |
| `service_metrics_oidc_probe_enabled` | `false` | Install the optional OIDC viewer probe. Requires Python requests on that host. |
| `service_metrics_unifi_probe_enabled` | `false` | Install the optional loopback controller probe with a configured certificate pin. |
| `service_metrics_ca_source` | `null` | Optional public CA file on the controller, copied to `/etc/service-metrics-ca.pem` |
| `service_metrics_textfile_directory` | `/var/lib/prometheus/node-exporter` | Existing textfile output directory |
| `service_metrics_units` | Service and timer | Internal list of packaged units |
| `service_metrics_debug_mode` | `false` | Report a change with the `debug` tag |

The OIDC viewer probe accepts its settings on stdin, verifies the internal CA,
checks Grafana access with a dedicated viewer and verifies the OAuth2 Proxy
rejection for that identity. A Vaultwarden profile can check native SSO and
synchronization using a separate invited account. It exports explicit pass or fail samples and a timestamp.

The controller probe checks the SHA-256 leaf certificate pin before login.
It reads per-AP client counts and ends the session. Update the profile pin
when the administrator rotates the controller certificate.

A profile names the `service` and supplies `probes` or `mounts`. A probe has
`signal`, `argv`, optional `subject`, `environment` and a list of regexes
`expect` that must all match stdout. Optional `stdin` supplies protected
input to the process without putting its contents in the command line. Set `check: false` for measurements.
`observations` use a first capture group and an optional `factor`.
`prometheus_families` copies only the named families from trusted local
Prometheus text returned by the command, including counter and histogram
metadata. Use unique metric names within the exporter.
`json_signals` use an optional `collection` key path and `field` within each
named object. For a list of objects, `label_field` selects the stable name.
A value is an observation unless an `above` threshold is set.
A mount entry specifies `path`, source regex, `fstype` and `mode`. The check
uses the visible mount when several binds share that path. Mounts require
the profile's `lxc_target`. An optional `companions` list on the primary
profile publishes additional services with their own name and probes on
the same exporter. Service names must be distinct. An optional recording profile defines
`root`, `cameras` and `maximum_age` for per-camera Frigate files.

```yaml
- role: service_metrics
  service_metrics_profile:
    service: "web"
    probes:
      - signal: "ready"
        argv: ["/usr/bin/curl", "--fail", "--silent", "http://127.0.0.1:8080/ready"]
```

Manages the runner, a root-only profile, the optional CA, two units and a
textfile. The handler reloads systemd unit definitions. Check mode previews
files and does not run probes. Profile contents and command results are
excluded from the Ansible log.
