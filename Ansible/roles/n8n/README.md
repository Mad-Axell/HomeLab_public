# n8n

## Русский

Разворачивает n8n (автоматизация workflows) как проект Docker Compose v2 на хосте с уже установленным Docker, с базой на внешнем PostgreSQL и зафиксированным ключом шифрования учётных данных. Поддерживает настройку владельца через окружение. Traefik настраивается отдельно.

Поддерживает TLS PostgreSQL с проверкой имени и режим сети хоста.

Поддерживает обязательный MFA и настройки редактора за доверенным прокси.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Deploys n8n (workflow automation) as a Docker Compose v2 project on a host with Docker already installed, with a database on an external PostgreSQL and a pinned credential encryption key. Supports the env-managed owner. Traefik uses separate orchestration.

Supports PostgreSQL TLS with hostname verification and host networking.

Supports enforced MFA and editor settings behind a trusted reverse proxy.

Full documentation: [README_ENG.md](README_ENG.md)
