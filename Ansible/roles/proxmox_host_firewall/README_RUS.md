# proxmox_host_firewall

Роль формирует правила Datacenter и хоста для независимого Proxmox VE 9.
Поддерживается штатный классический механизм `pve-firewall`.

## Политика

- Формирует `local_network` как адрес самого хоста с маской `/32`. В `management` попадают только заданные административные адреса.
- Для администратора разрешает TCP 22 и 8006 и диагностический ICMP echo. Для контроллера создаёт отдельное разрешение TCP 22 и 8006.
- Для новых соединений использует точные TCP/UDP правила и завершающий запрет в обоих направлениях. Явный запрет ставится перед встроенными разрешениями Proxmox для консоли, SPICE и миграции.
- Перед применением компилирует оба файла штатным Perl-компилятором PVE во временном каталоге. Временные файлы удаляются.
- При заданном списке репозиториев запрашивает A через указанный IPv4 DNS, проверяет CNAME-цепочку и допускает только публичные IPv4 на настроенном порту. Служба периодически обновляет эти наборы под той же блокировкой, что и запись политики. При ошибке DNS действующий набор сохраняется, служба сообщает ошибку в journal.

## Требования

Отдельный узел Proxmox VE 9 с классическим `pve-firewall`, штатными Perl-модулями и правами администратора. Для применения нужен подтверждённый административный источник с независимым recovery. Правила DNS, NTP, хранилища, мониторинга и прочих нужных исходящих соединений должны входить в согласованный профиль.

Для профиля репозиториев нужны `/usr/bin/dig` из `bind9-dnsutils`, Python 3 и доступ к настроенному резолверу. Разрешение DNS выполняется на узле и в режиме проверки. Таймер `proxmox-firewall-repositories.timer` с интервалом 25 секунд управляет одноимённой службой. При применении устанавливаются их файлы и скрипт обновления. Обработчик перезагружает определения юнитов в systemd после изменения файлов.

Роль управляет `/etc/pve/firewall/cluster.fw` и `/etc/pve/nodes/<node>/host.fw`. Существующие файлы без маркера роли не перезаписываются. Первое включение Datacenter требует отдельного рассмотрения имеющихся файлов firewall гостей. Роль не редактирует vNIC, настройки сети и правила приложений.

## Переменные

| Переменная | Тип | Значение по умолчанию | Назначение |
|---|---|---|---|
| `proxmox_host_firewall_address` | string или null | `null` | Обязательный IPv4 узла |
| `proxmox_host_firewall_controller_address` | string или null | `null` | Обязательный IPv4 контроллера |
| `proxmox_host_firewall_admin_sources` | list[string] | `[]` | Подтверждённые IPv4, обязательны для применения |
| `proxmox_host_firewall_rules` | list[dict] | `[]` | `direction` IN/OUT, `address` IPv4, `protocol` tcp/udp, `port` integer. Дополнительные входящие правила не открывают зарезервированные порты управления |
| `proxmox_host_firewall_repositories` | list[dict] | `[]` | Разрешённые пары `fqdn` и `port` (80 или 443) |
| `proxmox_host_firewall_repository_resolver` | string или null | `null` | DNS IPv4 для профиля репозиториев |
| `proxmox_host_firewall_repository_refresh_path` | string | См. defaults | Путь скрипта обновления наборов |
| `proxmox_host_firewall_apply` | bool | `false` | Запись и активация в согласованное окно |
| `proxmox_host_firewall_debug_mode` | bool | `false` | Сообщения о проверке и применении, тег `debug` |
| `proxmox_host_firewall_ipv4_pattern`, `proxmox_host_firewall_marker` | string | См. defaults | Внутренние проверка формата адреса и маркер владения |

## Пример

```yaml
- hosts: hypervisors
  serial: 1
  gather_facts: true
  become: true
  roles:
    - role: proxmox_host_firewall
      vars:
        proxmox_host_firewall_address: "192.0.2.10"
        proxmox_host_firewall_controller_address: "192.0.2.13"
        proxmox_host_firewall_admin_sources: ["192.0.2.12"]
        proxmox_host_firewall_rules:
          - {direction: "OUT", address: "192.0.2.53", protocol: "udp", port: 53}
        proxmox_host_firewall_repository_resolver: "192.0.2.53"
        proxmox_host_firewall_repositories:
          - {fqdn: "deb.debian.org", port: 80}
```

По умолчанию выполняется только проверка, включая `--check`. Для просмотра diff штатных файлов в моделировании задайте `proxmox_host_firewall_apply: true` и полный профиль. Для реального запуска требуется отдельное окно с проверенным путём отката. Роль сохраняет существующие управляемые файлы перед изменением. Штатный сервис PVE подхватывает записанную конфигурацию. Роль не меняет его состояние.

Компиляция проверяет синтаксис, порядок запретов и привязку наборов репозиториев к точным портам. Чтение diff и компиляция в check mode не запускают таймер. Оба файла в pmxcfs записываются штатным средством PVE, предыдущие версии сохраняются в `/var/backups/proxmox-host-firewall`. Доступ с разрешённого и запрещённого источников, состояние сервиса и правила vNIC принимаются отдельно.
