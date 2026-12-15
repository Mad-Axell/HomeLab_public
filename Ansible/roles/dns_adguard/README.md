# dns_adguard

## Русский

Устанавливает и настраивает AdGuard Home как DNS-фильтр на Debian. Пароль администратора передается только внешним Vault-хэшем.

Полная документация: [README_RUS.md](README_RUS.md)

При первом запуске можно задать поля DNS, список фильтров, пользовательские правила и версию входной схемы.
Начальные поля DNS поддерживают лимит запросов и список отдельных IP-адресов, для которых действует исключение.
Точка входа `dns_api` согласует выбранные поля DNS через локальный API работающего экземпляра.
Для установки выбранного релиза можно проверить SHA-256 перед распаковкой. Временный сбой загрузки допускает ограниченный повтор.
При повторном запуске роль сохраняет права существующего каталога установки.

## English

Optional DNS fields, filter lists, custom rules and an input schema version can be set for first startup.
The DNS seed supports a query rate limit and individual IP addresses exempted from that limit.
The `dns_api` entry point reconciles selected DNS fields through a running instance's loopback API.
An optional SHA-256 verifies the selected release before extraction. A transient download failure can be retried.
Subsequent runs preserve the permissions of an existing installation directory.

Installs and configures AdGuard Home as a DNS filter on Debian. The administrator password is supplied only as an external Vault hash.

Full documentation: [README_ENG.md](README_ENG.md)
