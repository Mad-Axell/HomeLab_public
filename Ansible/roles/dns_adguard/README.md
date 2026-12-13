# dns_adguard

## Русский

Устанавливает и настраивает AdGuard Home как DNS-фильтр на Debian. Пароль администратора передается только внешним Vault-хэшем.

Полная документация: [README_RUS.md](README_RUS.md)

При первом запуске можно задать поля DNS, список фильтров, пользовательские правила и версию входной схемы.
Для установки выбранного релиза можно проверить SHA-256 перед распаковкой. Временный сбой загрузки допускает ограниченный повтор.
После распаковки роль приводит каталог установки к режиму 0755.

## English

Optional DNS fields, filter lists, custom rules and an input schema version can be set for first startup.
An optional SHA-256 verifies the selected release before extraction. A transient download failure can be retried.
The role sets the installation directory to mode 0755 after extraction.

Installs and configures AdGuard Home as a DNS filter on Debian. The administrator password is supplied only as an external Vault hash.

Full documentation: [README_ENG.md](README_ENG.md)
