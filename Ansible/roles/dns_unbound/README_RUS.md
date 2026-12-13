# dns_unbound

Роль устанавливает Unbound, создает DNSSEC trust anchor, получает root hints и управляет локальным systemd-сервисом.

## Что делает

- Устанавливает `unbound` и `unbound-anchor`.
- Использует пакетную директиву trust anchor при её наличии. Проверяет, что она указывает на выбранный root key. При отсутствии пакетной конфигурации добавляет эту директиву в управляемый файл.
- Создаёт root key при его отсутствии. При включённом обновлении скачивает root hints. Иначе использует существующий непустой файл или встроенные hints Unbound.
- Проверяет управляемый фрагмент и полную конфигурацию Unbound. При ошибке полной проверки возвращает прежний фрагмент или удаляет впервые созданный. При успешной проверке изменения уведомляет handler активного сервиса.
- Если в параметрах службы Debian явно указан файл управляемого фрагмента, переключает службу на полную проверенную конфигурацию. Неизвестный путь требует отдельного решения.

## Требования

- Debian или Ubuntu.
- `become: true`. Доступ к URL root hints нужен при включённом обновлении.

## Изменяемые ресурсы

- Packages: `unbound`, `unbound-anchor`.
- Files: root key, root hints, `/etc/unbound/unbound.conf.d/10-server.conf` и его резервная копия при изменении.
- Files: `/etc/default/unbound` и его резервная копия при миграции пути конфигурации службы.
- Services: `unbound`.
- Users/groups: none.
- Firewall/API objects: none.

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `dns_unbound_debug_mode` | boolean | no | `false` | Показывает факт изменения. |
| `dns_unbound_service_name` | string | no | `"unbound"` | Имя сервиса. |
| `dns_unbound_service_state` | string | no | `"started"` | Устойчивое состояние сервиса. |
| `dns_unbound_service_enabled` | boolean | no | `true` | Включает сервис при загрузке. |
| `dns_unbound_listen_address` | string | no | `"127.0.0.1"` | Адрес слушателя. |
| `dns_unbound_listen_port` | integer | no | `5335` | Порт слушателя. |
| `dns_unbound_num_threads` | integer | no | `2` | Число рабочих потоков. |
| `dns_unbound_root_hints_url` | string | no | Internic URL | URL root hints. |
| `dns_unbound_refresh_root_hints` | boolean | no | `true` | Обновлять root hints по HTTPS в этом прогоне. |
| `dns_unbound_config_path` | string | no | путь Debian | Путь конфигурации. |
| `dns_unbound_main_config_path` | string | internal | `"/etc/unbound/unbound.conf"` | Полная конфигурация, которую проверяет и использует служба. |
| `dns_unbound_debian_defaults_path` | string | internal | `"/etc/default/unbound"` | Файл окружения службы Debian. |
| `dns_unbound_package_anchor_config_path` | string | internal | `"/etc/unbound/unbound.conf.d/root-auto-trust-anchor-file.conf"` | Файл директивы trust anchor, установленной пакетом. |
| `dns_unbound_root_key_path` | string | no | `"/var/lib/unbound/root.key"` | Путь trust anchor. При существующей пакетной директиве её путь должен совпадать с этой настройкой. |
| `dns_unbound_root_hints_path` | string | no | путь Debian | Путь root hints. |
| `dns_unbound_resolver_policy` | mapping | no | `{}` | Локальные зоны, диапазоны запрета DNS rebind и параметры кэша. |

В `dns_unbound_resolver_policy` можно задать `stub_zones` и `refused_zones` списками полных имён зон с завершающей точкой. Для непустого `stub_zones` обязателен `stub_address` с адресом authoritative resolver. Stub-зоны не кэшируются и не переключаются на публичную рекурсию при отказе. `private_addresses` задаёт список CIDR для защиты от DNS rebind. `ipv6` управляет IPv6-транспортом Unbound. `cache_min_ttl`, `cache_max_ttl` и `serve_expired_ttl` принимают целые секунды. Заданный `serve_expired_ttl` включает выдачу устаревших публичных ответов без сброса срока.

## Использование

```yaml
---
- name: Configure local recursive DNS
  hosts: dns
  become: true
  roles:
    - role: dns_unbound
      vars:
        dns_unbound_listen_port: 5335
```

## Check mode и diff mode

Создание trust anchor и скачивание root hints имеют ограничения check mode.
Полная проверка через `unbound-checkconf` выполняется при реальном прогоне после рендера.
На хосте без пакета check mode показывает фрагмент до появления пакетной директивы.
Diff файла окружения службы скрыт, поскольку рядом могут быть чувствительные параметры.

## Зависимости

- None
