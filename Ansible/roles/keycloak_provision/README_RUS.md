# Роль keycloak_provision

Сводит один realm Keycloak и объекты внутри него через Admin REST API
(модули `community.general.keycloak_*`). Роль работает на стороне
контроллера: её цель — тот хост, на который назначен плей, обычно
`localhost`.

## Что делает

- Проверяет вход: непустой URL API, пользователь провижининга, имена
  переменных секретов и целевой realm, отличный от `master`.
- Поддерживает realm в наличии и включённым.
- Поддерживает объявленные группы верхнего уровня (группы не удаляет).
- Сводит пользователей: существование, `enabled`, членство в группах,
  `required_actions` и, когда задан `password_var`, парольный креденшел.

  `CONFIGURE_TOTP` в `required_actions` автоматически снимается,
  когда у пользователя уже есть OTP-креденшел, чтобы
  повторные прогоны не требовали повторной регистрации.
- Сводит confidential OIDC-клиентов: redirect URI, web origins,
  post-logout redirect URI, секрет клиента и protocol mappers. Клиенты
  создаются с `standard_flow_enabled`, без implicit/direct grants и с
  `full_scope_allowed: false`, если элемент не переопределяет это.

## Требования

- Коллекция `community.general` (модули `keycloak_realm`, `keycloak_group`,
  `keycloak_user` и `keycloak_client`; внутри используется модуль URL
  Ansible, дополнительных Python-зависимостей нет).
- Доступный Keycloak Admin API (`keycloak_provision_url`) — указывайте
  слушатель бэкенда, чтобы провижининг не зависел от маршрута прокси.
- Учётная запись провижининга с правами на целевой realm: начальный
  администратор роли `keycloak` подходит через `admin-cli`.

## Управляемые ресурсы

- Realm `keycloak_provision_realm` (создаётся при отсутствии, держится
  включённым).
- Группы верхнего уровня, пользователи realm и OIDC-клиенты из
  соответствующих переменных. Объекты вне списков не трогаются.

## Переменные

См. английскую таблицу в [README_ENG.md](README_ENG.md); состав и типы
полностью совпадают. Настройки клиента поддерживают `frontchannel_logout` и словарь `attributes` для Back-Channel Logout.

## Секретные внешние входы

Указываются только по имени; playbook подключает `VARS/secrets.yml`:

- переменная, названная `keycloak_provision_auth_password_var`;
- каждый `password_var` в `keycloak_provision_users`;
- каждый `secret_var` в `keycloak_provision_clients`.

Все вызовы API работают под `no_log`.

## Пример

См. [README_ENG.md](README_ENG.md) — пример идентичен.

## Ограничения

- Управление realm ограничено наличием, display name, флагом enabled и
  `keycloak_provision_realm_options`. Параметр
  `keycloak_provision_recovery_codes_enabled` имеет тип boolean и по умолчанию
  равен `false`. При включении выставляет выпуск резервных кодов для новых
  пользователей и разрешает резервные коды как альтернативный второй
  фактор во встроенном browser flow.
- Check mode показывает изменения, которые модули умеют предсказать;
  сведение секрета клиента сообщает API, а не сравнение значений.
- Роль ничего не удаляет; удаление вне её области.

При `keycloak_provision_manage_realm: false` роль проверяет наличие включённого realm и применяет только выбранные ресурсы. По умолчанию `true` роль также настраивает сам realm.
