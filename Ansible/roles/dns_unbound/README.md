# dns_unbound

## Русский

Устанавливает и настраивает локальный рекурсивный резолвер Unbound с DNSSEC trust anchor и root hints на Debian.
Переиспользует trust anchor из пакета и проверяет полную конфигурацию перед перезапуском.
При отложенном HTTPS-обновлении использует локальные либо встроенные root hints.
Поддерживает локальные stub-зоны, зоны отказа и параметры кэша.
Переводит старый запуск службы с отдельного фрагмента на полный конфиг Debian.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Installs and configures a local recursive Unbound resolver with a DNSSEC trust anchor and root hints on Debian.
Reuses the package-owned trust anchor and checks the full configuration before restarting the resolver.
When HTTPS refresh is deferred, it uses existing local or built-in root hints.
Supports local stub zones, refused zones, and cache settings.
Migrates legacy service invocations from the managed fragment to the complete Debian configuration.

Full documentation: [README_ENG.md](README_ENG.md)
