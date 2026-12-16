# immich

The `native_fixture` entry point runs on Proxmox and requires the Debian
LXC template, a local disk storage, Python 3 and the official Docker
packages already checked against a signed vendor index. It creates or
reuses a stopped guest in a reserved fixture VMID range and uses no
guest NIC, credentials or application data. The guest runs a local
synthetic Compose writer and is stopped when the test ends.

| Fixture input | Type and default | Purpose |
|---|---|---|
| `immich_native_fixture` | map or null, null | VMID, pool, template, storage, host staging path, owner and lease hours |
| `immich_fixture_package_source` | string or null, null | Controller directory with the four vendor packages and their validated digest manifest |
| `immich_fixture_package_files` | list of strings | Internal package names and digest manifest transferred to the fixture |
| `immich_fixture_image_source` | string or null, null | Controller directory with four verified OCI archives, the pinned ML model bundle and their checksum manifests |
| `immich_fixture_image_files` | list of strings | Fixed archive and manifest names staged for the application run |

With the optional images the fixture temporarily reserves 4 GiB in the
networkless LXC and checks database migration, first administrator, the
mobile HTTP API, upload, thumbnail, queue reconnection and session logout.
ML is checked by matching a text query to a synthetic image via its embedding.
The fixture uses throwaway app credentials, PostgreSQL, Valkey and synthetic
images. Optimized models are generated on the synthetic backing, where
the fixture requires 12 GiB free before starting. Check mode validates the guest
identity without transferring archives or starting the guest.

Check mode validates the selected guest and previews the staging directory.
The live fixture verifies the writable bind, refuses an absent host
directory and verifies that the writer remains stopped after a Docker
daemon restart.

The fixture runs the Compose storage controller against a synthetic
marker. The controller serializes one project's lifecycle and requires
three matching checks before starting it. After two failed checks or a
change in mount identity, it stops project writers and checks that they
have exited. It recreates the project after the backing has recovered.
An unproven stop leaves a durable hold file. This fixture uses real
Docker, with a synthetic backing probe and writer.

### Guarded profile

The optional `immich_ml_model_bundle` map supplies an absolute archive
`source` on the controller and its `sha256`. The role checks the cache is
mounted separately, verifies the transferred archive, extracts it into
the cache and records its digest. It stops active Immich workers for a
bundle change. Equipped with a bundle, the ML service skips model hub
downloads. A live guarded deployment pulls missing pinned images before
starting the controller. Check mode previews cache installation and skips
archive transfer and image downloads.

The optional `bootstrap_admin` entry point uses the configured local listener
after a guarded application starts. First enrollment requires loopback. The caller supplies
`vault_immich_admin_email` and `vault_immich_admin_password`.
The first registration uses `immich_admin_display_name`, default
`"Lab administrator"`. Later runs verify the native administrator role,
log out and require rejection of the revoked token. Skip this entry
point in check mode so the API session is never changed by a preview.

Set `immich_family_email` (default `null`) and supply
`vault_immich_family_password` to create a separate ordinary account.
`immich_family_display_name` defaults to `"Family"`. An existing account
is verified with the supplied password and its denial at the admin API.
`immich_host_network` defaults to `false`. When enabled for the guarded
profile, the server binds directly to the configured guest address and
port, and the ML service stays on loopback. The guest firewall controls
ingress to the server port.

The optional guarded profile uses digest-pinned images and existing
mounts for `/data` and the machine-learning cache. The controller starts
Compose and checks storage on startup and at runtime. The server entry
point checks the CIFS mount and marker inside the container. Docker
automatic container restarts are disabled. The profile uses full
PostgreSQL TLS validation, with explicit Redis ACL identity and database.

| Input | Default | Purpose |
|---|---|---|
| `immich_storage_guard` | false | Enable the guarded profile |
| `immich_storage_source` | null | Exact UNC backing the data bind |
| `immich_storage_marker` | null | Expected dataset marker |
| `immich_storage_verifier` | `/usr/local/sbin/immich-cifs-backing-probe` | Installed backing verifier |
| `immich_compose_name` | `immich` | Managed Docker Compose project |
| `immich_guard_state_directory` | `/var/lib/immich-storage-guard` | Controller lock and hold state |
| `immich_web_bind_address` | `127.0.0.1` | Host web binding |
| `immich_allow_setup` | false | Permit first-owner setup only on loopback |
| `immich_db_ca_certificate` | null | Public PEM CA of external PostgreSQL |

With the guard enabled `immich_state` accepts `present` or `stopped`.
Check mode previews files and skips controller activation. The calling
play prepares the backing verifier and mounts.

This role deploys Immich (photo library with machine-learning face and object
recognition) as a Docker Compose v2 project on a target host with Docker
already installed — in this project the `immich` host (172.25.40.92, LXC 422).
Bare-metal installation is not supported by upstream; the upstream-supported
path is Docker Compose, which is also the project convention for
container-only services (`uptime`, `frigate`). The stack consists of the
`immich-server` and `immich-machine-learning` containers fed by an `.env`
file. The role uses an external PostgreSQL (in this project 172.25.40.151)
and an external Redis (172.25.40.154) rather than the bundled compose
containers, matching the Docs catalog. By default the role creates its
database, role and the required extensions itself (`immich_manage_database`),
and secrets are passed by variable name through `*_password_var`.

## What it does

- Validates the Debian platform and the required inputs (`immich_db_host`,
  `immich_redis_host`, `immich_db_password_var`, plus
  `immich_db_admin_password_var` when `immich_manage_database` is enabled)
  with an early `ansible.builtin.assert`, then verifies the named secrets
  exist with a separate check - all before any changes.
- Installs `python3-psycopg2` (`immich_database_packages`) needed by the
  `community.postgresql` modules on the target host.
- With `immich_manage_database: true` creates the PostgreSQL role
  `immich_db_user` (LOGIN, password from `immich_db_password_var`), the
  database `immich_db_name` owned by `immich_db_user`, and the extensions in
  `immich_db_extensions` (`vchord`, `earthdistance`, with `cascade` so
  pgvector is pulled in for VectorChord). The connection is made as the
  privileged `immich_db_admin_user` account; all three tasks run with
  `no_log: true`.
- Creates the Compose project directory `immich_project_directory`, the
  library directory `immich_upload_dir` and the model cache
  `immich_ml_cache_dir`.
- Renders `compose.yml` (`Docker_Compose_Immich.j2`): `immich-server`
  publishes `immich_web_port` to container port 2283 and bind-mounts the
  library directory as `/data`; `immich-machine-learning` bind-mounts the
  model cache as `/cache`. Both containers read `env_file: .env` and run with
  `restart: unless-stopped`.
- Writes `.env` (`immich.env.j2`) with `TZ`, `UPLOAD_LOCATION=/data`, the
  `DB_*` connection variables including the password, `REDIS_HOSTNAME`,
  `REDIS_PORT` and optional `REDIS_USERNAME`, `REDIS_DBINDEX` and `REDIS_PASSWORD`; mode `0640`, the task runs
  with `no_log: true` and `diff: false`.
- Brings the project to `immich_state` through
  `community.docker.docker_compose_v2`. When `compose.yml` or `.env` changes,
  the module recreates the containers automatically, so no separate restart
  handler is used.
- Does not create the admin account, configure external libraries or set up
  reverse proxying: the account is created in the Immich onboarding wizard,
  and Traefik publishes the service through its own file provider — both are
  out of the role scope.

## Requirements

- Target OS: Debian 13 (asserted via `ansible_facts.os_family == 'Debian'`),
  an LXC in this project.
- Docker Engine and the Compose v2 plugin on the target host; they are
  installed by the `docker` role, `immich` does not install Docker.
- `become: true` to create directories and work with Docker.
- The `community.docker` and `community.postgresql` collections, pinned in
  the project-level `requirements.yml`.
- An external PostgreSQL server (project: `postgresql`, 172.25.40.151)
  reachable on `immich_db_port`. For the `vchord` extension the server must
  have VectorChord and pgvector installed and `vchord.so` listed in
  `shared_preload_libraries` — that is configured on the server side (the
  `postgresql` role's `postgresql_extra_settings`), not by this role.
- An external Redis server (project: `redis`, 172.25.40.154) reachable on
  `immich_redis_port`.
- `VARS/secrets.yml` loaded by the playbook through `vars_files` — the role
  does not load it itself.

## Managed resources

- Packages: `python3-psycopg2` from `immich_database_packages`.
- Files: `compose.yml` and `.env` in `immich_project_directory`, the
  directories `immich_upload_dir` and `immich_ml_cache_dir`.
- Services: the `immich-server` and `immich-machine-learning` containers via
  Docker Compose.
- Users/groups: none.
- Database objects: with `immich_manage_database: true` the PostgreSQL role
  `immich_db_user`, the database `immich_db_name` and the extensions
  `vchord` + `earthdistance` inside it.
- Firewall/API objects: the container-published port `immich_web_port`.

## Variables

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `immich_debug_mode` | boolean | no | `false` | Change summary in debug output. |
| `immich_state` | string | no | `"present"` | Desired Compose project state: `present` or `absent`. |
| `immich_project_directory` | string | no | `"/opt/immich"` | Compose project directory holding `compose.yml` and `.env`. |
| `immich_upload_dir` | string | no | `"/opt/immich/library"` | Host directory mounted into the server container as `/data`; point it at the mounted photo storage before importing a real library. |
| `immich_ml_cache_dir` | string | no | `"/opt/immich/model-cache"` | Host directory mounted into the ML container as `/cache`. |
| `immich_server_image` | string | no | `"ghcr.io/immich-app/immich-server:release"` | Server image; pin `vX.Y.Z` for a fixed version. |
| `immich_ml_image` | string | no | `"ghcr.io/immich-app/immich-machine-learning:release"` | Machine-learning image; must match the server tag. |
| `immich_ml_model_revision` | string or null | no | `null` | Optional export revision expected by the staged cache. |
| `immich_web_port` | integer | no | `2283` | Host port publishing the web interface. |
| `immich_timezone` | string | no | `"Europe/Moscow"` | IANA timezone for library timestamps. |
| `immich_db_host` | string | yes | `null` | PostgreSQL address; no default, asserted. |
| `immich_db_port` | integer | no | `5432` | PostgreSQL port. |
| `immich_db_name` | string | no | `"immich"` | Immich database; created by the role when `immich_manage_database` is `true`. |
| `immich_db_user` | string | no | `"immich"` | Immich login; created by the role when `immich_manage_database` is `true`. |
| `immich_db_password_var` | string or null | yes | `null` | Name of the variable holding the database password in `VARS/secrets.yml`; written to `.env` as `DB_PASSWORD`. |
| `immich_manage_database` | boolean | no | `true` | Create the database, role and extensions before the first start; `false` expects pre-created objects. |
| `immich_db_admin_user` | string | no | `"postgres"` | Privileged account used only to create the database, the role and the extensions. |
| `immich_db_admin_password_var` | string or null | in manage mode | `null` | Name of the variable holding the privileged password in `VARS/secrets.yml`; required when `immich_manage_database` is `true`. |
| `immich_db_extensions` | list | no | `["vchord", "earthdistance"]` | Internal: extensions created inside the Immich database with `cascade`. |
| `immich_database_packages` | list | no | `["python3-psycopg2"]` | Internal: packages the `community.postgresql` modules need. |
| `immich_redis_host` | string | yes | `null` | Redis address; no default, asserted. |
| `immich_redis_port` | integer | no | `6379` | Redis port. |
| `immich_redis_username` | string or null | no | `null` | Named Redis ACL user. Requires `immich_redis_password_var` when set. |
| `immich_redis_database` | integer or null | no | `null` | Non-negative Redis job database index. A `null` value leaves the Immich default in use. |
| `immich_redis_password_var` | string or null | no | `null` | Name of the variable holding the Redis password in `VARS/secrets.yml`; `null` omits `REDIS_PASSWORD` from `.env`. |

## Secrets

Secrets are not referenced by direct names but through `*_password_var`
variables pointing at keys of `VARS/secrets.yml` (the project convention,
same as `keycloak`, `zabbix_server` and `netbox`): the secret value lives
only in secrets.yml and never lands in host_vars. The playbook loads
`VARS/secrets.yml` via `vars_files`; `defaults/main.yml` declares only the
variable names. Early `ansible.builtin.assert` tasks check the names are set
and that the named secrets exist - both before the first system change.

| Variable | Type | Required | Purpose |
| --- | --- | --- | --- |
| secret named by `immich_db_password_var` | string | yes | Password of `immich_db_user`, e.g. the `immich_db_password` key; written to `.env` as `DB_PASSWORD`. |
| secret named by `immich_db_admin_password_var` | string | in manage mode | Password of the privileged `immich_db_admin_user` account on the PostgreSQL server, e.g. the shared `db_admin_password` key; used only to create the database, the role and the extensions. |
| secret named by `immich_redis_password_var` | string | no | Redis password, e.g. the shared Redis `requirepass` key; written to `.env` as `REDIS_PASSWORD` when the variable name is set. |

`.env` is the only place the role materialises secrets; its task runs with
`no_log: true` and `diff: false`. `compose.yml` holds no secrets.

## Usage

```yaml
---
- name: Deploy Immich
  hosts: immich
  become: true
  vars_files:
    - ../VARS/secrets.yml
  roles:
    - role: docker
    - role: immich
      vars:
        immich_db_host: "172.25.40.151"
        immich_db_password_var: "immich_db_password"
        immich_db_admin_password_var: "db_admin_password"
        immich_redis_host: "172.25.40.154"
        immich_redis_password_var: "redis_requirepass"
```

## Tags

- `debug` — the summary debug task when `immich_debug_mode: true`.

## Templates

- `Docker_Compose_Immich.j2` → `immich_project_directory/compose.yml`
- `immich.env.j2` → `immich_project_directory/.env` (secrets)

## Check mode and diff mode

The role supports `--check --diff`. Limitations:

- `ansible.builtin.file` and the compose template report diffs correctly;
  `.env` never shows a diff (`diff: false`) - expected, not a limitation.
- `community.docker.docker_compose_v2` supports check mode partially:
  predicted changes depend on the Docker daemon, so treat the deployment
  task's check-mode result as an estimate.
- `community.postgresql` modules create nothing in check mode; the database
  side is predicted, not applied.

## Dependencies

- The `community.docker` and `community.postgresql` collections
  (project-level `requirements.yml`).
- The `docker` role as a playbook-level prerequisite; no `meta` dependency is
  used, role order is set by the playbook.
- External: a PostgreSQL server with VectorChord + pgvector installed, a
  Redis server, and `VARS/secrets.yml`.

## Notes

- **VectorChord is mandatory on the PostgreSQL server.** Since Immich v1.133
  (and required since v3) upstream uses the `vchord` extension; it is not
  shipped by Debian packages — install VectorChord on the `postgresql` host
  and add `vchord.so` to `shared_preload_libraries` there (the `postgresql`
  role's `postgresql_extra_settings`), or override `immich_db_extensions`
  and provide equivalent extensions yourself. Without them
  `CREATE EXTENSION` fails.
- `immich_upload_dir` defaults to a local path. The intended target is the
  photo storage mounted into the LXC by the provisioning layer (the
  `behemoth`/`media` share per Docs 06); the mount itself is out of scope —
  override the variable to the mount point.
- Behind Traefik the service is published as
  `immich.dragons-nest.home.arpa`; publishing is the `traefik` role's job,
  this role only exposes `immich_web_port`.
- The `absent` state stops and removes the project containers but keeps
  `compose.yml`, `.env` and on-disk data.
- Reruns are idempotent: a project already in the desired state reports no
  changes.
