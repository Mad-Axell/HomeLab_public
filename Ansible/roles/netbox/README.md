# netbox

Installs NetBox natively from a release archive, against an external PostgreSQL and
an external Redis, served by gunicorn behind nginx.

- [English documentation](README_ENG.md)
- [Русская документация](README_RUS.md)

PostgreSQL TLS / TLS PostgreSQL: `netbox_database_sslmode`, `netbox_database_sslrootcert`.

The role installs ACL tools for Ansible privilege changes. Роль устанавливает ACL-инструменты для смены пользователя Ansible.

Check mode skips handlers. Обработчики пропускаются в check mode.

A planned Nginx symlink appears in the dry run once Nginx is installed. В check mode можно увидеть план ссылки Nginx после установки пакета.

NetBox 4.6.10 docs / справка NetBox 4.6.10: `pymdown-extensions<12.2`.

Optional scoped API reader / опциональный ограниченный API-читатель: `netbox_api_automation_user`.

The scoped account requires authentication for NetBox views. Режим ограниченной учётной записи требует входа в NetBox.
Owned-record writes / запись собственных объектов: `netbox_api_automation_write_models`.
