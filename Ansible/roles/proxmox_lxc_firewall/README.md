# proxmox_lxc_firewall

Штатная политика firewall Proxmox для LXC с одним статическим IPv4-интерфейсом.

Native Proxmox firewall policy for an LXC with one static IPv4 interface.

Запись файла гостя использует штатный механизм PVE.
Поддерживаются TCP, UDP, ICMP echo и поэтапное ограничение локального трафика.

Guest files are published using the native PVE writer.
The role supports TCP, UDP, ICMP echo, and staged enforcement of local traffic.

- [Русская документация](README_RUS.md)
- [English documentation](README_ENG.md)
