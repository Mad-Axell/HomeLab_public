# appliance_web_ingress

Роль устанавливает выделенную таблицу nftables и запускает её через systemd.
Доступ открыт с указанного IPv4-адреса reverse proxy на заданный адрес
устройства. Loopback остаётся доступен для восстановления через консоль.
Остальные входящие пакеты к веб-порту блокируются. Роль управляет файлом
`/etc/appliance-web-ingress.nft`, unit и таблицей `inet appliance_web_ingress`.
Нужен Linux с systemd, установленный `/usr/sbin/nft` и административный доступ.
Дополнительные пакеты не устанавливаются.

| Переменная | Тип | Назначение |
| --- | --- | --- |
| `appliance_web_ingress_proxy` | строка | Обязательный точный IPv4-адрес reverse proxy. |
| `appliance_web_ingress_address` | строка | Обязательный точный IPv4-адрес устройства. |
| `appliance_web_ingress_port` | int | TCP-порт веб-интерфейса, по умолчанию 80. |
| `appliance_web_ingress_debug_mode` | bool | Вывод с тегом `debug`, по умолчанию false. |

Подключите роль с административными правами, например с
`appliance_web_ingress_proxy: "192.0.2.2"` и
`appliance_web_ingress_address: "198.51.100.3"`.
Handler атомарно заменяет таблицу после проверки синтаксиса.
Check mode показывает изменения файлов и пропускает проверку действующих правил.
