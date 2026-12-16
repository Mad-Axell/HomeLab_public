# pfsense_dns_host_override

Добавляет одну IPv4-запись в штатный DNS Resolver pfSense и обновляет
Unbound. Применение сохраняет штатную ревизию конфигурации pfSense.
При сбое обновления новая запись удаляется и резолвер обновляется повторно.
Имя с другим адресом, дублирующая запись или совпадающий псевдоним требуют
отдельного разбора.

## Требования

pfSense с включённым Unbound, доступ root по проверенному SSH и штатный
интерпретатор PHP. Роль использует существующие функции настройки резолвера.

| Переменная | Тип | Значение / назначение |
| --- | --- | --- |
| `pfsense_dns_host_override_record` | словарь | Обязательные поля `host`, `domain`, `ip`; необязательное `descr`. |
| `pfsense_dns_host_override_php` | строка | `/usr/local/bin/php`. |
| `pfsense_dns_host_override_apply` | логический | `false`; разрешает изменить одну запись в реальном прогоне. |
| `pfsense_dns_host_override_debug_mode` | логический | `false`; показывает фактическое изменение, тег `debug`. |

Обычный запуск без флага применения и любой запуск с `--check`
выводят планируемую запись без изменения постоянной конфигурации.
`--diff` не выводит XML файрвола. Повторный запуск с тем же адресом
завершается без записи и обновления Unbound.

```yaml
roles:
  - role: pfsense_dns_host_override
    vars:
      pfsense_dns_host_override_record:
        host: "app"
        domain: "example.home.arpa"
        ip: "192.0.2.10"
        descr: "Application frontend"
```
