# proxmox_lxc

Перед выбором образа роль проверяет параметр AppArmor в sysfs и отвергает `unconfined` в текущей конфигурации VMID и дополнительных строках, включая сохранённые секции. Исключения автоматически не выдаются. Действующий профиль PID 1 проверяется внутри гостя отдельно.

## Действия и ресурсы

Роль создаёт или обновляет один LXC через API Proxmox, настраивает
корневой том, net0, DNS, ресурсы, точки монтирования и автозапуск.
Для дополнительных строк в `/etc/pve/lxc/<vmid>.conf` используется
`lineinfile`. Если запуск разрешён, роль ожидает успешного старта с повторами.
По умолчанию существующий VMID обрабатывается через `state: present`,
`update: true`. В режиме `proxmox_lxc_create_only` требуется успешное
создание. При занятом VMID роль завершится до редактирования LXC-конфига
или запуска гостя. В check mode свободный VMID проверяет вызывающий сценарий.
Переустановка ОС, замена корневой ФС новым шаблоном, удаление гостя
и обновление пакетов внутри него в задачу роли не входят.

## Выбор шаблона

1. Для системного образа достаточно `proxmox_lxc_template_os: "debian"`.
   Из числовых выпусков каталога выбирается старший. Для фиксированной
   ветки добавьте `proxmox_lxc_template_os_version: "12"`. Версии с точкой
   указывайте строкой, например `"24.04"` для Ubuntu. Сохраняется прежняя
   форма `"debian-13"` без отдельной версии. В других разделах указывайте
   точное имя ОС. `null` и `"latest"` для ostemplate включают каталог.
   Явный том используется напрямую, кроме режима template_download=true.
   После успешного создания факт `proxmox_lxc_created_guest` на PVE
   содержит имя нового гостя, при повторе или проверке — null.
2. При каждом применении с автовыбором роль запускает `pveam update` на
   узле и требует подтверждения успеха. Из `pvesh get /nodes/<node>/aplinfo`
   выбираются раздел, ОС и архитектура. В разделе system подходит
   только пакет `<ветка>-standard`. Требуется одно семейство пакетов.
   Сравниваются числовые версии с точками и необязательной ревизией через
   дефис. Так `13.10-1` новее `13.9-2`. Предварительные версии исключены.
3. Для наибольшей версии нужна одна запись с именем архива и SHA-512.
   `pvesm path` определяет путь на заданном хранилище. Отсутствующий архив
   загружается модулем `community.proxmox.proxmox_template`. Существующий
   файл повторно не загружается. Для обоих случаев роль сверяет SHA-512
   с каталогом до передачи точного `storage:vztmpl/имя-файла` в API.
   Ошибка обновления, неоднозначность, отсутствие версии или неверная сумма
   останавливают запуск. Старые файлы не удаляются, подмены на предыдущую версию нет.
4. Для автономного создания укажите подготовленный `storage:vztmpl/имя-файла`
   и оставьте флаг загрузки выключенным. Каталог, скачивание и проверка
   суммы по каталогу пропускаются. Проверьте комплект отдельно.

## Требования и зависимости

Нужны узел PVE с правами управления LXC, доступ к API и хранилищу,
`community.proxmox`, `proxmoxer` и `requests` на контроллере.
Для автовыбора нужны `community.general.version_sort`, `pveam`, `pvesh`,
`pvesm`, доступный подписанный каталог и файловое хранилище с типом `vztmpl`.
При проверке сертификата контроллер должен доверять сертификату API.

Запускайте play только на владельце гостя. API-имя берётся из
`proxmox.api_node` узла или его inventory alias. Для гостя требуются
`ansible_host`, `proxmox.type: lxc`, `proxmox.node`, `proxmox.vmid` и
`network` с полями `interface`, `bridge`, `prefix`, `gateway`,
`dns_servers`, `search_domain`. Поля `firewall`, `mac` и `vlan_tag`
необязательны. Сеть читается из inventory гостя. Его настройки ресурсов,
описания, точек монтирования, дополнительных строк и выбора шаблона имеют
приоритет над одноимёнными значениями на управляющем узле.

## Переменные

| Переменная | Тип | Обязательна | По умолчанию | Назначение |
|---|---|---|---|---|
| `proxmox_lxc_target_host` | string | да | `null` | Имя целевого LXC в inventory |
| `proxmox_lxc_api_host` | string | нет | `ansible_host` | Адрес API на управляющем узле |
| `proxmox_lxc_api_user` | string | да | `null` | Учётная запись API из play |
| `proxmox_lxc_api_password` | string | да | `—` | Внешний пароль API |
| `proxmox_lxc_validate_certs` | boolean | нет | `false` | Проверять TLS-сертификат API PVE |
| `proxmox_lxc_timeout` | integer | нет | `60` | Секунды на операцию API |
| `proxmox_lxc_root_password` | string | нет | `—` | Необязательный пароль root при создании из play |
| `proxmox_lxc_pubkey` | string | нет | `null` | Открытый ключ при создании |
| `proxmox_lxc_start_after_create` | boolean | нет | `true` | Обеспечить запуск гостя после настройки |
| `proxmox_lxc_onboot` | boolean | нет | `true` | Автозапуск при загрузке PVE |
| `proxmox_lxc_create_only` | boolean | нет | `false` | Требовать создания на свободном VMID |
| `proxmox_lxc_start_retries` | integer | нет | `10` | Число повторов запуска во время регистрации гостя |
| `proxmox_lxc_start_delay` | integer | нет | `3` | Пауза между попытками запуска в секундах |
| `proxmox_lxc_template_download` | boolean | нет | `false` | Прежний флаг автовыбора даже при явном идентификаторе тома |
| `proxmox_lxc_template_os` | string | при автовыборе | `null` | Семейство ОС или прежняя точная ветка |
| `proxmox_lxc_template_os_version` | string/integer | нет | `null` | Фиксированный выпуск ОС. По умолчанию старший числовой |
| `proxmox_lxc_template_storage` | string | нет | `local` | Хранилище PVE для загрузки |
| `proxmox_lxc_template_section` | string | нет | `system` | Раздел каталога |
| `proxmox_lxc_template_arch` | string | нет | `amd64` | Точная архитектура из каталога |
| `proxmox_lxc_template_timeout` | integer | нет | `600` | Ожидание загрузки шаблона в секундах |
| `proxmox_lxc_ostemplate` | string | нет | `null` | latest либо явный идентификатор storage:vztmpl/архив |
| `proxmox_lxc_cores` | integer | нет | `1` | Число виртуальных ядер |
| `proxmox_lxc_cpus` | number | нет | `null` | Устаревший параметр CPU, оставьте null для сохранения веса CPU |
| `proxmox_lxc_cpuunits` | integer | нет | `1000` | Вес планировщика CPU |
| `proxmox_lxc_memory` | integer | нет | `512` | Память в МиБ |
| `proxmox_lxc_swap` | integer | нет | `512` | Подкачка в МиБ |
| `proxmox_lxc_disk_storage` | string | нет | `local-lvm` | Хранилище корневой ФС |
| `proxmox_lxc_disk_size` | integer | нет | `8` | Размер корневого диска в ГиБ |
| `proxmox_lxc_features` | list | нет | `[]` | Возможности контейнера для API |
| `proxmox_lxc_unprivileged` | boolean | нет | `true` | Непривилегированный контейнер |
| `proxmox_lxc_description` | string | нет | `Managed by Ansible` | Описание гостя в PVE |
| `proxmox_lxc_mount_volumes` | list | нет | `[]` | Полный набор точек монтирования под управлением API |
| `proxmox_lxc_extra_config_lines` | list | нет | `[]` | Дополнительные строки LXC с regexp, line и необязательным state |
| `proxmox_lxc_zfs_bind_guards` | list | нет | `[]` | Проверяемые ZFS bind mounts для записи с абсолютным `path`, `dataset` и ожидаемым числовым `guid` строкой |
| `proxmox_lxc_debug_mode` | boolean | нет | `false` | Включить безопасную сводку изменений |

Play передаёт внешние значения API и при необходимости начальный пароль
через переменные из файла секретов. Роль сама файл не загружает.
В `community.proxmox` 1.6.0 параметр `cpus` при создании может заменить
`cpuunits`, а при обновлении задаёт `cpulimit`. Для числа ядер используйте
`cores`, для веса планировщика — `cpuunits`.

## Пример

Ограничьте `hypervisors` владельцем `example-guest`. Профиль гостя
в inventory должен соответствовать указанным требованиям.

```yaml
---
- name: Provision a guest on its owning node
  hosts: hypervisors
  gather_facts: false
  become: true
  vars_files:
    - "../VARS/secrets.yml"
  roles:
    - role: proxmox_lxc
      vars:
        proxmox_lxc_target_host: "example-guest"
        proxmox_lxc_api_user: "{{ vault_proxmox_lxc_api_user }}"
        proxmox_lxc_api_password: "{{ vault_proxmox_lxc_api_password }}"
        proxmox_lxc_validate_certs: true
        proxmox_lxc_template_os: "debian"
```

## Проверка и диагностика

Для указанных ZFS bind mounts роль устанавливает на Proxmox отдельный скрипт
для VMID и подключает его как LXC pre-start hook. До запуска контейнера
проверяются смонтированный источник, GUID ZFS и доступ на запись. При смене
целевого датасета явно обновите ожидаемый GUID. Check mode показывает изменение
строки hook, если конфигурация контейнера уже существует.
После запуска непривилегированного LXC роль передаёт пустой каталог с владельцем
root корневому пользователю контейнера по фактической ID map. Права уже
сопоставленных владельцев сохраняются. При необходимости миграции роль
останавливается. Check mode пропускает этот шаг.

В `--check --diff` роль читает локальный снимок каталога без его обновления
и проверяет сумму уже существующего файла. Отсутствующий файл не скачивается.
Прогноз не доказывает свежесть каталога, доступность загрузки и создание гостя.
При пустом каталоге автовыбор завершается ошибкой. API-задачи без поддержки
check mode пропускаются. Секреты и результаты API закрыты для журнала и diff.
Тег `debug` управляет сводками вместе с `proxmox_lxc_debug_mode`.
При изменении переопределения юнита хоста обработчик перечитывает определения systemd.

## Управляемая смена монтирований существующего гостя

Точка входа `bind_transition` сверяет исходные датасеты и исполняемые
проверки `proxmox_lxc_mount_verifiers` на узле гостя
`proxmox_lxc_target_host`. Непустой список `proxmox_lxc_mount_verifiers`
подключает `ExecStartPre` к `pve-container@<VMID>.service` в пространстве
монтирования хоста Proxmox. В `proxmox_lxc_mount_verifier_units` можно
указать сервисы systemd, необходимые до запуска проверки. По умолчанию
список пуст. Кандидат строится из точных строк
`proxmox_lxc_bind_transition_remove` и `proxmox_lxc_bind_transition_add`,
с сохранением блоков снимков. Все эти списки по умолчанию пусты.
Реальное применение требует `proxmox_lxc_bind_transition_apply: true`,
по умолчанию задано false. Роль устанавливает проверку запуска, штатно
останавливает активного гостя, применяет конфигурацию и запускает его.
При ошибке нового запуска восстанавливаются предыдущая конфигурация и
переопределение юнита хоста.
Check mode показывает план без остановки гостя и записи конфигурации.
