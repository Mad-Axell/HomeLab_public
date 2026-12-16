# vpn_adguard

Optional TCP destinations for the gateway itself can use the uplink.
Для собственных TCP-соединений шлюза через uplink можно задать точные назначения.

## Русский

Роль устанавливает официальный клиент AdGuard VPN CLI в Debian-контейнер,
настраивает его для работы без оператора в режиме TUN и готовит контейнер к роли
исходящего шлюза: загружает фильтр OUTPUT/FORWARD и NAT nftables перед включением IPv4-пересылки.
Запуск туннеля зависит от работающего фильтра. По желанию
разворачивает systemd-таймер watchdog, рестартирующий туннель при зависании
клиента. Вход в аккаунт AdGuard роль не выполняет: он делается один раз вручную.

Полная документация: [README_RUS.md](README_RUS.md)

## English

The role installs the official AdGuard VPN CLI client into a Debian container,
configures it for unattended operation in TUN mode and prepares the container to
act as an egress gateway: it loads an nftables OUTPUT/FORWARD filter and NAT before enabling
IPv4 forwarding. Tunnel startup depends on the active filter. Optionally it deploys a systemd timer watchdog that restarts the tunnel
when the client wedges. The role does not log in to an AdGuard account: that is
a one-time manual step.

Full documentation: [README_ENG.md](README_ENG.md)

При динамическом выборе серверов транспорт провайдера через uplink ограничен TCP/UDP 443 к публичным IPv4-адресам.

Dynamic provider transport on the uplink permits TCP/UDP 443 to public IPv4 destinations.

Для действующего шлюза тег `vpn_gateway_ruleset` проверяет и перечитывает только nftables-фильтр.
On an existing gateway, the `vpn_gateway_ruleset` tag validates and reloads only the nftables ruleset.
