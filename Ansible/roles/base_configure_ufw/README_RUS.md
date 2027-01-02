# configure_ufw

Роль устанавливает, настраивает и включает UFW на Debian/Ubuntu. Перед включением она применяет заданные политики и явно переданный список правил.

## Что делает

- Устанавливает пакет `ufw`.
- Устанавливает политики по умолчанию и уровень журналирования.
- Применяет правила и включает UFW.

## Требования

- Debian или Ubuntu.
- `become: true`.
- Коллекция `community.general`, зафиксированная в project-level `requirements.yml`.

## Изменяемые ресурсы

- Packages: `ufw`.
- Files: файлы конфигурации UFW, управляемые модулем UFW.
- Services: UFW.
- Users/groups: none.
- Firewall/API objects: политики и правила UFW.

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `configure_ufw_debug_mode` | boolean | no | `false` | Показывает факт изменения конфигурации. |
| `configure_ufw_default_incoming_policy` | string | no | `"deny"` | Входящая политика по умолчанию. |
| `configure_ufw_default_outgoing_policy` | string | no | `"allow"` | Исходящая политика по умолчанию. |
| `configure_ufw_default_routed_policy` | string | no | `"deny"` | Политика для маршрутизируемого (транзитного) трафика; шлюзам нужны `configure_ufw_route_rules` для сохранения транзита. |
| `configure_ufw_route_rules` | list | no | `[]` | Правила транзита с `rule` и необязательными `interface_in`, `interface_out`, `from_ip`, `to_ip`, `port`, `proto`, `comment`, `delete`. Возвратный трафик уже принят conntrack в `ufw-before-forward`. |
| `configure_ufw_logging` | string | no | `"low"` | Уровень журналирования UFW. |
| `configure_ufw_rules` | list | yes | `null` | Правила с `rule`, `port`, `proto` и необязательными `direction` (in/out), `interface`, `from_ip`, `to_ip`, `comment`, `delete` (по умолчанию `false`). |

## Использование

```yaml
---
- name: Configure UFW
  hosts: debian
  become: true
  roles:
    - role: base_configure_ufw
      vars:
        configure_ufw_rules:
          - rule: "allow"
            port: "22"
            proto: "tcp"
            from_ip: "192.168.1.0/24"
            comment: "SSH from LAN"
```

Вызови `ansible.builtin.import_role` с `name: base_configure_ufw` и
`tasks_from: rules` для применения списка к уже установленному UFW.
`delete: true` удаляет совпадающее правило. Помести замещающие правила
выше в списке, чтобы сохранить разрешённый доступ.

## Check mode и diff mode

Пакет и правила поддерживают `--check --diff` в пределах возможностей модуля `community.general.ufw`. Включение файрвола меняет состояние хоста и должно запускаться с правилами, сохраняющими административный доступ.
Если UFW ещё отсутствует, проверочный режим показывает установку пакета. Политики, правила и включение выполняются после установки в реальном прогоне.

## Зависимости

- `community.general`

## Примечания

- `configure_ufw_rules` намеренно не имеет рабочего значения по умолчанию: роль прекращает работу до изменений, если правила не объявлены.

Для обычных правил направление по умолчанию `in`, назначение и интерфейс необязательны. Для транзитных правил `delete: true` удаляет точное правило. Не передавайте пустые адреса. Отсутствие записи в списке не удаляет её с хоста. Модуль UFW не даёт полного diff. Выполняйте запись последовательно.
