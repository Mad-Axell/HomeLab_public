# prometheus_query

Устанавливает nginx на выделенном Debian-хосте Prometheus. Отключает сайт
приветствия пакета и настраивает один слушатель. Указанные клиенты могут
выполнять запросы PromQL и читать метки, ряды, метаданные и версию Prometheus.
Proxy отправляет запросы в уже запущенный Prometheus на loopback того же порта.
Административные маршруты и остальные пути закрыты.

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `prometheus_query_address` | `null` | Локальный IPv4 внешнего слушателя |
| `prometheus_query_port` | `9090` | TCP-порт слушателя и upstream на loopback |
| `prometheus_query_clients` | `[]` | Обязательный список IPv4 источников |
| `prometheus_query_debug_mode` | `false` | Сводка изменений с тегом `debug` |

```yaml
roles:
  - role: prometheus_query
    prometheus_query_address: "192.0.2.10"
    prometheus_query_clients: ["192.0.2.20"]
```

Сайт находится в `/etc/nginx/conf.d/prometheus-query.conf`. При изменении
handler проверяет `nginx -t`, затем выполняет reload. При первой установке
check mode прогнозирует установку пакета. Сайт проверяется после установки nginx.
