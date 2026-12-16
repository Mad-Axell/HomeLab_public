# vpn_adguard

The role installs the official AdGuard VPN CLI client into a Debian container,
brings its configuration to a state suitable for unattended operation and
prepares the container to act as an egress gateway for other hosts on the
network.

AdGuard VPN is an egress tunnel to AdGuard servers. The role does not run a VPN
server and does not accept inbound connections from remote clients: remote
access into the lab requires a separate service.

## What it does

- Asserts that the target system is Debian and that `/dev/net/tun` is available
  inside the container; TUN mode does not work without that device.
- Installs `ca-certificates` and `curl`, plus `nftables` when the gateway part
  is enabled.
- Downloads the official install script to a file and runs it non-interactively
  (`-a y`) instead of piping `curl` straight into `sh`.
- Installs the client only when it is missing, or when `vpn_adguard_version` is
  set and the installed version does not match it.
- Applies the client settings: operating mode, TUN routing mode, the ban on
  rewriting the system resolver, the tunnel DNS server and the suppression of
  interactive hints.
- In gateway mode, keeps the boot default of IPv4 forwarding off. A dedicated
  service atomically loads OUTPUT/FORWARD filters and tunnel NAT, then enables
  forwarding. Stopping the tunnel leaves the filter in place.
- Creates a systemd unit that raises the tunnel at boot and, after connect,
  restores the routes of the subnets that must stay off the tunnel.
- With `vpn_adguard_watchdog_enabled` deploys a watchdog: a systemd timer with
  a oneshot service and a health-check script that restarts the tunnel service
  when the client wedges in a recovery loop (the `oneshot` unit still reports
  `active`, so systemd cannot see the failure itself). When the watchdog is
  disabled the role removes its script and units.

## Limitations

- The role **does not log in to an AdGuard account**. The official client
  authenticates interactively (credentials or a browser link), so
  `adguardvpn-cli login` is performed manually once before the tunnel service is
  first started. Until the login is done, `connect` fails and the unit enters
  `failed`.
- Gateway provisioning requires verified IPv4 tuples. Forwarding accepts only
  matching TCP between the uplink and the tunnel. Local output allows only the
  configured DNS and NTP, provider sockets, tunnel destinations and management
  replies. Preserve the upstream firewall and host INPUT policy.
- The client stores its configuration and session per user. The role runs and
  installs the unit as `root`, so the login must also be performed as `root`.

## Tunnel properties that affect the upstream router

Verified against a live system on 2026-09-06 (AdGuard VPN CLI v1.7.12).

**ICMP does not traverse the tunnel.** nftables counters on the gateway: 28
probes out, 0 replies back, while TCP to the same addresses works. The practical
consequence is that ICMP gateway health checks on the upstream router can never
succeed. pfSense offers `dpinger` and nothing else, so such a gateway needs
`Disable Gateway Monitoring`; otherwise it stays `Offline` forever, and with
`Skip rules when gateway is down` the router drops the policy-routing rule
altogether and traffic stops being routed while the tunnel is perfectly healthy.
Failure stays closed regardless: if the tunnel dies, the container loses its
route through `tun0` and drops the packets here.

**The tunnel is IPv4 only.** `tun0` never gets an IPv6 address. If the resolver
still hands clients AAAA records, they attempt IPv6, stall until timeout and only
then fall back to IPv4 - measured at 4-15 s to connect instead of 0.08 s. The fix
belongs on the resolver, not here; in AdGuard Home it is `disable_ipv6`. The
symptom reads as a slow tunnel even though the tunnel is not involved.

## Requirements

- Ansible: the `ansible.posix` collection (the `sysctl` module), pinned in the
  project-level `requirements.yml`.
- Target OS: Debian.
- Privileges: `become: true`.
- Container: in an unprivileged LXC the `/dev/net/tun` device must be bound from
  the host, otherwise the role stops at the `assert`.
- Network: access to `raw.githubusercontent.com` to download the install script
  and to the AdGuard servers for the tunnel itself.

## Managed resources

- Packages: `ca-certificates`, `curl`; `nftables` when
  `vpn_adguard_gateway_enabled: true`.
- Files: `vpn_adguard_installer_path`; the files the vendor installer creates in
  `/opt/adguardvpn_cli` and the symlink in `/usr/local/bin`;
  `/etc/sysctl.d/99-vpn-adguard-forward.conf`;
  `/etc/nftables.d/vpn-adguard.nft`; a managed block in `/etc/nftables.conf`;
  `/etc/systemd/system/<vpn_adguard_service_name>.service`;
  when the watchdog is enabled also `vpn_adguard_watchdog_script_path` and the
  units `/etc/systemd/system/<vpn_adguard_watchdog_unit_name>.service`/`.timer`.
- Services: `vpn-adguard-guard` when the gateway part is enabled;
  `<vpn_adguard_service_name>`;
  `<vpn_adguard_watchdog_unit_name>.timer` when the watchdog is enabled.
- Users/groups: none
- Firewall/API objects: `inet vpn_adguard_guard` for OUTPUT/FORWARD and
  `ip vpn_adguard_nat` for tunnel masquerading.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `vpn_adguard_installer_url` | string | no | official release channel URL | Install script URL; the path segment selects the channel. |
| `vpn_adguard_installer_path` | string | no | `"/usr/local/src/adguardvpn-cli-install.sh"` | Where the install script is downloaded to. |
| `vpn_adguard_install_parent_directory` | string | no | `"/opt"` | Directory passed to the installer with `-o`. |
| `vpn_adguard_version` | string or null | no | `null` | Version pin passed with `-V`; `null` installs the latest build. |
| `vpn_adguard_mode` | string | no | `"TUN"` | Client mode: `TUN` or `SOCKS`. |
| `vpn_adguard_tun_routing_mode` | string | no | `"AUTO"` | TUN routing mode: `NONE`, `AUTO` or `SCRIPT`. |
| `vpn_adguard_dns_server` | string or null | yes in gateway mode | `null` | Client DNS and permitted IPv4 uplink resolver. |
| `vpn_adguard_change_system_dns` | string | no | `"off"` | Allow the client to rewrite the system resolver: `on` or `off`. |
| `vpn_adguard_show_hints` | string | no | `"off"` | Interactive client hints: `on` or `off`. |
| `vpn_adguard_location` | string or null | no | `null` | Location for `connect -l`; `null` uses the fastest or last one. |
| `vpn_adguard_service_name` | string | no | `"adguardvpn-tunnel"` | Name of the systemd unit the role creates. |
| `vpn_adguard_service_state` | string | no | `"started"` | Steady service state: `started` or `stopped`. |
| `vpn_adguard_service_enabled` | boolean | no | `true` | Start the tunnel service on boot. |
| `vpn_adguard_gateway_enabled` | boolean | no | `true` | Prepare the container to act as a gateway. |
| `vpn_adguard_uplink_tcp` | list | no | `[]` | Exact `{address, port}` IPv4 TCP destinations for connections from the gateway on its uplink. |
| `vpn_adguard_gateway_policy` | mapping or null | yes in gateway mode | `null` | Verified IPv4 tuples and uplink. See the input format below. |
| `vpn_adguard_lan_subnets` | list of strings | yes when the gateway is enabled | `[]` | Source CIDRs whose traffic is masqueraded into the tunnel. Include the transit subnet to the router, not just client segments - see defaults. |
| `vpn_adguard_tunnel_interface` | string | no | `"tun0"` | Tunnel interface created by the client. |
| `vpn_adguard_bypass_networks` | list of strings | no | `[]` | CIDRs kept off the tunnel to preserve manageability. |
| `vpn_adguard_bypass_gateway` | string or null | yes when the list above is not empty | `null` | Next hop for the bypass routes. |
| `vpn_adguard_watchdog_enabled` | boolean | no | `false` | Deploy a systemd timer watchdog that restarts the tunnel when the client wedges. |
| `vpn_adguard_watchdog_interval_sec` | integer | no | `120` | Seconds between watchdog checks. |
| `vpn_adguard_watchdog_probe_url` | string | no | `"https://1.1.1.1/cdn-cgi/trace"` | URL probed through `tun0`; must be an IP literal so it never depends on DNS. |
| `vpn_adguard_watchdog_probe_timeout_sec` | integer | no | `10` | Probe timeout in seconds. |
| `vpn_adguard_watchdog_fail_count` | integer | no | `2` | Consecutive failures that trigger a tunnel restart. |
| `vpn_adguard_watchdog_max_restarts` | integer | no | `3` | Maximum restarts inside the sliding window. |
| `vpn_adguard_watchdog_window_sec` | integer | no | `3600` | Sliding window for the restart budget in seconds. |
| `vpn_adguard_watchdog_script_path` | string | no | `"/usr/local/sbin/adguardvpn-watchdog.sh"` | Internal. Path of the health-check script. |
| `vpn_adguard_watchdog_unit_name` | string | no | `"adguardvpn-watchdog"` | Internal. Base name of the watchdog units. |
| `vpn_adguard_binary_path` | string | no | `"/opt/adguardvpn_cli/adguardvpn-cli"` | Internal. Path of the client executable. |
| `vpn_adguard_ip_command` | string | no | `"/usr/sbin/ip"` | Internal. Path of `ip` used by the bypass routes in the unit. |
| `vpn_adguard_nft_command` | string | no | `"/usr/sbin/nft"` | Internal. Path of `nft` used to validate the ruleset. |
| `vpn_adguard_sysctl_file` | string | no | `"/etc/sysctl.d/99-vpn-adguard-forward.conf"` | Internal. Sysctl file keeping forwarding disabled at boot. |
| `vpn_adguard_nftables_file` | string | no | `"/etc/nftables.d/vpn-adguard.nft"` | Internal. File holding the filter and masquerade tables. |
| `vpn_adguard_nftables_table` | string | no | `"vpn_adguard_nat"` | Internal. Name of the nftables table; the template and the check must use the same name. |
| `vpn_adguard_guard_table` | string | no | `"vpn_adguard_guard"` | Internal. Filter table name. |
| `vpn_adguard_guard_service_name` | string | no | `"vpn-adguard-guard"` | Internal. Service that controls forwarding. |
| `vpn_adguard_ipv4_pattern` | string | no | IPv4 address pattern | Internal. Validation of the rule inputs. |
| `vpn_adguard_nftables_main_config` | string | no | `"/etc/nftables.conf"` | Internal. Main nftables configuration. |
| `vpn_adguard_packages` | list of strings | no | `["ca-certificates", "curl"]` | Internal. Packages needed by the installer. |
| `vpn_adguard_gateway_packages` | list of strings | no | `["nftables"]` | Internal. Packages needed only by the gateway part. |
| `vpn_adguard_debug_mode` | boolean | no | `false` | Enable debug output after significant changes. |

The role takes no secrets: AdGuard account credentials are entered manually
during `adguardvpn-cli login` and are not stored in the inventory.

## Gateway policy input

Provide the following fields in `vpn_adguard_gateway_policy`.

| Field | Value |
| --- | --- |
| `uplink` | Interface distinct from the tunnel and loopback. |
| `ntp_server` | One IPv4 address or `null`. |
| `transport_any_443` | Boolean. When `true`, permits local TCP/UDP 443 to public IPv4 destinations on the uplink, excluding private and special-use ranges — for providers without a stable endpoint list. |
| `transport` | List of `{address, protocol, port}` pinpoint provider endpoints. Protocol is `tcp` or `udp`. May be empty when `transport_any_443` is `true`. |
| `forward_sources` | List of IPv4/CIDR sources allowed to forward into the tunnel with any protocol. Destination selection stays on the upstream router. |
| `forward_tcp` | List of `{source, address, port}`. Source is IPv4 or an IPv4 CIDR. Pinpoint alternative to `forward_sources`; the lists add up, but at least one must be nonempty. |
| `tunnel_tcp_any_ports` | List of literal TCP ports to any tunnel destination for local sockets (for example `[80, 443]` for packages and the watchdog HTTPS probe). |
| `tunnel_tcp` | List of local `{address, port}` destinations through the tunnel. At least one of `tunnel_tcp`/`tunnel_tcp_any_ports` must be nonempty; cover the HTTPS probe if the watchdog is enabled. |
| `management_tcp` | List of `{address, port}` reply pairs. Address is the admin IPv4 and port is the local TCP listener. |

Destination addresses are IPv4 literals and ports are integers. Provide an IPv4
address in `vpn_adguard_dns_server` for the uplink DNS rule. On a fresh
gateway, prepare the required packages and installer access before enabling the
filter. On a guarded gateway, a release change requires an approved package and
download path.

## Usage

```yaml
---
- name: Run vpn_adguard
  hosts: vpn
  become: true
  roles:
    - role: vpn_adguard
      vars:
        vpn_adguard_gateway_policy: "{{ accepted_vpn_gateway_policy }}"
        vpn_adguard_lan_subnets:
          - "192.0.2.0/24"
        vpn_adguard_bypass_networks:
          - "198.51.100.0/24"
        vpn_adguard_bypass_gateway: "203.0.113.1"
        vpn_adguard_dns_server: "203.0.113.53"
        vpn_adguard_debug_mode: true
```

## Handlers

- `Restart AdGuard VPN tunnel` — rebuilds the tunnel after a unit change; it is
  skipped when `vpn_adguard_service_state` is not `started`.

- `Reload AdGuard VPN gateway rules` reloads only the two role-owned tables
  before the tunnel unit is started.

## Tags

- `debug` — the final debug task; disable it with `--skip-tags debug`.

## Templates

- `vpn-adguard.nft.j2` atomically replaces the gateway filter and NAT tables.
- `vpn-adguard-guard.service.j2` controls filter activation and IPv4 forwarding.
- `adguardvpn-tunnel.service.j2` — a `oneshot` unit with `RemainAfterExit`,
  because `connect` daemonises and returns.
- `adguardvpn-watchdog.sh.j2` — the health-check script: the tunnel counts as
  alive only when `adguardvpn-cli status` reports `Connected` **and** an HTTPS
  request through `tun0` succeeds. After `vpn_adguard_watchdog_fail_count`
  consecutive failures it restarts the service, at most
  `vpn_adguard_watchdog_max_restarts` times per
  `vpn_adguard_watchdog_window_sec`; once the budget is exhausted it exits with
  an error and leaves the tunnel as is until intervention. A deliberate stop
  (`is-active` = inactive) is not undone by the watchdog.
- `adguardvpn-watchdog.service.j2` — a oneshot unit running the script once per
  timer tick.
- `adguardvpn-watchdog.timer.j2` — a timer with a period of
  `vpn_adguard_watchdog_interval_sec`; the first check runs one interval after
  boot.

## Check mode and diff mode

On an existing gateway with an active guard service, use
`--tags vpn_gateway_ruleset` to validate and render the ruleset and
reload the guard on change. This supports `--check --diff` and leaves
package installation and tunnel service management out of the selected run.

New systemd units are shown in the diff. Service management is deferred until
the corresponding unit exists on disk. A successful dry run does not exercise
packet delivery or startup ordering.

The role is meant to be run as:

```bash
ansible-playbook playbook.yml --check --diff
```

Honest limitations:

- Installing the client and applying its settings use
  `ansible.builtin.command`, so they do not run in check mode. On a host without
  the client, a check run only reports the package, file and service steps.
- The settings task is additionally guarded by `when: not ansible_check_mode`.
- Managing the watchdog timer is skipped in check mode: its units are written
  by the same play, so under `--check` systemd does not know about them yet;
  the first real run creates and starts the timer.
- A configuration change is detected by comparing the output of
  `adguardvpn-cli config show` before and after the settings are applied. If the
  vendor adds volatile fields to that output, the task will start reporting
  `changed` on every run; verify this during the first real run.
- The package, sysctl, template, block and service tasks fully support
  `--check --diff`.

## Dependencies

- The `ansible.posix` collection (the `ansible.posix.sysctl` module), pinned in
  the project-level `requirements.yml`.

## Notes

- First-run order: run the role, then run `adguardvpn-cli login` once inside the
  container, then `systemctl start <vpn_adguard_service_name>` or run the role
  again.
- `vpn_adguard_change_system_dns` defaults to `off` so that the client does not
  rewrite the container `/etc/resolv.conf` and move it away from the project
  resolver.
- `vpn_adguard_bypass_networks` solves a practical problem: with
  `vpn_adguard_tun_routing_mode: AUTO` the client installs the tunnel routes,
  and replies to inbound connections from other subnets may leave through the
  tunnel. After `connect`, the unit returns such subnets to the original
  gateway. Always list here the network you administer the container from,
  except the network it is directly attached to.
- The role does not upgrade the client automatically: without
  `vpn_adguard_version`, the installer runs only when the client is absent. To
  upgrade, set a new `vpn_adguard_version` or run the client's own update
  command.
- The vendor installer refuses to install over a running daemon
  (`AdGuard VPN is running. Please, stop it before installing`), and the
  service-management task runs after the install, so `-e
  vpn_adguard_service_state=stopped` does not help an upgrade. Before upgrading
  via `vpn_adguard_version`, run `systemctl stop <vpn_adguard_service_name>` on
  the target host first, then run the role - the service task at the end raises
  the tunnel on the new version.
