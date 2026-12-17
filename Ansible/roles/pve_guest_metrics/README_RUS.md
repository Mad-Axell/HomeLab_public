# pve_guest_metrics

Считывает локальное состояние гостей Proxmox, расход памяти, ёмкость и
свободное место rootfs LXC. Публикует секунды CPU из cgroup v2 и лимит
в ядрах. Лимит равен меньшему из доступного числа ядер и квоты CPU.
При отсутствии данных cgroup метрики CPU пропускаются. Таймер systemd
запускает сбор раз в минуту. Только
указанные VMID публикуются атомарной заменой файла в каталоге textfile
действующего node_exporter. Сборщик добавляет время последней успешной
пробы. При ошибке предыдущий файл сохраняется. Потребитель проверяет
свежесть показаний.
Сборщик пишет изменения состояния, сброс uptime и события OOM для зарегистрированных LXC в journal под идентификатором `homelab-lxc-lifecycle`. Предыдущее состояние и позиция kernel journal хранятся в `/var/lib/pve-guest-metrics`.

## Требования

Запуск от root на Proxmox с Python 3, systemd и действующим каталогом
textfile node_exporter. Сборщик выполняет локальные команды чтения
`pvesh get` без отдельной авторизации API. Для CPU требуется cgroup v2
с группами гостей Proxmox в `/sys/fs/cgroup/lxc`.

| Параметр | По умолчанию | Назначение |
|---|---|---|
| `pve_guest_metrics_target` | `null` | Обязательная метка адреса сбора PVE |
| `pve_guest_metrics_guests` | `[]` | Список словарей `vmid` (целое), `kind` (`lxc` или `qemu`), `alias` и `lxc_target` (пустой для VM). Контейнеры из списка ожидаются работающими. |
| `pve_guest_metrics_textfile_dir` | `/var/lib/prometheus/node-exporter` | Действующий каталог textfile экспортера |
| `pve_guest_metrics_unit_files` | Служба и таймер | Внутренний список юнитов роли |
| `pve_guest_metrics_debug_mode` | `false` | Отчёт об изменениях по тегу `debug` |

```yaml
- role: pve_guest_metrics
  pve_guest_metrics_target: "192.0.2.10:9100"
  pve_guest_metrics_guests:
    - {vmid: 401, kind: "lxc", alias: "web", lxc_target: "192.0.2.41:9100"}
```

Управляет `/usr/local/bin/pve-guest-metrics`, `/etc/pve-guest-metrics.json`,
службой, таймером и файлом `pve-guests.prom`. Handler перечитывает юниты
systemd. Check/diff показывает изменения файлов. Таймер не запускается и
сборщик в режиме проверки не вызывает Proxmox.
