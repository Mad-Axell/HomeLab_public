# configure_ufw

## Русский

Настраивает и включает UFW на системах семейства Debian. Набор правил передается явно, поэтому роль не угадывает разрешенные сети или сервисы.
Точка входа `rules` применяет объявленные правила к уже установленному UFW.
На чистом хосте проверочный режим показывает установку пакета UFW.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Configures and enables UFW on Debian-family systems. Rules are supplied explicitly, so the role never guesses allowed networks or services.
The `rules` entry point applies explicit rules to an existing UFW installation.
On a clean host, check mode previews the UFW package installation.

Full documentation: [README_ENG.md](README_ENG.md)

Поддерживает входящие, исходящие и транзитные правила с явным удалением.

Supports inbound, outbound and routed rules with explicit removal.
