# pfsense_tcp_path

Роль создаёт одно точечное разрешающее правило IPv4/TCP на входящем интерфейсе.
Проверяет адрес интерфейса и управляемое правило. Использует штатную
перезагрузку правил pfSense и откатывает добавление при ошибке. Нужен root в
pfSense и штатный PHP API. Дополнительные коллекции и handlers не нужны.

| Переменная | Тип | Назначение |
| --- | --- | --- |
| `pfsense_tcp_path_rule` | словарь | Обязательные `source`, `destination`, `port`, `interface`, `gateway` (адрес входящего интерфейса), `description`. |
| `pfsense_tcp_path_apply` | bool | По умолчанию `false`. Включает применение при реальном запуске. |
| `pfsense_tcp_path_debug_mode` | bool | По умолчанию `false`. Выводит краткий результат с тегом `debug`. |

Подключите роль с правами root на pfSense, например с
`pfsense_tcp_path_rule: {source: "192.0.2.2", destination: "198.51.100.3", port: 443, interface: "opt1", gateway: "192.0.2.1", description: "Admin proxy TCP path"}`.
Check mode показывает план даже с включённым применением. Diff не выводит
полную конфигурацию pfSense.
