# pfsense_tcp_path

The role creates one exact, IPv4-only TCP pass rule on the selected ingress
interface. It checks the current interface address and existing rule. It
rejects drift, uses pfSense's native configuration reload, and rolls back
the added rule on reload failure. It requires root on pfSense and the native
PHP API. No additional collections or handlers are required.

| Variable | Type | Meaning |
| --- | --- | --- |
| `pfsense_tcp_path_rule` | map | Required `source`, `destination`, `port`, `interface`, `gateway` (current ingress interface IP), and `description`. |
| `pfsense_tcp_path_apply` | bool | Defaults to `false`. Apply in a real run when enabled. |
| `pfsense_tcp_path_debug_mode` | bool | Defaults to `false`. Show the safe change summary with tag `debug`. |

For example, include the role as root on pfSense with
`pfsense_tcp_path_rule: {source: "192.0.2.2", destination: "198.51.100.3", port: 443, interface: "opt1", gateway: "192.0.2.1", description: "Admin proxy TCP path"}`.
Check mode previews the action even if apply is enabled. Diff does not show
the full pfSense configuration.
