# zabbix_reader

Создаёт роль Zabbix типа User со списком разрешённых методов API, группу
пользователей с правами чтения указанных групп узлов и выделенного
пользователя. Требуются Zabbix 7, коллекция `community.zabbix` и настроенное
административное подключение `httpapi` с TLS. Группы узлов должны
существовать. Текущие пароли при повторном применении сохраняются.

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `zabbix_reader_username` | `null` | Обязательное имя учётной записи |
| `zabbix_reader_role_name` | `Monitoring API readers` | Выделенная роль и группа |
| `zabbix_reader_hostgroup_rights` | `[]` | Записи `host_group` и `permission: read-only` |
| `zabbix_reader_methods` | См. defaults | Точный список допустимых методов |
| `vault_zabbix_reader_password` | Внешний секрет | Пароль читателя |
| `zabbix_reader_debug_mode` | `false` | Сводка изменений с тегом `debug` |

```yaml
roles:
  - role: zabbix_reader
    vars:
      zabbix_reader_username: "monitoring-reader"
      zabbix_reader_hostgroup_rights:
        - {host_group: "Linux servers", permission: "read-only"}
```

Check mode проверяет входы. Коллекция не поддерживает Check mode для
создания роли, поэтому объекты API проверяются при применении.
Службы продолжают работу.
