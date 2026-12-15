# dns_adguard

Роль устанавливает AdGuard Home, создает минимальную DNS-конфигурацию и управляет его systemd-сервисом на Debian.

## Что делает

- Загружает и устанавливает AdGuard Home.
- **Создаёт начальную** конфигурацию DNS и веб-интерфейса — только если её ещё нет.
- Управляет сервисом `AdGuardHome`; изменение конфигурации вызывает handler перезапуска.

> ⚠ **Роль не управляет конфигурацией работающего экземпляра, и это осознанно.**
> После первого старта файлом `AdGuardHome.yaml` владеет сам AdGuard Home: он
> переписывает его своим полным состоянием — блок-листы, allowlist, DNS rewrites,
> список клиентов, правила фильтрации, хэш пароля администратора. Шаблон роли
> содержит лишь минимум для первого запуска, поэтому его повторная запись
> **удалила бы всё перечисленное**. Задача записи защищена
> `force: {{ dns_adguard_config_force }}` со значением `false` по умолчанию.
>
> Следствие: переменные `dns_adguard_dns_port`, `dns_adguard_web_port`,
> `dns_adguard_admin_user` и `dns_adguard_upstream_dns` применяются **только при
> создании**. На работающем экземпляре меняйте их через API или веб-интерфейс
> AdGuard Home. Прогон роли сообщит об этом отдельным сообщением, чтобы прогон
> без изменений не приняли за применённый.
>
> Сбросить экземпляр до голой конфигурации можно осознанно:
> `-e dns_adguard_config_force=true`. Это уничтожит его текущее состояние.

Через `dns_adguard_seed_dns_options` можно задать списки строк
`local_ptr_upstreams`, `private_networks`, `bootstrap_dns`, `fallback_dns`,
`ratelimit_whitelist`, целое число `ratelimit` и логические поля
`use_private_ptr_resolvers`, `hostsfile_enabled`,
`cache_enabled`, `enable_dnssec`, `aaaa_disabled`. Передавайте поля,
поддерживаемые вашей версией. Для явного отключения указывайте `false`,
для сброса списков используйте `[]`. Для непустого словаря укажите
проверенную версию входной схемы в `dns_adguard_seed_schema_version`.
Она нужна для мигратора конфигурации и не выбирает версию приложения.
Настройки действуют при записи seed.

`dns_adguard_seed_filters` задаёт HTTPS-списки для первого запуска.
Каждая запись задаёт `name`, уникальный `url` и логический `enabled`.
Шаблон назначает уникальные числовые ID в порядке списка.
`dns_adguard_seed_user_rules` задаёт начальные пользовательские правила,
включая исключения для локальных DNS-зон.

## Требования

- Debian или Ubuntu, `become: true` и доступ к URL архива.
- Обязательный секрет `vault_dns_adguard_admin_password_hash` из `VARS/secrets.yml`.

## Изменяемые ресурсы

- Packages: none.
- Files: `/opt/AdGuardHome`, systemd unit и `AdGuardHome.yaml` (последний — только при создании, см. предупреждение выше).
- Services: `AdGuardHome`.
- Users/groups: none.
- Firewall/API objects: none.

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `dns_adguard_debug_mode` | boolean | no | `false` | Показывает факт изменения. |
| `dns_adguard_archive_url` | string | no | официальный URL | Архив AdGuard Home. |
| `dns_adguard_archive_sha256` | string / null | no | `null` | SHA-256 издателя из 64 hex-символов. При заданном значении роль скачивает и проверяет архив до распаковки. Для загрузки действует тайм-аут 30 секунд и ограниченный повтор. |
| `dns_adguard_verified_archive_path` | string | no | `{{ dns_adguard_install_dir }}/.install-archive.tar.gz` | Временный файл проверяемого архива. Удаляется после успешной распаковки. |
| `dns_adguard_install_dir` | string | no | `"/opt/AdGuardHome"` | Каталог установки. При создании роль задаёт режим 0755, при повторном прогоне сохраняет существующие права. |
| `dns_adguard_service_name` | string | no | `"AdGuardHome"` | Имя systemd-сервиса. |
| `dns_adguard_service_state` | string | no | `"started"` | Устойчивое состояние сервиса. |
| `dns_adguard_service_enabled` | boolean | no | `true` | Включает сервис при загрузке. |
| `dns_adguard_config_force` | boolean | no | `false` | Перезаписать существующий `AdGuardHome.yaml`. **Уничтожает состояние экземпляра**; только для осознанного сброса. |
| `dns_adguard_dns_port` | integer | no | `53` | Порт DNS. Только при создании конфигурации. |
| `dns_adguard_web_port` | integer | no | `3000` | Порт веб-интерфейса. Только при создании конфигурации. |
| `dns_adguard_admin_user` | string | no | `"admin"` | Пользователь веб-интерфейса. Только при создании конфигурации. |
| `dns_adguard_upstream_dns` | list | no | `["127.0.0.1:5335"]` | Вышестоящие DNS-серверы. Только при создании конфигурации. |
| `vault_dns_adguard_admin_password_hash` | string | yes | - | Хэш пароля администратора из Vault. |
| `dns_adguard_seed_dns_options` | mapping | no | `{}` | Дополнительные начальные поля DNS, в том числе `ratelimit` (неотрицательное целое число) и `ratelimit_whitelist` (список отдельных IP-адресов в виде строк). |
| `dns_adguard_seed_filters` | list | no | `[]` | Фильтры первого запуска. |
| `dns_adguard_seed_user_rules` | list | no | `[]` | Пользовательские правила первого запуска. |
| `dns_adguard_seed_schema_version` | integer or null | with nonempty seed options | `null` | Версия входной схемы seed. |
| `dns_adguard_seed_dns_option_types` | mapping | internal | См. defaults | Поддерживаемые поля DNS и типы их значений. |
| `dns_adguard_api_username` | string or null | Для `dns_api` | `null` | Существующий пользователь с доступом к API администрирования AdGuard Home. |
| `vault_dns_adguard_api_password` | string | Для `dns_api` | – | Пароль API из внешних переменных секретов. |
| `dns_adguard_api_dns_options` | mapping | Для `dns_api` | `{}` | Поля DNS, возвращаемые API установленной версии, и их целевые значения. |

## Использование

```yaml
---
- name: Configure AdGuard Home
  hosts: dns
  become: true
  roles:
    - role: dns_adguard
      vars:
        dns_adguard_upstream_dns: ["127.0.0.1:5335"]
```

Для действующих настроек используй `ansible.builtin.import_role` с
`name: dns_adguard` и `tasks_from: dns_api`. Роль читает текущие значения
и передаёт отличающиеся поля API по loopback на `dns_adguard_web_port`.
При необходимости AdGuard Home сам перенастраивает DNS-слушатель.

## Check mode и diff mode

В check mode роли без установки проверяемый архив не скачивается и не распаковывается. Регистрация systemd-сервиса также имеет ограничения check mode. Шаблон конфигурации использует `no_log: true` и `diff: false`, поэтому секретный хэш не выводится.

В check mode сценарий `dns_api` читает действующие настройки и показывает
имена полей к изменению. При применении он перечитывает их и сверяет
результат. Значения API и учётные данные скрыты в выводе Ansible.

Пустой список bootstrap DNS дополнительно проверяется в сохранённой
конфигурации. AdGuard Home может показывать в API серверы по умолчанию
при пустом сохранённом списке.

## Зависимости

- None
