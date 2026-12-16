# netbox_seed

This role applies NetBox objects described in variables through the REST API. It
does not reason about topology: every element of a `netbox_seed_*` list is a
ready-made `data` dict for the matching module of the `netbox.netbox` collection.
The role only validates access, applies objects in dependency order, and handles
primary IPs in a second pass after the addresses exist.

## What it does

Validates the API URL and token, then applies in order: RIRs → sites → racks →
manufacturers → device roles and IPAM roles → device types → VLAN groups and
VLANs → cluster types and clusters → prefixes → devices → virtual machines →
device and VM interfaces → MAC addresses → IP addresses → primary IPs of devices and VMs.

## Requirements

- A reachable NetBox REST API (the role calls `netbox_seed_api_url` from the host
  the play runs on).
- The `netbox.netbox` collection and the `pynetbox` package in the interpreter
  Ansible executes modules with on that host.
- A write-enabled v2 API token (`nbt_<key>.<plaintext>`) — created by the
  `netbox` role when `netbox_api_token_var` is set.

## Managed resources

- NetBox objects listed in the `netbox_seed_*` lists; every object gets
  `netbox_seed_state` (`present` or `absent`).
- `netbox.netbox` does not delete objects absent from the lists: the role
  guarantees the declared state, it does not mirror the catalogue.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `netbox_seed_debug_mode` | boolean | no | `false` | Object-count summary. |
| `netbox_seed_api_url` | string | yes | `null` | NetBox base URL, e.g. `http://172.25.40.15`. |
| `netbox_seed_api_token_var` | string | yes | `null` | Name of the variable holding the `nbt_<key>.<plaintext>` token. |
| `netbox_seed_validate_certs` | boolean | no | `true` | TLS certificate validation for https URLs. |
| `netbox_seed_state` | string | no | `present` | `present` or `absent` for all objects. |
| `netbox_seed_rirs` | list | no | `[]` | `data` for `netbox_rir`. |
| `netbox_seed_sites` | list | no | `[]` | `data` for `netbox_site`. |
| `netbox_seed_locations` | list | no | `[]` | `data` for `netbox_location`; site children for room-placed devices. |
| `netbox_seed_racks` | list | no | `[]` | `data` for `netbox_rack`. |
| `netbox_seed_manufacturers` | list | no | `[]` | `data` for `netbox_manufacturer`. |
| `netbox_seed_device_roles` | list | no | `[]` | `data` for `netbox_device_role`. |
| `netbox_seed_ipam_roles` | list | no | `[]` | `data` for `netbox_ipam_role`. |
| `netbox_seed_device_types` | list | no | `[]` | `data` for `netbox_device_type`. |
| `netbox_seed_vlan_groups` | list | no | `[]` | `data` for `netbox_vlan_group`. |
| `netbox_seed_vlans` | list | no | `[]` | `data` for `netbox_vlan`. |
| `netbox_seed_cluster_types` | list | no | `[]` | `data` for `netbox_cluster_type`. |
| `netbox_seed_clusters` | list | no | `[]` | `data` for `netbox_cluster`. |
| `netbox_seed_prefixes` | list | no | `[]` | `data` for `netbox_prefix`. |
| `netbox_seed_devices` | list | no | `[]` | `data` for `netbox_device`. `primary_ip4` is applied in a second pass after the addresses exist. |
| `netbox_seed_device_bays` | list | no | `[]` | `data` for `netbox_device_bay`; each item needs `name`, `device` (parent) and `installed_device` (child). |
| `netbox_seed_wireless_lan_groups` | list | no | `[]` | `data` for `netbox_wireless_lan_group`. |
| `netbox_seed_wireless_lans` | list | no | `[]` | `data` for `netbox_wireless_lan`; `vlan` may reference a VLAN by name. |
| `netbox_seed_cables` | list | no | `[]` | `data` for `netbox_cable`; terminations reference existing interfaces. |
| `netbox_seed_services` | list | no | `[]` | `data` for `netbox_service`; `device` or `virtual_machine` plus `protocol`/`ports`. |
| `netbox_seed_virtual_machines` | list | no | `[]` | `data` for `netbox_virtual_machine`. `primary_ip4` same as devices. |
| `netbox_seed_device_interfaces` | list | no | `[]` | `data` for `netbox_device_interface`. |
| `netbox_seed_vm_interfaces` | list | no | `[]` | `data` for `netbox_vm_interface`. |
| `netbox_seed_mac_addresses` | list | no | `[]` | `data` for `netbox_mac_address`; each item needs `mac_address` and `assigned_object` pointing at an existing interface. |
| `netbox_seed_ip_addresses` | list | no | `[]` | `data` for `netbox_ip_address`. |
| `netbox_seed_build` | boolean | no | `false` | Build the datasets from the Ansible inventory inside the role (`tasks/build.yml`); when `false` the role consumes pre-built lists only. |
| `netbox_seed_only` | list | no | `groups['all']` | Inventory aliases covered by the build; per-service playbooks pass one alias. |

## Usage

```yaml
---
- name: Seed NetBox from the network registry
  hosts: localhost
  gather_facts: false
  vars_files:
    - ../VARS/secrets.yml
  roles:
    - role: netbox_seed
      vars:
        netbox_seed_api_url: "http://172.25.40.15"
        netbox_seed_api_token_var: netbox_api_token
```

## Check mode and diff mode

`netbox.netbox` modules support `--check` and show a `diff` of object changes. A
first `--check` run is valid: objects to be created are reported as planned.
Limitation: `primary_ip4` is only forecast on the second pass and may not
resolve for addresses not yet created.

## Dependencies

- `netbox.netbox` collection (in the private repository's `requirements.yml`).
- `pynetbox` package in the Ansible interpreter on the executing host.

## Native IPAM for NetBox 4.6.10

The `native_connections` entry point runs on the controller after `native_ipam` with the inventory input. Set `netbox_seed_native_connections` to the generated version 1 connection plan. This entry point uses the same API URL, token variable, ownership field and debug mode as `native_ipam`. It reconciles device and VM interfaces, IP and MAC addresses, passive port mappings, planned cables and services. It skips records with unresolved dependencies. An existing record without the expected ownership marker blocks a conflicting creation. Check mode uses API reads and aggregate counts. Verification of server-side write validation requires an apply.

Use `tasks_from: native_ipam`. Supply `netbox_seed_native_ipam` with the generated
`vlans`, `prefixes` and `carrier_prefixes` dictionaries. Set the required
`netbox_seed_native_id_field`, `netbox_seed_native_vlan_group_name` and
`netbox_seed_native_vlan_group_slug`. The generated plan defaults to an empty
dictionary and the names default to `null`. The entry point uses
`netbox_seed_api_url` and the existing secret reference `netbox_seed_api_token_var`.
The token needs source-restricted permission to read and manage the projection’s
own VLAN groups, VLANs and prefixes.

Check mode reads existing objects and forecasts additions and updates. Native
writes preserve unmanaged objects, fail on identity collisions and avoid delete.
Changes are reported as counts. TLS verification follows the standard Python
certificate store for HTTPS endpoints. The documented direct Ansible API endpoint
can also be passed as an HTTP URL.

Supply `netbox_seed_native_inventory` to apply sites, rooms, racks, manufacturers,
device types, device roles, physical devices, device bays and VMs. It defaults
to `null`, which selects IPAM. The adapter keeps the recorded placement and
holds devices with unresolved rack heights or compute placement. VM
device references use the installed NetBox API directly. The scoped token must
have ownership-restricted write access for the additional models.
