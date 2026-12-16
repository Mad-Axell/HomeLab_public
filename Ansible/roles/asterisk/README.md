# asterisk

## Русский

Роль устанавливает Asterisk из репозитория Sangoma FreePBX (в Debian пакета
нет начиная с bookworm) и минимально управляет его
конфигурацией через шаблоны: транспорты и конечные точки/транки в
`pjsip.conf`, контексты диалплана в `extensions.conf` и диапазон портов медиа
в `rtp.conf`. Для регистрируемых абонентов можно задать лимит контактов.

Полная документация: [README_RUS.md](README_RUS.md)

## English

The role installs Asterisk from the Sangoma FreePBX repository (Debian ships
no asterisk package since bookworm) and minimally manages its
configuration through templates: transports and endpoints/trunks in
`pjsip.conf`, dialplan contexts in `extensions.conf` and the media port range
in `rtp.conf`. A contact limit can be set for registering subscribers.

Full documentation: [README_ENG.md](README_ENG.md)
