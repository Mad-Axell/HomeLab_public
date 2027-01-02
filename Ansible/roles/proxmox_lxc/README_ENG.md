# proxmox_lxc

Before selecting an image the role checks AppArmor in sysfs and rejects `unconfined` in the existing VMID configuration, including saved sections, and in requested extra lines. It grants no automatic exceptions. Verify the actual PID 1 profile inside the guest separately.

## Actions and resources

The role creates or updates one LXC through the Proxmox API and configures
the root disk, net0, DNS, resources, mount points and boot policy.
It uses `lineinfile` for extra settings in `/etc/pve/lxc/<vmid>.conf`.
When startup is enabled, the role retries until the guest starts.
By default, an existing VMID uses `state: present` and `update: true`.
With `proxmox_lxc_create_only`, the role requires successful creation.
An occupied VMID stops the role before editing LXC config or starting the
guest. The caller checks whether the VMID is free in check mode.
The role does not reinstall the OS, replace an existing root filesystem
with a new image, delete a guest or upgrade packages inside it.

## Template selection

1. Set `proxmox_lxc_template_os: "debian"` for the newest numeric system
   release. Add `proxmox_lxc_template_os_version: "12"` to stay on one
   branch. Quote dotted releases such as `"24.04"` for Ubuntu. Legacy
   `"debian-13"` works without a separate version. For other sections
   specify the exact OS. A null or `"latest"` ostemplate uses the catalog.
   An explicit volume bypasses it unless template_download=true.
   After creation, the PVE fact `proxmox_lxc_created_guest` holds the
   new guest alias. It is null on subsequent runs and in check mode.
2. Each apply using the catalog runs `pveam update` on the node and requires
   explicit success. The role filters `pvesh get /nodes/<node>/aplinfo` by
   section, OS and architecture. The system section requires the
   `<branch>-standard` package. Only one package family is allowed.
   Dotted numeric versions may include a numeric revision after a hyphen.
   For example, `13.10-1` sorts after `13.9-2`. Pre-releases are excluded.
3. The highest version must identify a single archive with a SHA-512 digest.
   `pvesm path` resolves its path on the selected storage. The role uses
   `community.proxmox.proxmox_template` to fetch a missing archive. A cached
   file is reused. Both paths verify SHA-512 against the catalog before
   passing the exact `storage:vztmpl/filename` to the API. Refresh errors,
   ambiguity, a missing version or a checksum mismatch stop provisioning.
   The role does not delete old files or fall back to a previous release.
4. For offline provisioning, set a prepared `storage:vztmpl/filename` and
   leave the download switch disabled. This skips catalog access, download
   and catalog checksum verification. Verify offline materials separately.

## Requirements and dependencies

The role needs a PVE host with LXC management privileges, API and storage
access, `community.proxmox`, `proxmoxer` and `requests` on the controller.
Automatic selection also requires `community.general.version_sort`, `pveam`,
`pvesh`, `pvesm`, a signed catalog and file-backed storage supporting `vztmpl`.
For certificate verification the controller must trust the API certificate.

Run the play on the guest's owner only. The API node name comes from
`proxmox.api_node` or the inventory alias of the node. Guest inventory
requires `ansible_host`, `proxmox.type: lxc`, `proxmox.node`, `proxmox.vmid`
and a `network` mapping with `interface`, `bridge`, `prefix`, `gateway`,
`dns_servers` and `search_domain`. The `firewall`, `mac` and `vlan_tag`
fields are optional. Network settings come from guest inventory. The guest's
resource, description, mount, raw configuration and template selection
settings take precedence over equivalent values on the managing host.

## Variables

| Variable | Type | Required | Default | Description |
|---|---|---|---|---|
| `proxmox_lxc_target_host` | string | yes | `null` | Inventory alias of the target LXC |
| `proxmox_lxc_api_host` | string | no | `ansible_host` | PVE API address on the managing host |
| `proxmox_lxc_api_user` | string | yes | `null` | API principal supplied by the play |
| `proxmox_lxc_api_password` | string | yes | `—` | External API password input |
| `proxmox_lxc_validate_certs` | boolean | no | `false` | Verify the PVE TLS certificate |
| `proxmox_lxc_timeout` | integer | no | `60` | Seconds per API operation |
| `proxmox_lxc_root_password` | string | no | `—` | Optional initial root password from the play |
| `proxmox_lxc_pubkey` | string | no | `null` | Optional public key at creation |
| `proxmox_lxc_start_after_create` | boolean | no | `true` | Ensure the guest is running after provisioning |
| `proxmox_lxc_onboot` | boolean | no | `true` | Start on PVE boot |
| `proxmox_lxc_create_only` | boolean | no | `false` | Require creation on a free VMID |
| `proxmox_lxc_start_retries` | integer | no | `10` | Retry count while PVE registers the new guest |
| `proxmox_lxc_start_delay` | integer | no | `3` | Seconds between start attempts |
| `proxmox_lxc_template_download` | boolean | no | `false` | Legacy switch for automatic selection even with an explicit volume ID |
| `proxmox_lxc_template_os` | string | when auto-selecting | `null` | OS family or legacy exact branch |
| `proxmox_lxc_template_os_version` | string/integer | no | `null` | Exact release. Defaults to the highest numeric release |
| `proxmox_lxc_template_storage` | string | no | `local` | PVE storage for downloaded appliances |
| `proxmox_lxc_template_section` | string | no | `system` | Appliance catalog section |
| `proxmox_lxc_template_arch` | string | no | `amd64` | Exact architecture in the catalog |
| `proxmox_lxc_template_timeout` | integer | no | `600` | Seconds to wait for the template download |
| `proxmox_lxc_ostemplate` | string | no | `null` | latest or an explicit storage:vztmpl/archive volume ID |
| `proxmox_lxc_cores` | integer | no | `1` | Virtual core count |
| `proxmox_lxc_cpus` | number | no | `null` | Legacy CPU option, leave unset to preserve CPU units |
| `proxmox_lxc_cpuunits` | integer | no | `1000` | CPU scheduling weight |
| `proxmox_lxc_memory` | integer | no | `512` | Memory in MiB |
| `proxmox_lxc_swap` | integer | no | `512` | Swap in MiB |
| `proxmox_lxc_disk_storage` | string | no | `local-lvm` | Storage for the root filesystem |
| `proxmox_lxc_disk_size` | integer | no | `8` | Root disk size in GiB |
| `proxmox_lxc_features` | list | no | `[]` | Container features for the API |
| `proxmox_lxc_unprivileged` | boolean | no | `true` | Use an unprivileged container |
| `proxmox_lxc_description` | string | no | `Managed by Ansible` | PVE guest description |
| `proxmox_lxc_mount_volumes` | list | no | `[]` | Complete set of API-managed mount points |
| `proxmox_lxc_extra_config_lines` | list | no | `[]` | Raw LXC lines with regexp, line and optional state |
| `proxmox_lxc_zfs_bind_guards` | list | no | `[]` | Optional writable ZFS bind sources with absolute `path`, `dataset`, and expected numeric `guid` as a string |
| `proxmox_lxc_debug_mode` | boolean | no | `false` | Enable safe change summaries |

The play supplies API credentials and an optional initial root password
through external secret variables. The role does not load the secrets file.
With `community.proxmox` 1.6.0 the `cpus` parameter can override `cpuunits`
during creation and becomes `cpulimit` during updates. Use `cores` for
the core count and `cpuunits` for the scheduler weight.

## Example

Limit `hypervisors` to the owner of `example-guest`. Define the guest
inventory profile as described above.

```yaml
---
- name: Provision a guest on its owning node
  hosts: hypervisors
  gather_facts: false
  become: true
  vars_files:
    - "../VARS/secrets.yml"
  roles:
    - role: proxmox_lxc
      vars:
        proxmox_lxc_target_host: "example-guest"
        proxmox_lxc_api_user: "{{ vault_proxmox_lxc_api_user }}"
        proxmox_lxc_api_password: "{{ vault_proxmox_lxc_api_password }}"
        proxmox_lxc_validate_certs: true
        proxmox_lxc_template_os: "debian"
```

## Check mode and diagnostics

For configured ZFS binds, the role installs a per-VMID script on the Proxmox node
and attaches an LXC pre-start hook. The hook checks the actual mounted source,
ZFS GUID, and read-write state before the guest starts. Changing an intended
dataset requires updating the expected GUID explicitly. Check mode previews
the hook line for a guest whose configuration already exists.
After starting an unprivileged guest, the role uses its live ID map to assign an
empty root-owned bind to the guest root. It preserves ownership already within
the map and stops if other ownership requires migration. Check mode skips this
step because the running guest's ID map may be unavailable.

With `--check --diff`, the role reads the local catalog without refreshing
it and checks the digest of a cached file. It does not fetch missing files.
The preview cannot establish catalog freshness, download availability or
successful guest creation. An empty catalog fails automatic selection.
API tasks without check mode support are skipped. Secrets and API results
are protected from logging and diff output. Change summaries use the
`debug` tag and `proxmox_lxc_debug_mode`. Changes to the host service drop-in notify a systemd daemon reload handler.

## Controlled bind transition for an existing guest

The `bind_transition` entry point verifies the source datasets and the
executables in `proxmox_lxc_mount_verifiers`, on the inventory node for
`proxmox_lxc_target_host`. A populated `proxmox_lxc_mount_verifiers` selects
an `ExecStartPre` drop-in for `pve-container@<VMID>.service` in the
Proxmox host namespace. `proxmox_lxc_mount_verifier_units` optionally lists
the systemd services required before the guard can run and defaults to an
empty list. It computes a candidate from exact
`proxmox_lxc_bind_transition_remove` and `proxmox_lxc_bind_transition_add`
lines without modifying snapshot blocks. These lists default to empty.
The real change requires `proxmox_lxc_bind_transition_apply: true`, which
defaults to false. It installs the pre-start verifier, gracefully stops the
guest if it is running, applies the config and starts the guest. The previous
config and host service drop-in are restored if the new boot fails. Check mode forecasts the change
without stopping the guest or writing its configuration.
