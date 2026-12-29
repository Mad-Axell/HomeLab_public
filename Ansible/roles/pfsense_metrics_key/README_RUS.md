# pfsense_metrics_key

Для pfSense 2.9 с PHP, OpenSSH, одним владельцем UID 0 и существующим
каталогом /root/.ssh. Сборщик Linux требует root, Python 3 и OpenSSH.
Нужна коллекция community.crypto 3.2.0. Оба узла должны иметь проверенный
доступ Ansible и IPv4 в ansible_host.

| Вход | По умолчанию | Назначение |
|---|---|---|
| pfsense_metrics_key_collector | null | Обязательное имя сборщика в inventory |
| pfsense_metrics_key_state | present | absent отзывает только точное правило |
| pfsense_metrics_key_debug_mode | false | Показывать сводку изменений с тегом debug |

Ресурсы

- `/etc/service-metrics-pf_ed25519`, `/etc/service-metrics-pf_ed25519.pub`
- `/etc/service-metrics-pf_hosts`, `/usr/local/bin/service-metrics-pf`
- `/var/lib/service-metrics-pf.stop`
- pfSense `system/user`, `/root/.ssh/authorized_keys`, `/var/run/service-metrics-key.lock`

Роль создаёт на сборщике отдельный ключ Ed25519 без ротации. Закрытая
часть остаётся у root. Входящие секреты роли не требуются. Ключ хоста
берётся из доверенной административной сессии. На pfSense роль сохраняет
одну строку с restrict, адресом источника и фиксированной командой. Она
отклоняет запросы кроме metrics и возвращает только JSON dpinger и число
состояний PF. При различии сохранённого и действующего набора ключей
изменение запрещается. Отзыв сохраняет локальные файлы сборщика.

```yaml
- name: Provision the metrics key
  hosts: firewall
  become: true
  gather_facts: false
  roles:
    - role: pfsense_metrics_key
      vars:
        pfsense_metrics_key_collector: metrics_host
```

Сборщик вызывается от root как `/usr/local/bin/service-metrics-pf IPv4`.
При ошибке остаётся файл .stop и новых входов нет. Сначала проверить
доступ и ключи независимо, затем убрать только этот файл и выполнить одну
пробу. Таймер не устанавливается. Обработчиков нет. В check mode выполняется
проверка конфигурации с блокировкой, ключ не публикуется. Первый прогноз
без созданного ключа не проверяет совпадение его содержимого. Diff ключей
подавлен. Проверка реального SSH-сеанса выполняется отдельно.
