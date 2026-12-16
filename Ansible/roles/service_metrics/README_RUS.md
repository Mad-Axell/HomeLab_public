# service_metrics

Публикует локальные измерения, функциональные проверки и состояние
монтирований атомарной заменой файла node_exporter. Таймер запускается
раз в минуту. Результат 1 означает успех, 0 — отказ, 2 — сочетание успешных
и неуспешных проб. Время последней проверки публикуется отдельно.

Требуются Linux, Python 3, systemd, действующий каталог textfile
node_exporter и команды из профиля. Служба работает от root для локальных
команд и проверки монтирований. Указывайте доверенные команды чтения.

| Вход | По умолчанию | Назначение |
|---|---|---|
| `service_metrics_profile` | `null` | Обязательный профиль приложения |
| `service_metrics_ca_source` | `null` | Публичный CA на контроллере, копируется в `/etc/service-metrics-ca.pem` |
| `service_metrics_textfile_directory` | `/var/lib/prometheus/node-exporter` | Действующий выходной каталог textfile |
| `service_metrics_units` | Служба и таймер | Внутренний список юнитов |
| `service_metrics_debug_mode` | `false` | Результат изменения по тегу `debug` |

Профиль задаёт `service` и списки `probes` или `mounts`. У пробы есть
`signal`, `argv`, необязательные `subject`, `environment` и список
регулярных выражений `expect`. Все выражения должны совпасть со stdout.
Для измерений используется `check: false`. Параметр `observations`
использует первую группу и необязательный множитель `factor`.
В `json_signals` допустим путь ключей `collection` и поле `field` каждого
именованного объекта. При заданном пороге `above` значение становится
проверкой. У монтирования задаются `path`, регулярное выражение для `source`,
`fstype` и `mode`. Для монтирований нужен `lxc_target`. Необязательный
профиль записи Frigate задаёт `root`, `cameras` и `maximum_age`.

```yaml
- role: service_metrics
  service_metrics_profile:
    service: "web"
    probes:
      - signal: "ready"
        argv: ["/usr/bin/curl", "--fail", "--silent", "http://127.0.0.1:8080/ready"]
```

Роль управляет сборщиком, профилем только для root, необязательным CA,
двумя юнитами и выходным файлом. Handler перечитывает юниты systemd.
Check mode показывает изменения файлов и не запускает пробы. Настройки
и ответы команд исключены из журнала Ansible.
