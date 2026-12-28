# debian_offline_packages

Install missing Debian 13 amd64 packages without external guest connectivity.

## Requirements and changes

The controller requires Debian 13 amd64 with current archive keyring, Python 3, APT, signed Debian repository access and space in /var/tmp. The guest needs Python 3, tar, APT, dpkg-query, root and /var/tmp. Requires shared inventory list install_packages_names. No secrets. Reads guest dpkg status, creates temporary APT state on the controller and transfers an archive of authenticated dependencies. Guest APT cannot download or remove packages. Installs missing packages and their dependencies. Both staging directories are removed in always. Existing packages are not upgraded independently.

## Check mode

Reports missing packages only. Dependency planning and package content diffs require installation. Tag debug reports changes. No handlers.

## Variables

| Input | Type | Default | Purpose |
|---|---|---|---|
| `debian_offline_packages_packages` | list | `[]` | Additional packages for this guest |
| `debian_offline_packages_debug_mode` | bool | `false` | Report package changes |
| `debian_offline_packages_sources` | list | `
  - "deb http://deb.debian.org/debian trixie main"
  - "deb http://deb.debian.org/debian-security trixie-security main"` | Debian sources verified by APT |

## Usage

```yaml
- hosts: isolated_debian
  become: true
  roles:
    - role: debian_offline_packages
      vars:
        debian_offline_packages_packages: [curl, jq]
```
