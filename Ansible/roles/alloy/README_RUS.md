# alloy

Профиль mTLS включается при заданном `alloy_audit_loki_url`. Отправляет
предупреждения и ошибки в операционный tenant, а журнал выбранных служб
аутентификации и управления в tenant аудита. Отбрасывает строки
с похожими на учётные данные значениями. Для обеих очередей включён
WAL с хранением сегментов до 12 часов. Старая конфигурация сохраняется
на узлах без клиентского сертификата. При действующем клиентском
сертификате роль требует параметры профиля mTLS.

| Дополнительный вход | По умолчанию | Назначение |
|---|---|---|
| `alloy_deb_source` | `null` | Проверенный локальный .deb на контроллере |
| `alloy_audit_loki_url` | `null` | HTTPS URL аудита и включение mTLS |
| `alloy_mtls_certificate` | `null` | Цепочка сертификата отправителя |
| `alloy_mtls_ca` | `null` | Корневой сертификат проверки шлюза |
| `vault_alloy_mtls_key` | Внешний секрет | Закрытый ключ отправителя |
| `alloy_dns_log_file` | `null` | Закрытый файл отобранных DNS-записей для Alloy |
| `alloy_dns_loki_url` | `null` | Отдельный HTTPS-маршрут записи в DNS tenant |
| `alloy_guest_lifecycle_enabled` | `false` | Отправка событий гостей с метками LXC |
| `alloy_stream_service` | `inventory_hostname` | Метка сервиса |
| `alloy_stream_target` | `inventory_hostname` | Метка источника |

Роль устанавливает Grafana Alloy — поддерживаемый преемник Promtail — на
Debian из официального APT-репозитория Grafana (`apt.grafana.com`) и
настраивает его как агент сбора логов: журнал systemd и файлы
`/var/log/*.log` отправляются в Loki по push API. Пакета `alloy` в
репозиториях Debian нет, поэтому источником установки служит репозиторий
вендора.

## Что делает

- Проверяет платформу (Debian) и обязательный `alloy_loki_url` до любых
  изменений.
- Ставит `ca-certificates` и `python3-apt`, скачивает ключ подписи Grafana
  в `/etc/apt/keyrings` и подключает репозиторий `apt.grafana.com` через
  `signed-by` (без устаревшего `apt-key`).
- Ставит пакет `alloy` и поставляемый им systemd-юнит.
- Создаёт `/var/log/journal` при отсутствии и каталог данных Alloy
  (`/var/lib/alloy/data`), где живут WAL, позиции файлов и состояние
  компонентов.
- Добавляет пользователя `alloy` в группы `adm` и `systemd-journal`, чтобы
  агент читал `/var/log` и journald.
- Пишет `/etc/default/alloy`: `CONFIG_FILE`, `CUSTOM_ARGS` с адресом
  прослушивания метрик, `--storage.path` и `--disable-reporting=true`.
- Пишет systemd drop-in `limits.conf` с `MemoryMax` (и опциональным
  `CPUQuota`).
- Рендерит `/etc/alloy/config.alloy` (формат River): источники
  `loki.source.journal` и `loki.source.file`, relabel unit из
  `__journal__systemd_unit`, дополнительные journald-задания из
  `alloy_extra_journal_jobs`, приёмник `loki.write` с WAL по умолчанию.
  Перед размещением файл проверяется `alloy validate`.
- Управляет сервисом `alloy` (устойчивое состояние `started`/`stopped`),
  рестарт и daemon-reload — только через handlers при изменениях.

## Требования

- Целевая ОС: Debian (`ansible_facts.os_family == "Debian"`).
- Права: `become: true` — роль ставит пакеты, пишет в `/etc` и управляет
  systemd.
- Сеть: доступ хоста к `apt.grafana.com` (для установки) и к Loki
  (для доставки логов).
- Доступный Loki push API endpoint в `alloy_loki_url`.

## Изменяемые ресурсы

- Packages: `ca-certificates`, `python3-apt`, `alloy`
- Files: `/etc/apt/keyrings/grafana.asc`, `grafana.list` (apt repo),
  `/var/log/journal`, `/var/lib/alloy/data`, `/etc/default/alloy`,
  `/etc/systemd/system/alloy.service.d/limits.conf`, `/etc/alloy/config.alloy`
- Services: `alloy`
- Users/groups: пользователь `alloy` получает группы `adm`,
  `systemd-journal`
- Firewall/API objects: none

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `alloy_loki_url` | string | yes | `null` | Loki push API endpoint; без него роль падает до изменений. |
| `alloy_repository_url` | string | no | `"https://apt.grafana.com"` | URL APT-репозитория Grafana. |
| `alloy_repository_suite` | string | no | `"stable"` | Suite репозитория. |
| `alloy_repository_component` | string | no | `"main"` | Компонент репозитория. |
| `alloy_repository_arch` | string | no | `"amd64"` | Закреплённая APT-архитектура. |
| `alloy_repository_key_url` | string | no | `"https://apt.grafana.com/gpg-full.key"` | URL ключа подписи. |
| `alloy_keyring_directory` | string | no | `"/etc/apt/keyrings"` | Каталог keyring. |
| `alloy_keyring_file` | string | no | `"grafana.asc"` | Имя файла ключа (общий с ролью promtail). |
| `alloy_prerequisite_packages` | list | no | `["ca-certificates", "python3-apt"]` | Пакеты до подключения репозитория. |
| `alloy_packages` | list | no | `["alloy"]` | Пакеты из репозитория Grafana. |
| `alloy_http_listen_address` | string | no | `"0.0.0.0"` | Адрес endpoint метрик. |
| `alloy_http_listen_port` | int | no | `9080` | Порт endpoint метрик. |
| `alloy_storage_path` | string | no | `"/var/lib/alloy/data"` | WAL, позиции, состояние компонентов. |
| `alloy_journal_path` | string | no | `"/var/log/journal"` | Каталог journald. |
| `alloy_journal_max_age` | string | no | `"12h"` | Глубина первого чтения журнала. |
| `alloy_varlog_path` | string | no | `"/var/log/*.log"` | Маска файлов источника varlogs. |
| `alloy_instance_label` | string | no | `{{ ansible_facts.nodename }}` | Значение метки `instance`. |
| `alloy_extra_journal_jobs` | list | no | `[]` | Дополнительные journald-задания; ключи: `name`, `keep_source_label`, `target_label`, опционально `job_label`, `keep_regex`, `path`, `max_age`. |
| `alloy_memory_max` | string | no | `"256M"` | systemd `MemoryMax`. |
| `alloy_cpu_quota` | string or null | no | `null` | systemd `CPUQuota`; null пропускает. |
| `alloy_service_user` | string | no | `"alloy"` | Сервисная учётная запись. |
| `alloy_user_groups` | list | no | `["adm", "systemd-journal"]` | Дополнительные группы. |
| `alloy_config_path` | string | no | `"/etc/alloy/config.alloy"` | Управляемый конфиг. |
| `alloy_env_path` | string | no | `"/etc/default/alloy"` | Environment-файл юнита. |
| `alloy_dropin_directory` | string | no | `"/etc/systemd/system/alloy.service.d"` | Каталог drop-in с лимитами. |
| `alloy_service_name` | string | no | `"alloy"` | Имя сервиса. |
| `alloy_service_state` | string | no | `"started"` | Устойчивое состояние: `started`/`stopped`. |
| `alloy_service_enabled` | bool | no | `true` | Автозапуск сервиса. |
| `alloy_debug_mode` | bool | no | `false` | Debug-вывод после изменений. |

## Использование

```yaml
---
- name: Install the logs agent
  hosts: monitored_hosts
  become: true
  roles:
    - role: alloy
      vars:
        alloy_loki_url: "http://loki.example.invalid:3100/loki/api/v1/push"
```

## Handlers

- `Reload systemd manager` — `daemon_reload` при изменении drop-in.
- `Restart Alloy` — рестарт сервиса при изменении env-файла, drop-in,
  конфигурации или членства в группах.

## Check mode и diff mode

Роль поддерживает запуск:

```bash
ansible-playbook playbook.yml --check --diff
```

Все файловые задачи показывают diff естественно. `apt`, `get_url` и
`systemd_service` корректно прогнозируют изменения в check mode.

## Зависимости

- None

## Примечания

- Alloy буферизует записи в WAL внутри `alloy_storage_path` и догоняет Loki
  после временной недоступности; лимит `MemoryMax` ограничивает только живой
  рабочий набор.
- Позиции чтения файлов и журнала хранятся в `alloy_storage_path` и не
  переносятся из Promtail: при замене агента журнал перечитывается на глубину
  `alloy_journal_max_age`, а текущие файлы `/var/log/*.log` отправляются
  повторно. Планируйте разовый дубль событий при миграции.
- `alloy_keyring_file` совпадает с файлом ключа роли `promtail`: обе роли
  идемпотентно управляют одним ключом и одним apt-репозиторием.
- Секреты роль не использует; `vars_files` с `VARS/secrets.yml` в playbook
  для неё не обязателен.
