# cifs_storage_mount

Installs the Debian CIFS client and mounts one SMB 3.1.1 share with
encryption. It keeps credentials in a root-only file and adds the mount to
`/etc/fstab`. An existing unmounted directory must be empty. A live mount
or fstab entry with a different source or filesystem is rejected. The role
checks the effective mount and the existing backing marker after mounting.
It requires root on a Debian-family host with a CIFS-capable kernel and uses
the `ansible.posix` collection. Consumer startup and runtime fencing are the
responsibility of the consumer's storage lifecycle.

| Input | Type and default | Purpose |
|---|---|---|
| `cifs_storage_mount_source` | string, required | UNC in the form `//server/share` |
| `cifs_storage_mount_path` | string, required | Absolute mount directory |
| `cifs_storage_mount_username` | string, required | SMB identity |
| `cifs_storage_mount_credentials_path` | string, required | Absolute path to a root-only credentials file, in an existing directory |
| `cifs_storage_mount_marker` | string, required | Expected contents of `.homelab-storage-id` |
| `cifs_storage_mount_uid` | integer, 0 | UID appearing on the client |
| `cifs_storage_mount_gid` | integer, 0 | GID appearing on the client |
| `cifs_storage_mount_read_only` | boolean, true | Mount the share read-only |
| `cifs_storage_mount_debug_mode` | boolean, false | Report configuration changes with the `debug` tag |
| `vault_cifs_storage_mount_password` | secret string, required | Password supplied by the calling play |

```yaml
- hosts: storage_clients
  become: true
  vars:
    vault_cifs_storage_mount_password: "{{ archive_smb_password }}"
  roles:
    - role: cifs_storage_mount
      vars:
        cifs_storage_mount_source: "//nas.example.org/archive"
        cifs_storage_mount_path: "/mnt/archive"
        cifs_storage_mount_username: "archive-reader"
        cifs_storage_mount_credentials_path: "/etc/archive-smb.credentials"
        cifs_storage_mount_marker: "{{ archive_storage_id }}"
```

Check mode previews package, directory, credentials and fstab changes.
The marker is verified only during a live run. Credentials are excluded from
diff output.
