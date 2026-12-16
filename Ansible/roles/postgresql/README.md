# postgresql

Installs a PostgreSQL server whose cluster lives on storage outside the container,
and manages its settings, client authentication, roles, databases and optional server TLS files.
It can verify extension packages and install extensions in declared databases.
The `postgresql_tls` tag selects the certificate update and cluster reload.

Устанавливает PostgreSQL на внешнем хранилище и настраивает аутентификацию,
роли, базы данных и TLS-файлы сервера.
Поддерживаются проверяемые пакеты расширений и установка расширений в заданные базы.
Тег `postgresql_tls` выбирает обновление сертификата и reload кластера.

- [English documentation](README_ENG.md)
- [Русская документация](README_RUS.md)
