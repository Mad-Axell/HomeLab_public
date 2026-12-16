# appliance_web_ingress

Installs a dedicated nftables table and a systemd startup unit. The table
accepts local console recovery and one exact IPv4 proxy-to-appliance pair.
It drops other inbound traffic to the configured TCP port. It only owns
`/etc/appliance-web-ingress.nft`, its systemd unit, and the
`inet appliance_web_ingress` table. Linux with systemd, the installed
`/usr/sbin/nft`, and administrative access are required. No package is installed.

| Variable | Type | Meaning |
| --- | --- | --- |
| `appliance_web_ingress_proxy` | string | Required exact proxy IPv4 address. |
| `appliance_web_ingress_address` | string | Required exact appliance IPv4 address. |
| `appliance_web_ingress_port` | int | TCP web port, default 80. |
| `appliance_web_ingress_debug_mode` | bool | Change summary with tag `debug`, default false. |

Include the role with privileges, for example with
`appliance_web_ingress_proxy: "192.0.2.2"` and
`appliance_web_ingress_address: "198.51.100.3"`.
The restart handler submits the successful nftables validation as an atomic
replacement of the table. Check mode reports the file differences and skips
runtime verification.
