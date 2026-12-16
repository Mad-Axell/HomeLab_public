# pve_storage_zfs

The `storage_marker` entry point requires `pve_storage_zfs_marker_dataset` with `name`, `guid` and `mountpoint`. It verifies the actual writable ZFS mount and its GUID before creating a read-only `.homelab-storage-id` file. An existing foreign marker blocks the operation. Check mode reads and validates the backing and previews the file change.

The role reproduces host-specific ZFS storage from stable
`/dev/disk/by-id` paths. It uses `community.general.zfs` for datasets and
`community.general.zpool_facts` for health checks. An `ansible.builtin.command`
task is used only for initial `zpool create`, because the installed collection
does not provide a pool-creation module.

Pool creation is blocked unless both values are supplied:

```yaml
pve_storage_zfs_apply: true
pve_storage_zfs_apply_confirmation: CREATE_PVE_ZFS_POOLS
```

Review every device path before enabling apply. Creating a pool can destroy
existing data. Existing pools are never recreated. Dataset and permission
changes also run only when `pve_storage_zfs_apply` is true.

## Verification of existing pools

Because the role only ever creates *absent* pools, a pool that was built
differently from its declaration would otherwise stay invisible: it exists, it
is `ONLINE`, and every run converges green over the defect. Three read-only
checks close that gap. They also run under `--check`, before anything is applied.

| Check | What it catches | Why only a rebuild fixes it |
|-------|-----------------|-----------------------------|
| Topology | The pool has a different shape than declared | ZFS cannot convert a pool between topologies in place |
| Membership | The right shape on the wrong disks, or a pool built from `/dev/sdX` | The declaration no longer describes the hardware |
| `ashift` | The pool was created with the wrong sector size | `ashift` is fixed when a vdev is created, forever |

Topology is read from `zpool list -vH`. That output indents top-level vdevs and
their leaf devices with the same single tab, so the levels cannot be told apart
by indentation; a redundancy group is recognised by its `<type>-<index>` name,
and children without such a name mean a bare stripe. Single-parity raidz is
reported as `raidz1` but declared as `raidz`, so the expected value is mapped
before comparison.

Dataset properties are deliberately not on this list: `community.general.zfs`
applies the declared properties on every run, so they converge on their own.

## Declare every locally set property

The declaration must list **every** property the pool sets locally, not only the
interesting ones. The role applies exactly what it is given, so a property that
exists only on disk is silently lost the moment the pool is recreated. Audit
with:

```bash
zfs get -o name,property,value,source -s local,received all <pool>
```

Two pairings are worth knowing. `xattr=on` is equal to `sa` on current OpenZFS,
not to directory-based xattrs, and it needs `dnodesize=auto` to be useful: with
the legacy 512-byte dnode, extended attributes no longer fit in the
system-attribute area and spill into directory-based storage, which is the cost
`sa` exists to avoid. This matters wherever Samba stores DOS attributes and NT
ACLs, or SELinux stores labels.

## Dataset-only runs

Use `tasks_from: datasets` with `pve_storage_zfs_apply: true` and explicit
`pve_storage_zfs_datasets` to configure datasets in existing pools. This entry
point discovers available pools without creating a pool or changing its settings.
The caller verifies pool identity and mountpoint admission. Check mode previews
dataset changes through the ZFS module.

## Verified recursive read-only views

Use `tasks_from: readonly_view`. Set the view’s name, source mountpoint and
path under `/run` in `pve_storage_zfs_ro_view_name`,
`pve_storage_zfs_ro_view_source` and `pve_storage_zfs_ro_view_path`. The
defaults are `null`. Add the exact source records and observed GUIDs to
`pve_storage_zfs_ro_view_datasets` as `name`, `mountpoint` and `guid`
maps. That list defaults to empty.

The role installs a helper and an enabled oneshot service. The helper requires
the entire source tree to match before creating a private recursive read-only
bind, then checks every destination mount. It uses util-linux recursive mount
attributes and needs host mount privileges. Existing source datasets retain
their ordinary write access. Check mode verifies the source and previews the
files. The real run starts the service and verifies the view.

## Writable aggregate with read-only covers

Use `tasks_from: aggregate_view`. Set the name and unused runtime path with
`pve_storage_zfs_aggregate_name` and `pve_storage_zfs_aggregate_path`. They
default to `null`. Supply `pve_storage_zfs_aggregate_root` with the root dataset
`name`, `guid`, `mountpoint`, `uid` and `gid`. Supply
`pve_storage_zfs_aggregate_children` with child `name`, `guid`,
`mountpoint` and relative `directory`. The root and child declarations are
empty by default.

The helper verifies each source identity, creates empty cover directories on
the dedicated root, and assigns the declared numeric owner and group to that
root directory. It assembles a private mount tree, installs a read-only bind
beneath each writable child, and verifies both layers. The service runs before
Proxmox guest startup. Check mode validates the original mount identities and
forecasts the files. The caller integrates the resulting view with the guest.
