# loki

Поддерживает настройки хранения по tenant. Supports per-tenant retention settings.

Роль добавляет источник с отдельным ключом подписи, совместимым с Debian 13.
Пакет запускается после применения конфигурации роли.

The role adds a source with a dedicated signing key compatible with Debian 13.
The package starts after the role applies its configuration.

## Русский

Устанавливает Grafana Loki из официального APT-репозитория Grafana на Debian и
настраивает однобинарное развёртывание: хранилище на файловой системе,
retention через compactor и управляемый systemd-сервис.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Installs Grafana Loki from the official Grafana APT repository on Debian and
configures a single-binary deployment: filesystem storage, retention through
the compactor and a managed systemd service.

Full documentation: [README_ENG.md](README_ENG.md)
