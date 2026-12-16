# cifs_storage_mount

Устанавливает клиент CIFS для Debian и монтирует одну зашифрованную
шару SMB 3.1.1. Сохраняет учётные данные в файле с доступом только
для root и добавляет монтирование в `/etc/fstab`. Существующий каталог
без монтирования должен быть пуст. Роль останавливается, если активное
монтирование или запись в fstab использует другой источник или файловую
систему. После монтирования роль проверяет фактические параметры и
существующую метку носителя. Требуются root, ядро с CIFS на Debian или
совместимой системе и коллекция `ansible.posix`. Скрипт проверяет
поколение монтирования, владельца и метку по файловым дескрипторам.

На Proxmox можно задать VMID гостя, чтобы привязать его юнит systemd к
монтированию и проверять носитель перед запуском. Для доступной на
запись шары проверка пишет пробный файл в `.homelab-health`, вызывает
fsync, сверяет содержимое и удаляет файл. При потере монтирования
связь юнитов останавливает гостя. Отказ ввода и вывода при активном
монтировании обслуживает механизм жизненного цикла приложения.

Точка входа `install_probe` устанавливает тот же скрипт по пути
`cifs_storage_mount_guard_path` внутри гостя, куда передан bind.
Меняется только файл скрипта проверки.

| Вход | Тип и значение по умолчанию | Назначение |
|---|---|---|
| `cifs_storage_mount_source` | строка, обязательно | UNC в формате `//server/share` |
| `cifs_storage_mount_path` | строка, обязательно | Абсолютный путь монтирования |
| `cifs_storage_mount_username` | строка, обязательно | Учётная запись SMB |
| `cifs_storage_mount_credentials_path` | строка, обязательно | Абсолютный путь к файлу учётных данных для root в существующем каталоге |
| `cifs_storage_mount_marker` | строка, обязательно | Ожидаемое содержимое `.homelab-storage-id` |
| `cifs_storage_mount_uid` | целое число, 0 | UID файлов на клиенте |
| `cifs_storage_mount_gid` | целое число, 0 | GID файлов на клиенте |
| `cifs_storage_mount_read_only` | логическое, true | Монтировать шару только для чтения |
| `cifs_storage_mount_debug_mode` | логическое, false | Сообщать об изменениях, тег `debug` |
| `cifs_storage_mount_guest_vmid` | целое число или null, null | Связать монтирование на хосте и проверку перед запуском с одним гостем Proxmox |
| `cifs_storage_mount_guard_path` | строка | Путь скрипта проверки, по умолчанию `/usr/local/sbin/cifs-backing-probe-<VMID>` |
| `cifs_storage_mount_probe_args` | список строк | Внутренние аргументы из источника, пути, метки и числовых UID/GID |
| `vault_cifs_storage_mount_password` | секретная строка, обязательно | Пароль передаёт вызывающий playbook |

```yaml
- hosts: storage_clients
  become: true
  vars:
    vault_cifs_storage_mount_password: "{{ archive_smb_password }}"
  roles:
    - role: cifs_storage_mount
      vars:
        cifs_storage_mount_source: "//nas.example.org/archive"
        cifs_storage_mount_path: "/mnt/archive"
        cifs_storage_mount_username: "archive-reader"
        cifs_storage_mount_credentials_path: "/etc/archive-smb.credentials"
        cifs_storage_mount_marker: "{{ archive_storage_id }}"
```

В режиме check показываются планируемые изменения пакетов, целевого
каталога, файла учётных данных, fstab и файлов проверки Proxmox.
Для просмотра изменений переопределения systemd требуется существующий
каталог. Проверки носителя и ввода-вывода выполняются при реальном
прогоне. Содержимое файла учётных данных скрыто из diff.
