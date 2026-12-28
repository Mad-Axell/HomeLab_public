# unifi_os_server

Устанавливает UniFi OS Server из локального кэша и задаёт порт веб-интерфейса.

Нужны Debian amd64, root, systemd, Podman с pasta и зависимости производителя, подготовленные заранее. Файл Linux x64 находится в /var/cache/ansible-artifacts/<sha256> на узле inventory с SSH-доступом, проверенным ключом ed25519 и стандартными переменными подключения ansible_user, ansible_password и ansible_python_interpreter. Отдельных секретов роли нет.
Только при отсутствии server.conf и службы uosserver передаёт файл через временный каталог Ansible в /var/tmp гостя. После проверки SHA256 и версии запускает штатный установщик в режиме pasta без запросов. Удаляет временные копии, оставляет исходный файл. При несовпадении признаков установки останавливается. Не обновляет существующий сервер.
Установщик управляет файлами /var/lib/uosserver, системным пользователем, Podman и службой. После сверки версии роль задаёт WEB_PORT в /var/lib/uosserver/server.conf и при изменении перезапускает uosserver.service обработчиком. flush_handlers также запускает другие ожидающие обработчики. Роль включает и запускает службу и ждёт заданный локальный порт TCP до 300 секунд. Затем проверяет состояние healthy по uosserver status с 30 повторами через 10 секунд. Вывод статуса скрыт. Проверка не подтверждает TLS и вход. Мастер первой настройки, облако, принятие устройств и сетевые правила вне роли.
Check/diff проверяет признаки установки и существующую службу, пропускает передачу, запуск установщика и ожидание. Вывод установки скрыт. Тег debug показывает только изменения. Diff для server.conf скрыт. Дополнительных коллекций нет.

## Переменные

| Вход | Тип | Default | Назначение |
|---|---|---|---|
| `unifi_os_server_node` | string | `null` | Узел inventory с проверенным кэшем |
| `unifi_os_server_checksum` | string | `null` | SHA256 производителя в нижнем регистре |
| `unifi_os_server_version` | string | `null` | Ожидаемая версия установщика |
| `unifi_os_server_ui_port` | integer | `11143` | Управляемый порт HTTPS от 1024 до 65535 |
| `unifi_os_server_debug_mode` | boolean | `false` | Сообщать об изменениях |

## Использование

```yaml
- hosts: controllers
  become: true
  roles:
    - role: unifi_os_server
      unifi_os_server_node: cache
      unifi_os_server_checksum: "{{ verified_release_sha256 }}"
      unifi_os_server_version: "6.0.24"
```
