# grafana

## Русский

Устанавливает Grafana из официального APT-репозитория `apt.grafana.com` на
Debian-хост, пишет `grafana.ini` из шаблона с подключением к внешнему
PostgreSQL (базу и роль создаёт сама при `grafana_database_manage: true`) и
декларативно провизионирует источники данных и дашборды, а также ставит
плагины через `grafana-cli`.
Сценарий `dashboard_templates` отдельно публикует шаблоны через уже
настроенный файловый провайдер. Сценарий `datasources` обновляет источники
установленной Grafana. HTTP-интерфейс можно привязать к loopback, а файл
источников можно настраивать отдельным сценарием. Роль поддерживает HTTPS
с сертификатом, переданным плейбуком. Тег `grafana_tls` обновляет TLS-файлы. Роль поддерживает настройку срока сессии и выхода через IdP. В check mode можно проверить новый хост до установки пакета.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Installs Grafana on a Debian host from the official `apt.grafana.com` APT
repository, renders `grafana.ini` from a template with an external
PostgreSQL connection (creating the database and role itself when
`grafana_database_manage` is true), provisions datasources and dashboards
declaratively, and installs plugins via `grafana-cli`.
The `dashboard_templates` entry point publishes templates through an
existing file provider. The `datasources` entry point updates an installed
Grafana server's datasources. The HTTP listener can be restricted to loopback,
and the datasource file can be managed separately from installation.
The role supports HTTPS using a caller-supplied certificate and a configurable OAuth username. Check mode
can preview a fresh host before package installation. The `grafana_tls` tag updates the TLS files. The role supports session lifetimes and IdP logout.

Full documentation: [README_ENG.md](README_ENG.md)
