# frigate

This role creates a Frigate Docker Compose project and manages its startup through `frigate.service`.

## What it does

- Creates the Compose project, protected `config/config.yml`, startup guard and systemd service.
- Verifies the dedicated mount, filesystem root, type, source and read-write mode in the LXC before Docker starts the project. The media bind uses `create_host_path: false`.
- Verifies the effective Docker mount before running the native `/init`. It performs a five-second write, `fsync`, read and removal probe on the verified mount in `.homelab-health`.
- Starts the project at system boot and after Docker restarts. The Frigate Docker restart policy is `"no"`. A systemd handler applies configuration changes.

## Requirements

- Docker Compose v2, systemd and Python 3 in the LXC. The Frigate image needs Python 3 on `PATH` and the configured native entrypoint. The example uses the standard image profile with an empty `CMD`.
- Recording storage mounted outside the LXC and available for reads and writes at startup.
- `become: true` for managed directories.
- The `vault_frigate_config` secret from the playbook's `VARS/secrets.yml`.

## Managed resources

- Packages: none.
- Files: Compose project, guard and configuration below `frigate_project_directory`, plus `/etc/systemd/system/frigate.service`. The guard uses `.homelab-health` on verified storage.
- Services: `frigate.service` and the Frigate container.
- Users/groups: none.
- Firewall/API objects: container-published ports.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `frigate_debug_mode` | boolean | no | `false` | Reports whether the role changed anything. |
| `frigate_project_directory` | string | no | `"/opt/frigate"` | Compose-project directory. |
| `frigate_media_directory` | string | no | `"/mnt/frigate"` | Existing media mount in the LXC. |
| `frigate_media_mount` | mapping | yes | `null` | Expected `fstype`, exact mountinfo `source` and optional mountinfo `root` for a dedicated subdirectory (defaults to `/`). |
| `frigate_image` | string | no | stable image | Frigate image. |
| `frigate_image_entrypoint` | string | no | `"/init"` | Native image entrypoint. |
| `frigate_container_name` | string | no | `"frigate"` | Container name. |
| `frigate_shm_size` | string | no | `"1gb"` | Shared-memory size. |
| `frigate_devices` | list | no | `[]` | Explicitly exposed devices. |
| `frigate_ports` | list | no | default ports | Published ports. |
| `frigate_extra_networks` | list | no | `[]` | External Docker networks (for example `cam_streams` from the go2rtc role), attached as external. |
| `vault_frigate_config` | string | yes | - | Complete Frigate `config.yml` content from Vault. |

## Usage

```yaml
---
- name: Deploy Frigate
  hosts: frigate
  become: true
  vars_files:
    - ../VARS/secrets.yml
  roles:
    - role: frigate
      vars:
        frigate_media_mount:
          fstype: cifs
          source: "//nas.example.test/recordings"
        frigate_devices: ["/dev/bus/usb:/dev/bus/usb"]
```

## Check mode and diff mode

Check mode previews file changes. Fetching a missing image, mount verification, the write probe and service startup run in normal mode after PVE has delivered the mount to the guest. The application configuration diff is disabled.

For a storage-guard rollout in an existing LXC, use
`--tags frigate --skip-tags frigate_app_config` to preserve the deployed
`config/config.yml`. Use the normal playbook run for a fresh deployment.

## Dependencies

- Docker Compose v2 and ready storage. The project plan specifies storage provisioning and the separate runtime controller.
