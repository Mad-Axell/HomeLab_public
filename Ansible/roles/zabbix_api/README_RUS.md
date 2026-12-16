# zabbix_api

Добавляет HTTPS-сайт к уже работающему nginx Zabbix на Debian. Только
указанные IPv4 допускаются к POST `/api_jsonrpc.php`. Запросы передаются
в существующий локальный Zabbix для проверки собственных учётных данных.
Остальные сетевые пути возвращают HTTP 404. При изменении сайта или
TLS-комплекта handler проверяет конфигурацию nginx и выполняет reload.

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `zabbix_api_address` | `null` | Обязательный IPv4 слушателя |
| `zabbix_api_port` | `80` | Общий порт HTTPS на сетевом IP и локального HTTP |
| `zabbix_api_clients` | `[]` | Обязательный список IPv4 источников |
| `zabbix_api_certificate` | `null` | Обязательная PEM-цепочка |
| `vault_zabbix_api_tls_key` | внешний секрет | Закрытый ключ сертификата |
| `zabbix_api_debug_mode` | `false` | Сводка изменений с тегом `debug` |

```yaml
roles:
  - role: zabbix_api
    vars:
      zabbix_api_address: "192.0.2.10"
      zabbix_api_clients: ["192.0.2.20"]
      zabbix_api_certificate: "{{ issued_certificate }}"
```

TLS-комплект в `/etc/nginx/zabbix-api.crt` и `/etc/nginx/zabbix-api.key`.
Настройки в `/etc/nginx/conf.d/zabbix-api.conf`. Check mode прогнозирует
копирование, diff ключа и сертификата скрывается.
