# proxmox_recovery_access

## Что делает

Проверяет локальный маршрут и MAC по трём ответам ARP. Перед существующим IN DROP добавляет по одному входящему разрешению TCP на цель. Оба адреса имеют маску /32. Проверяет активный IPv4-фильтр. При ошибке публикации или проверки откатывает свои записи, если этому не мешает параллельное изменение. MAC сверяется до применения. Маршрутизация и фильтрация используют IP. Аутентификация приложений остаётся обязательной.

## Требования и зависимости

Запуск от root с точным именем узла в --limit. Нужны классический pve-firewall, Python 3, Perl PVE::Tools, iputils arping, iproute2 и iptables-save. Достаточно ansible.builtin. Имя узла совпадает с коротким hostname. Целям нужен ansible_host. Локальным гостям нужны proxmox.node, type (vm или lxc), vmid и статический net0 с фильтром на мосту источника. У VM используется ipconfig0. Секреты роли отсутствуют.

## Изменяемые ресурсы

Существующие host.fw и файлы фильтров гостей под управлением proxmox_host_firewall, proxmox_vm_enroll или proxmox_lxc_firewall. Копии в /var/backups/pve-recovery-*, блокировка в /run/lock. Обработчиков нет. Роль только добавляет разрешения. Полные генераторы должны учитывать их, отзыв доступа требует отдельной проверки.

## Переменные

| Вход | Тип | Default | Обязателен | Назначение |
|---|---|---|---|---|
| proxmox_recovery_access_binding | dict | null | да | IPv4 источника address и mac |
| proxmox_recovery_access_targets | list | null | да | Один псевдоним host и целочисленный port на политику |
| proxmox_recovery_access_debug_mode | bool | false | нет | Вывод изменений и пути к копии |

## Использование

Запуск с --limit hypervisor при соответствующих записях inventory и подтверждённом локальном источнике.

```yaml
- hosts: hypervisor
  gather_facts: false
  become: true
  roles:
    - role: proxmox_recovery_access
      vars:
        proxmox_recovery_access_binding:
          address: "192.0.2.35"
          mac: "02:00:00:00:00:35"
        proxmox_recovery_access_targets:
          - {host: hypervisor, port: 8006}
          - {host: automation, port: 22}
        proxmox_recovery_access_debug_mode: true
```

## Check mode и diff mode

Проверяются текущая компиляция, источник и позиция правила без публикации. При включённом debug --check --diff показывает добавления. Компиляция новых файлов и проверка действующих правил выполняются при применении. Тег debug отдельно не запускает настройку.
