# prometheus_query

Installs nginx on a dedicated Debian Prometheus host. It disables the
packaged welcome site and configures one listener. Specified clients can
run PromQL queries and read labels, series, metadata and the Prometheus version.
The proxy forwards these requests to an existing Prometheus listener on loopback
at the same port. Administrative routes and other paths are closed.

| Variable | Default | Purpose |
|---|---|---|
| `prometheus_query_address` | `null` | Local IPv4 address of the query listener |
| `prometheus_query_port` | `9090` | TCP port of the listener and loopback upstream |
| `prometheus_query_clients` | `[]` | Required list of IPv4 source addresses |
| `prometheus_query_debug_mode` | `false` | Change summary under the `debug` tag |

```yaml
roles:
  - role: prometheus_query
    prometheus_query_address: "192.0.2.10"
    prometheus_query_clients: ["192.0.2.20"]
```

The site is written to `/etc/nginx/conf.d/prometheus-query.conf`. When it
changes, the handler runs `nginx -t` and reloads nginx. On a fresh host,
check mode forecasts package installation. The site is checked once nginx is present.
