# frigate

Роль создаёт Docker Compose-проект Frigate и управляет запуском через `frigate.service`.

## Что делает

- Создаёт проект, защищённый `config/config.yml`, скрипт проверки и службу systemd.
- Перед запуском Docker проверяет в LXC отдельный mount, корень файловой системы, тип, источник и режим записи. Медиа передаются через bind с `create_host_path: false`.
- Перед запуском штатного `/init` повторяет проверку уже внутри Docker. На проверенном mount выполняет пятисекундную пробу записи, `fsync`, чтения и удаления служебного файла. Для пробы используется каталог `.homelab-health`.
- Запускает проект по загрузке systemd и при перезапуске Docker. Политика Docker для Frigate — `restart: "no"`. Изменения конфигурации применяет handler службы.

## Требования

- Docker Compose v2, systemd и Python 3 в LXC. Образу Frigate нужны Python 3 в `PATH` и указанная штатная точка входа. Пример рассчитан на стандартный профиль образа с пустым `CMD`.
- Хранилище монтируется снаружи LXC. Перед запуском оно должно быть доступно для чтения и записи.
- `become: true` для управляемых каталогов.
- Секрет `vault_frigate_config` из подключённого playbook файла `VARS/secrets.yml`.

## Изменяемые ресурсы

- Packages: none.
- Файлы: Compose-проект, проверка и конфигурация под `frigate_project_directory`, unit `/etc/systemd/system/frigate.service`. На проверенном хранилище используется `.homelab-health`.
- Службы: `frigate.service` и контейнер Frigate.
- Users/groups: none.
- Firewall/API objects: опубликованные контейнером порты.

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `frigate_debug_mode` | boolean | no | `false` | Показывает факт изменения. |
| `frigate_project_directory` | string | no | `"/opt/frigate"` | Каталог Compose-проекта. |
| `frigate_media_directory` | string | no | `"/mnt/frigate"` | Существующая точка монтирования медиа в LXC. |
| `frigate_media_mount` | mapping | yes | `null` | Ожидаемые `fstype`, точный `source` и необязательный `root` по mountinfo для отдельного подкаталога (по умолчанию `/`). |
| `frigate_image` | string | no | stable image | Образ Frigate. |
| `frigate_image_entrypoint` | string | no | `"/init"` | Штатная точка входа образа. |
| `frigate_container_name` | string | no | `"frigate"` | Имя контейнера. |
| `frigate_shm_size` | string | no | `"1gb"` | Размер shared memory. |
| `frigate_devices` | list | no | `[]` | Явно передаваемые устройства. |
| `frigate_ports` | list | no | стандартные порты | Публикуемые порты. |
| `frigate_extra_networks` | list | no | `[]` | Внешние Docker-сети (например `cam_streams` роли go2rtc), подключаемые как external. |
| `vault_frigate_config` | string | yes | - | Полное содержимое Frigate `config.yml` из Vault. |

## Использование

```yaml
---
- name: Deploy Frigate
  hosts: frigate
  become: true
  vars_files:
    - ../VARS/secrets.yml
  roles:
    - role: frigate
      vars:
        frigate_media_mount:
          fstype: cifs
          source: "//nas.example.test/recordings"
        frigate_devices: ["/dev/bus/usb:/dev/bus/usb"]
```

## Check mode и diff mode

Check mode показывает изменения файлов. Загрузка отсутствующего образа, проверка mount, запись пробы и запуск службы выполняются в обычном режиме, когда PVE уже передал mount гостю. Diff конфигурации приложения отключён.

При установке только проверки хранилища в существующем LXC
`--tags frigate --skip-tags frigate_app_config` сохраняет действующий
`config/config.yml`. На первом развёртывании используйте обычный прогон.

## Зависимости

- Docker Compose v2 и доступное хранилище. Раздел хранилища и отдельный runtime-контроллер описаны в проектном плане.
