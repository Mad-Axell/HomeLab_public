# vpn_adguard

Роль устанавливает официальный клиент AdGuard VPN CLI в Debian-контейнер,
приводит его конфигурацию к состоянию, пригодному для работы без оператора, и
готовит контейнер к роли исходящего шлюза для других хостов сети.

AdGuard VPN — исходящий (egress) туннель к серверам AdGuard. Роль не поднимает
VPN-сервер и не принимает входящие подключения удалённых клиентов: для удалённого
доступа в лабораторию нужен отдельный сервис.

## Что делает

- Проверяет, что целевая система — Debian и что в контейнере доступен
  `/dev/net/tun`; без этого устройства режим TUN не работает.
- Устанавливает `ca-certificates` и `curl`, а при включённом шлюзе ещё и
  `nftables`.
- Скачивает официальный скрипт установки в файл и запускает его неинтерактивно
  (`-a y`), вместо передачи `curl` напрямую в `sh`.
- Ставит клиент только когда он отсутствует либо когда задана
  `vpn_adguard_version` и установленная версия ей не соответствует.
- Применяет настройки клиента: режим работы, режим маршрутизации TUN,
  запрет на перезапись системного резолвера, DNS туннеля и отключение
  интерактивных подсказок.
- В режиме шлюза сохраняет выключенную IPv4-пересылку при загрузке. Отдельный
  сервис атомарно устанавливает фильтр OUTPUT/FORWARD и NAT туннеля, затем
  включает пересылку. Остановка туннеля сохраняет фильтр.
- Создаёт systemd-юнит, который поднимает туннель при загрузке и после
  подключения восстанавливает маршруты для подсетей, которые не должны уходить
  в туннель.
- При `vpn_adguard_watchdog_enabled` разворачивает watchdog: systemd-таймер
  с oneshot-сервисом и health-check скриптом, который рестартует сервис туннеля,
  когда клиент завис в цикле восстановления (юнит `oneshot` при этом остаётся
  `active`, и systemd сам отказ не видит). При выключенном watchdog убирает его
  скрипт и юниты.

## Ограничения

- Роль **не выполняет вход в аккаунт AdGuard**. Официальный клиент авторизуется
  интерактивно (ввод учётных данных или переход по ссылке в браузере), поэтому
  `adguardvpn-cli login` выполняется один раз вручную до первого запуска сервиса
  туннеля. Пока вход не выполнен, `connect` завершится ошибкой и юнит перейдёт в
  `failed`.
- Шлюзу нужны подтверждённые IPv4-пары. Между uplink и туннелем проходит
  только разрешённый TCP. Исходящий трафик ограничен заданными DNS и NTP,
  транспортом провайдера, адресами через туннель и ответами управления.
  Вышестоящий firewall и политика INPUT хоста сохраняются.
- Клиент хранит конфигурацию и сессию для пользователя, от имени которого он
  запущен. Роль работает и создаёт юнит от `root`, поэтому вход также нужно
  выполнять от `root`.

## Особенности туннеля, влияющие на вышестоящий роутер

Проверено на живой системе 2026-09-06 (AdGuard VPN CLI v1.7.12).

**ICMP через туннель не проходит.** Счётчики nftables на шлюзе: исходящих проб
28, ответов 0; TCP к тем же адресам при этом работает. Практическое следствие —
проверка состояния шлюза на вышестоящем роутере по ICMP **никогда** не пройдёт.
В pfSense у `dpinger` других методов нет, поэтому шлюзу нужен
`Disable Gateway Monitoring`, иначе он вечно `Offline`; а при
`Skip rules when gateway is down` роутер снимает правило policy routing целиком,
и вывод трафика перестаёт работать при полностью исправном туннеле. Отказ при
этом остаётся закрытым: если туннель упадёт, у контейнера исчезнет маршрут через
`tun0` и пакеты будут отброшены здесь.

**Туннель только IPv4.** `tun0` адреса IPv6 не получает. Если резолвер отдаёт
клиентам AAAA-записи, они пытаются IPv6, висят до таймаута и лишь потом
откатываются на IPv4: замер дал 4–15 с на `connect` вместо 0.08 с. Лечится не
здесь, а на резолвере — в AdGuard Home это `disable_ipv6`. Симптом легко принять
за медленный туннель, хотя туннель ни при чём.

## Требования

- Ansible: коллекция `ansible.posix` (модуль `sysctl`), зафиксирована в
  project-level `requirements.yml`.
- Целевая ОС: Debian.
- Права: `become: true`.
- Контейнер: в unprivileged LXC устройство `/dev/net/tun` должно быть проброшено
  с хоста, иначе роль остановится на `assert`.
- Сеть: доступ к `raw.githubusercontent.com` для загрузки скрипта установки и к
  серверам AdGuard для работы туннеля.

## Изменяемые ресурсы

- Packages: `ca-certificates`, `curl`; `nftables` при
  `vpn_adguard_gateway_enabled: true`.
- Files: `vpn_adguard_installer_path`; файлы, которые установщик вендора
  создаёт в `/opt/adguardvpn_cli` и симлинк в `/usr/local/bin`;
  `/etc/sysctl.d/99-vpn-adguard-forward.conf`;
  `/etc/nftables.d/vpn-adguard.nft`; управляемый блок в `/etc/nftables.conf`;
  `/etc/systemd/system/<vpn_adguard_service_name>.service`;
  при включённом watchdog — `vpn_adguard_watchdog_script_path` и юниты
  `/etc/systemd/system/<vpn_adguard_watchdog_unit_name>.service`/`.timer`.
- Services: `vpn-adguard-guard` при включённом шлюзе;
  `<vpn_adguard_service_name>`;
  `<vpn_adguard_watchdog_unit_name>.timer` при включённом watchdog.
- Users/groups: none
- Firewall/API objects: `inet vpn_adguard_guard` для OUTPUT/FORWARD и
  `ip vpn_adguard_nat` для маскарадинга туннеля.

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `vpn_adguard_installer_url` | string | no | официальный URL канала release | URL скрипта установки; сегмент пути выбирает канал. |
| `vpn_adguard_installer_path` | string | no | `"/usr/local/src/adguardvpn-cli-install.sh"` | Куда скачивается скрипт установки. |
| `vpn_adguard_install_parent_directory` | string | no | `"/opt"` | Каталог, передаваемый установщику через `-o`. |
| `vpn_adguard_version` | string or null | no | `null` | Фиксация версии через `-V`; `null` — последняя сборка канала. |
| `vpn_adguard_mode` | string | no | `"TUN"` | Режим клиента: `TUN` или `SOCKS`. |
| `vpn_adguard_tun_routing_mode` | string | no | `"AUTO"` | Режим маршрутизации TUN: `NONE`, `AUTO` или `SCRIPT`. |
| `vpn_adguard_dns_server` | string or null | yes при включённом шлюзе | `null` | DNS клиента и разрешённый IPv4-резолвер через uplink. |
| `vpn_adguard_change_system_dns` | string | no | `"off"` | Разрешить клиенту переписывать системный резолвер: `on` или `off`. |
| `vpn_adguard_show_hints` | string | no | `"off"` | Интерактивные подсказки клиента: `on` или `off`. |
| `vpn_adguard_location` | string or null | no | `null` | Локация для `connect -l`; `null` — быстрейшая или последняя. |
| `vpn_adguard_service_name` | string | no | `"adguardvpn-tunnel"` | Имя создаваемого systemd-юнита. |
| `vpn_adguard_service_state` | string | no | `"started"` | Устойчивое состояние сервиса: `started` или `stopped`. |
| `vpn_adguard_service_enabled` | boolean | no | `true` | Запускать сервис туннеля при загрузке. |
| `vpn_adguard_gateway_enabled` | boolean | no | `true` | Готовить контейнер к работе шлюзом. |
| `vpn_adguard_uplink_tcp` | list | no | `[]` | Точные пары IPv4 и TCP-порта `{address, port}` для соединений самого шлюза через uplink. |
| `vpn_adguard_gateway_policy` | mapping or null | yes при включённом шлюзе | `null` | Подтверждённые IPv4-пары и uplink. Формат описан ниже. |
| `vpn_adguard_lan_subnets` | list of strings | yes при включённом шлюзе | `[]` | Исходные CIDR, чей трафик маскарадится в туннель. Включайте сюда и транзитную подсеть до роутера, а не только клиентские сегменты — см. defaults. |
| `vpn_adguard_tunnel_interface` | string | no | `"tun0"` | Интерфейс туннеля, создаваемый клиентом. |
| `vpn_adguard_bypass_networks` | list of strings | no | `[]` | CIDR, выведенные из туннеля ради сохранения управляемости. |
| `vpn_adguard_bypass_gateway` | string or null | yes при непустом списке выше | `null` | Следующий узел для обходных маршрутов. |
| `vpn_adguard_watchdog_enabled` | boolean | no | `false` | Развернуть systemd-таймер watchdog, рестартирующий туннель при зависании клиента. |
| `vpn_adguard_watchdog_interval_sec` | integer | no | `120` | Секунды между проверками watchdog. |
| `vpn_adguard_watchdog_probe_url` | string | no | `"https://1.1.1.1/cdn-cgi/trace"` | URL пробы через `tun0`; должен быть IP-литералом, чтобы не зависеть от DNS. |
| `vpn_adguard_watchdog_probe_timeout_sec` | integer | no | `10` | Таймаут пробы в секундах. |
| `vpn_adguard_watchdog_fail_count` | integer | no | `2` | Подряд идущих провалов до рестарта туннеля. |
| `vpn_adguard_watchdog_max_restarts` | integer | no | `3` | Максимум рестартов внутри скользящего окна. |
| `vpn_adguard_watchdog_window_sec` | integer | no | `3600` | Скользящее окно бюджета рестартов в секундах. |
| `vpn_adguard_watchdog_script_path` | string | no | `"/usr/local/sbin/adguardvpn-watchdog.sh"` | Внутреннее. Путь health-check скрипта. |
| `vpn_adguard_watchdog_unit_name` | string | no | `"adguardvpn-watchdog"` | Внутреннее. Базовое имя юнитов watchdog. |
| `vpn_adguard_binary_path` | string | no | `"/opt/adguardvpn_cli/adguardvpn-cli"` | Внутреннее. Путь исполняемого файла клиента. |
| `vpn_adguard_ip_command` | string | no | `"/usr/sbin/ip"` | Внутреннее. Путь `ip` для обходных маршрутов в юните. |
| `vpn_adguard_nft_command` | string | no | `"/usr/sbin/nft"` | Внутреннее. Путь `nft` для валидации набора правил. |
| `vpn_adguard_sysctl_file` | string | no | `"/etc/sysctl.d/99-vpn-adguard-forward.conf"` | Внутреннее. Файл sysctl с выключенной пересылкой при загрузке. |
| `vpn_adguard_nftables_file` | string | no | `"/etc/nftables.d/vpn-adguard.nft"` | Внутреннее. Файл таблиц фильтрации и маскарадинга. |
| `vpn_adguard_nftables_table` | string | no | `"vpn_adguard_nat"` | Внутреннее. Имя таблицы nftables; шаблон и проверка обязаны использовать одно имя. |
| `vpn_adguard_guard_table` | string | no | `"vpn_adguard_guard"` | Внутреннее. Имя таблицы фильтрации. |
| `vpn_adguard_guard_service_name` | string | no | `"vpn-adguard-guard"` | Внутреннее. Сервис, управляющий пересылкой. |
| `vpn_adguard_ipv4_pattern` | string | no | шаблон IPv4 | Внутреннее. Проверка входов правил. |
| `vpn_adguard_nftables_main_config` | string | no | `"/etc/nftables.conf"` | Внутреннее. Основная конфигурация nftables. |
| `vpn_adguard_packages` | list of strings | no | `["ca-certificates", "curl"]` | Внутреннее. Пакеты для установщика. |
| `vpn_adguard_gateway_packages` | list of strings | no | `["nftables"]` | Внутреннее. Пакеты только для шлюза. |
| `vpn_adguard_debug_mode` | boolean | no | `false` | Включить debug-вывод после значимых изменений. |

Секретов роль не принимает: учётные данные AdGuard вводятся вручную при
`adguardvpn-cli login` и не хранятся в inventory.

## Параметры политики шлюза

Заполните следующие поля `vpn_adguard_gateway_policy`.

| Поле | Значение |
| --- | --- |
| `uplink` | Интерфейс, отличный от туннеля и loopback. |
| `ntp_server` | Один IPv4-адрес или `null`. |
| `transport_any_443` | Логическое значение. При `true` разрешает локальный TCP/UDP 443 к публичным IPv4-адресам через uplink, исключая частные и служебные сети — для провайдеров без стабильного списка endpoint. |
| `transport` | Список `{address, protocol, port}` точечных endpoint провайдера. Протокол `tcp` либо `udp`. Может быть пуст при `transport_any_443: true`. |
| `forward_sources` | Список IPv4/CIDR источников, которым разрешён форвардинг в туннель любым протоколом. Выбор назначений остаётся на вышестоящем маршрутизаторе. |
| `forward_tcp` | Список `{source, address, port}`. Источник задаётся IPv4-адресом или IPv4 CIDR. Точечная альтернатива `forward_sources`; списки дополняют друг друга, но хотя бы один непустой обязателен. |
| `tunnel_tcp_any_ports` | Список буквальных TCP-портов к любому назначению туннеля для локальных сокетов (например, `[80, 443]` для пакетов и HTTPS-пробы watchdog). |
| `tunnel_tcp` | Список локальных назначений `{address, port}` через туннель. Хотя бы один из `tunnel_tcp`/`tunnel_tcp_any_ports` непустой обязателен; при включённом watchdog покройте HTTPS-пробу. |
| `management_tcp` | Список пар для ответа `{address, port}`. Адрес принадлежит администратору, порт — локальному TCP-сервису. |

Назначения задаются IPv4-адресами, порты — целыми числами. Задайте IPv4
резолвера в `vpn_adguard_dns_server` для локального правила DNS.
До включения фильтра на новом шлюзе подготовьте пакеты и доступ к
установщику. Для смены выпуска на защищённом шлюзе нужен разрешённый
путь получения пакетов и дистрибутива.

## Использование

```yaml
---
- name: Run vpn_adguard
  hosts: vpn
  become: true
  roles:
    - role: vpn_adguard
      vars:
        vpn_adguard_gateway_policy: "{{ accepted_vpn_gateway_policy }}"
        vpn_adguard_lan_subnets:
          - "192.0.2.0/24"
        vpn_adguard_bypass_networks:
          - "198.51.100.0/24"
        vpn_adguard_bypass_gateway: "203.0.113.1"
        vpn_adguard_dns_server: "203.0.113.53"
        vpn_adguard_debug_mode: true
```

## Handlers

- `Restart AdGuard VPN tunnel` — пересоздаёт туннель после изменения юнита;
  пропускается, если `vpn_adguard_service_state` не равно `started`.

- `Reload AdGuard VPN gateway rules` перечитывает только две таблицы роли
  до запуска юнита туннеля.

## Tags

- `debug` — итоговая debug-задача; отключается через `--skip-tags debug`.

## Templates

- `vpn-adguard.nft.j2` атомарно заменяет таблицы фильтрации и NAT шлюза.
- `vpn-adguard-guard.service.j2` управляет загрузкой фильтра и IPv4-пересылкой.
- `adguardvpn-tunnel.service.j2` — юнит типа `oneshot` с `RemainAfterExit`,
  потому что `connect` уходит в фон и возвращает управление.
- `adguardvpn-watchdog.sh.j2` — health-check скрипт: туннель считается живым,
  только когда `adguardvpn-cli status` сообщает `Connected` **и** HTTPS-запрос
  через `tun0` проходит. По `vpn_adguard_watchdog_fail_count` подряд провалам
  рестартирует сервис, но не более `vpn_adguard_watchdog_max_restarts` раз за
  `vpn_adguard_watchdog_window_sec`; при исчерпании бюджета завершается с ошибкой
  и оставляет туннель как есть до вмешательства. Осознанная остановка сервиса
  (`is-active` = inactive) watchdog не отменяет.
- `adguardvpn-watchdog.service.j2` — oneshot-юнит, запускающий скрипт один раз
  за тик таймера.
- `adguardvpn-watchdog.timer.j2` — таймер с периодом
  `vpn_adguard_watchdog_interval_sec`; первая проверка через один интервал после
  загрузки.

## Check mode и diff mode

Для действующего шлюза с активной службой защиты используйте
`--tags vpn_gateway_ruleset`. Он проверяет и формирует набор правил
и перечитывает его при изменении. Режим поддерживает `--check --diff`.
Установка пакетов и управление туннелем в этот прогон не входят.

Новые systemd-юниты видны в diff. Состояние сервиса проверяется, когда его
юнит уже есть на диске. Прогон без изменений не проверяет прохождение
пакетов и порядок запуска в systemd.

Роль запускается так:

```bash
ansible-playbook playbook.yml --check --diff
```

Честные ограничения:

- Установка клиента и применение его настроек выполняются через
  `ansible.builtin.command`, поэтому в check mode они не запускаются. На хосте
  без установленного клиента check-прогон покажет только шаги с пакетами,
  файлами и сервисами.
- Задача применения настроек дополнительно ограничена условием
  `when: not ansible_check_mode`.
- Управление таймером watchdog пропускается в check mode: его юниты пишутся
  тем же прогоном, и при `--check` systemd ещё не знает о них; первый реальный
  прогон создаёт и запускает таймер.
- Факт изменения конфигурации определяется сравнением вывода
  `adguardvpn-cli config show` до и после применения. Если вендор добавит в этот
  вывод изменяющиеся поля, задача начнёт сообщать `changed` при каждом прогоне;
  проверяйте это при первом реальном запуске.
- Задачи с файлами, sysctl, шаблонами и сервисами полноценно поддерживают
  `--check --diff`.

## Зависимости

- Коллекция `ansible.posix` (модуль `ansible.posix.sysctl`); зафиксирована в
  project-level `requirements.yml`.

## Примечания

- Порядок первого запуска: прогнать роль, затем один раз выполнить
  `adguardvpn-cli login` внутри контейнера, затем
  `systemctl start <vpn_adguard_service_name>` либо повторить прогон роли.
- `vpn_adguard_change_system_dns` по умолчанию `off`, чтобы клиент не переписал
  `/etc/resolv.conf` контейнера и не увёл его с резолвера проекта.
- `vpn_adguard_bypass_networks` решает практическую проблему: при
  `vpn_adguard_tun_routing_mode: AUTO` клиент устанавливает маршруты туннеля, и
  ответы на входящие подключения из других подсетей могут уйти в туннель. Юнит
  после `connect` возвращает такие подсети на исходный шлюз. Всегда указывайте
  здесь сеть, из которой вы администрируете контейнер, кроме сети, к которой он
  подключён напрямую.
- Обновление клиента роль не выполняет автоматически: при отсутствии
  `vpn_adguard_version` установщик запускается только когда клиента нет. Чтобы
  обновиться, задайте новое значение `vpn_adguard_version` или выполните
  штатную команду обновления клиента.
- Установщик вендора отказывается ставить поверх работающего демона
  (`AdGuard VPN is running. Please, stop it before installing`), а таска
  управления сервисом идёт после установки, поэтому `-e
  vpn_adguard_service_state=stopped` обновлению не поможет. Перед обновлением
  через `vpn_adguard_version` сначала выполните
  `systemctl stop <vpn_adguard_service_name>` на целевом хосте, затем прогоните
  роль — сервисная таска в конце поднимет туннель уже на новой версии.
