# pfsense_adoption

## Actions, requirements and dependencies

Requires root on pfSense 2.9, PHP, pfctl and active Kea DHCPv4 with one pool on the selected interface, native JSON and control socket. No role secrets. The existing host alias must contain one matching IPv4 in both configuration and live PF. Review consumers before running.

Checks MAC addresses, names, out-of-pool IPv4 addresses, static map conflicts and custom_kea_config. Accepts an empty setting or the exact expected option. Tests a candidate with kea-dhcp4 -t. On change the handler rechecks the revision, writes DHCP and alias fields to the native configuration, restarts DHCPv4 if needed, verifies bindings and option via config-get and replaces one live PF table. On failure it attempts to restore previous fields and runtime state, stopping on concurrent edits. No full XML import or global rule reload.

## Variables

| Variable | Type | Default | Purpose |
|---|---|---|---|
| pfsense_adoption_plan | dict | null | Required scope, alias, ip, option43 (01:04 followed by hexadecimal IPv4), devices containing name, mac, ip strings |
| pfsense_adoption_previous | str | null | Required former alias IPv4 |
| pfsense_adoption_apply | bool | false | Explicitly publish outside check mode |
| pfsense_adoption_debug_mode | bool | false | Report changes under tag debug |

## Check mode and diff mode

Without the apply flag or under --check the role tests temporary JSON and predicts changed. Configuration diff is withheld. Validation cannot prove client delivery. Applying can briefly interrupt DHCP.

## Example

```yaml
- hosts: router
  gather_facts: false
  become: true
  roles:
    - role: pfsense_adoption
      vars:
        pfsense_adoption_previous: "198.51.100.8"
        pfsense_adoption_plan:
          scope: opt1
          alias: WIFI_SERVER
          ip: "192.0.2.9"
          option43: "01:04:C0:00:02:09"
          devices:
            - {name: radio, ip: "192.0.2.5", mac: "02:00:00:00:00:05"}
```
