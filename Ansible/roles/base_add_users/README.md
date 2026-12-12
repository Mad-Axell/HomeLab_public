# base_add_users

## Русский

Создает и обновляет локальные учетные записи, их дополнительные группы и при необходимости добавляет пользователей в группу `sudo`. Хэши паролей передаются только через переменные Vault.

В `--check` создание группы остаётся прогнозом. Зависимые проверки учётной записи и домашнего каталога откладываются.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Creates and updates local accounts, their supplementary groups, and optionally adds users to the `sudo` group. Password hashes are supplied only through Vault variables.

In `--check`, creating a group is only simulated. Checks of the dependent account and its home directory are deferred.

Full documentation: [README_ENG.md](README_ENG.md)
