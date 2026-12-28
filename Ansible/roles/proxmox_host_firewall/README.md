# proxmox_host_firewall

## Русский

Проверяет и настраивает входящие и исходящие правила хоста для независимого Proxmox VE 9 с классическим firewall, включая обновляемые наборы адресов репозиториев.
Записывает файлы политики штатным механизмом PVE.
Поддерживает точечное применение одного правила TCP/8006 для HTTPS-прокси.
Полный профиль может разрешить веб-консоль с отдельного адреса восстановления.

[Документация](README_RUS.md)

## English

Validates and configures host ingress and egress for standalone Proxmox VE 9 using the classic firewall, including refreshed repository address sets.
Writes policy files using the native PVE writer.
Supports a targeted TCP/8006 rule for an HTTPS proxy.
The full profile can allow the web console from a separate recovery address.

[Documentation](README_ENG.md)
