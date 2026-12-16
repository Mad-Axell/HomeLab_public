# alloy

Поддерживает mTLS и два потока journald. Supports mTLS, DNS audit and guest lifecycle streams.
Установленный сертификат сохраняет обязательность mTLS. An installed client certificate requires the mTLS profile.

## Русский

Роль устанавливает Grafana Alloy на Debian из официального APT-репозитория
Grafana и настраивает его как агент сбора логов: журнал systemd и файлы
`/var/log/*.log` отправляются в Loki по push API. Метрики агента слушают на
настраиваемом порту, ресурсы ограничены systemd drop-in.

Полная документация: [README_RUS.md](README_RUS.md)

## English

The role installs Grafana Alloy on Debian from the official Grafana APT
repository and configures it as a log collection agent: the systemd journal
and `/var/log/*.log` files are pushed to Loki over the push API. The agent
metrics endpoint listens on a configurable port, and resources are bounded
by a systemd drop-in.

Full documentation: [README_ENG.md](README_ENG.md)
