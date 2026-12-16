# netbox

## Native, not Docker

The repository used to carry `netbox_docker_local`, which dropped a compose file and
started the upstream stack. That stack brings its own PostgreSQL and its own Redis, so on
a host that already runs both it installs a second copy of each, with separate backups,
separate upgrades and separate failure modes. This role uses the ones that exist, and the
Docker role has been removed rather than left as a second way to do the same thing.

## Two services, not one

`netbox` serves requests. `netbox-rq` runs the background queue: webhooks, custom scripts,
housekeeping. Only the first is obvious, and its absence is not: without the worker the
site answers normally, jobs are accepted, and none of them ever run. Both units are
installed and enabled together for that reason.

## The Python floor is checked, not assumed

A NetBox release declares `requires-python`, and 4.6 wants 3.12 or newer — which Debian 12
does not have. Installing there does not fail with a message about the interpreter: pip
gets far enough to build a dependency and reports that dependency instead. The role reads
the interpreter version and refuses up front, naming the real reason.

Raise `netbox_minimum_python` along with `netbox_version` when moving to a release with a
higher floor.

## Upgrades are a symlink

The archive unpacks into `/opt/netbox-<version>` and `/opt/netbox` is a symlink to it, so
moving between releases swaps one link and rolling back swaps it once more. Nothing has to
be deleted to get back to where you were.

`MEDIA_ROOT` deliberately sits outside that tree: uploaded attachments and device images
would otherwise live inside a directory that an upgrade replaces.

## Two Redis databases

NetBox needs two and will not share one. The task queue and the cache have different
lifetimes; clearing the cache would discard queued jobs if they sat on the same number. The
role refuses a configuration that gives both the same value.

## Transitive pip dependencies

NetBox 4.6.10 pins mkdocstrings 1.0.6. Its documentation build requires
`pymdown-extensions<12.2`. The role passes this constraint to the pip resolver
together with the release requirements. [Upstream compatibility issue](https://github.com/mkdocstrings/mkdocstrings/issues/829).

## The API token is created once

When `netbox_api_token_var` is set, the role creates a v2 API token for the web
superuser. The value must be a ready-made `nbt_<key>.<plaintext>` string from the
secrets store: NetBox stores only an HMAC digest, so the role can only verify the
key exists - an existing token is never rewritten or compared; when rotating,
issue a new key. A write-enabled token is required by seed and integration
playbooks that talk to the REST API.

## ALLOWED_HOSTS

A request whose `Host` header is not listed is rejected by Django. The symptom is a site
that appears broken rather than an error that points at configuration, so list every name
and address the instance will be reached by, including the bare IP.

## Database TLS and installation checks

Use a DNS name in `netbox_database_host`, set `netbox_database_sslmode: "verify-full"`
and provide the absolute `netbox_database_sslrootcert` path to verify the server
name and certificate chain. The CA must already be readable on the managed host.
The default mode is `prefer`, and the CA path defaults to `null`. These settings
also apply to the optional database provisioning tasks.

Set `netbox_download_checksum` to an `algorithm:value` checksum to validate the
release archive before unpacking it. The verified archive is cached under
`/var/cache/netbox-<version>.tar.gz`. The default `null` uses the release URL directly.

Check mode plans system changes. It skips source extraction, Python dependency
installation, migrations and account creation. Templates with paths inside a
missing release or Nginx installation are rendered when installed. Settings
that contain credentials suppress diff output.

The package list includes ACL tools for tasks executed as the NetBox system account.

The restart and reload handlers only run on a real apply.

On an installed release, check mode can forecast the Nginx symlink before the template is written.

## Scoped API reader

With `netbox_api_automation_user` set, the role creates a passwordless account and
a v2 token sourced from the configured secret. Set
`netbox_api_automation_models` to the permitted `app_label.model` names and
`netbox_api_automation_sources` to exact CIDRs. Both lists are required for
this mode and are empty by default. The account name defaults to `null`.
`netbox_api_self_service_tokens` defaults to `true` for standard deployments.
Set it to `false` for a source-restricted account so it cannot issue another
token. The role then trusts only the peer IP header set by its own Nginx.
A token key owned by another user and a privileged existing account cause a failure.

The scoped reader mode requires authentication and applies the token after service configuration and handlers.
The automation token defaults to read-only. To grant add and change access to
owned records, declare `netbox_api_automation_write_models` as a subset of the
readable models and provide `netbox_api_automation_record_field`. The role then
sets up an exact-match custom field and permits updates to its `docs:` IDs.
The integration has no delete permission. Both options are unset by default.
