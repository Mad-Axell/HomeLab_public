# systemd_timesync

Задаёт единственный статический NTP-сервер для systemd-timesyncd.

Нужны root, systemd, установленный systemd-timesyncd и статическая сеть без NTP из DHCP.
Создаёт /etc/systemd/timesyncd.conf.d/90-ansible.conf без резервных серверов, включает службу, перезапускает её обработчиком при изменении и ждёт синхронизации до минуты. Обработчик срабатывает на flush_handlers, учитывайте другие уведомления в play.
В check/diff пропускает ожидание и запись при отсутствии каталога. Тег debug показывает только изменения. Секреты и коллекции не нужны.

## Переменные

| Вход | Тип | Default | Назначение |
|---|---|---|---|
| `systemd_timesync_server` | string | `null` | IPv4 сервера времени |
| `systemd_timesync_debug_mode` | boolean | `false` | Сообщать об изменениях |

## Использование

```yaml
- hosts: servers
  become: true
  roles:
    - role: systemd_timesync
      systemd_timesync_server: "192.0.2.1"
```
