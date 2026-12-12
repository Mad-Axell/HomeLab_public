# proxmox_lxc_firewall

Роль проверяет идентичность `net0` по inventory и компилирует кандидат штатным
классическим firewall Proxmox. Политика разрешает заданные TCP/UDP-потоки,
фильтрует исходные MAC и IPv4 и отклоняет новые соединения вне списка в обоих
направлениях. IPv6-потоки не разрешены.

## Требования

Proxmox VE 9 с классическим backend, один статический IPv4-интерфейс `net0` и
права root на узле. Для применения нужны действующий Datacenter firewall,
`firewall=1` у `net0` и проверенные правила в обе стороны. Роль предназначена
для обычных LXC, у которых нет транзитного трафика.

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `proxmox_lxc_firewall_vmid` | `null` | VMID контейнера. |
| `proxmox_lxc_firewall_cidr` | `null` | Точный IPv4 и префикс интерфейса. |
| `proxmox_lxc_firewall_mac` | `null` | MAC из inventory. |
| `proxmox_lxc_firewall_bridge` | `null` | Имя моста из inventory. |
| `proxmox_lxc_firewall_rules` | `[]` | Полный список `direction` (`IN`/`OUT`), `protocol` (`tcp`/`udp`), `peer` (IPv4 CIDR), `port` (целое число). |
| `proxmox_lxc_firewall_apply` | `false` | Разрешить запись файла гостя. |
| `proxmox_lxc_firewall_debug_mode` | `false` | Показать безопасный итог с тегом `debug`. |
| `proxmox_lxc_firewall_ipv4_pattern` | regexp | Внутренний шаблон проверки IPv4. |
| `proxmox_lxc_firewall_marker` | комментарий | Внутренний маркер принадлежности файла роли. |

Пример переменных для вызова роли на узле Proxmox:

```yaml
proxmox_lxc_firewall_vmid: 901
proxmox_lxc_firewall_cidr: "192.0.2.16/24"
proxmox_lxc_firewall_mac: "02:00:00:00:00:01"
proxmox_lxc_firewall_bridge: "vmbr0"
proxmox_lxc_firewall_rules:
  - {direction: "IN", protocol: "tcp", peer: "192.0.2.32/32", port: 443}
  - {direction: "OUT", protocol: "udp", peer: "192.0.2.53/32", port: 53}
```

Секреты, внешние роли, коллекции и handlers не нужны. При применении
штатным механизмом PVE перезаписывается только управляемый файл
`/etc/pve/firewall/<VMID>.fw`. Предыдущая версия сохраняется в
`/var/backups/proxmox-lxc-firewall`. Настройки интерфейса и UFW находятся
вне области роли.

В `--check --diff` компилятор использует временные файлы и тестовый
`firewall=1`. При `apply: true` Ansible моделирует запись при соблюдении
предусловий. Изоляцию и доступность после активации проверяют отдельно.
