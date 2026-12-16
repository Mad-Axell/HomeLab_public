# Роль base_trust_ca

Устанавливает PEM-сертификат внутреннего CA в
`/usr/local/share/ca-certificates/<base_trust_ca_name>.crt` и обновляет
системное хранилище доверия через `update-ca-certificates` (handler срабатывает
при изменении файла или отсутствии ссылки в хранилище).

Если предыдущий запуск записал сертификат, но не обновил хранилище, роль
восстанавливает ссылку хранилища через обработчик.

## Что делает

- Проверяет вход: Debian-семейство, непустой PEM с `BEGIN CERTIFICATE`.
- Пишет якорь доверия в `/usr/local/share/ca-certificates/`.
- При изменении файла или отсутствии ссылки вызывает `update-ca-certificates` через handler.

## Требования

- Debian-подобная цель.
- `base_trust_ca_cert` — PEM-содержимое корневого сертификата CA (публичный
  сертификат, не секрет; playbook забирает его с хоста CA).

## Изменяемые ресурсы

- `/usr/local/share/ca-certificates/<base_trust_ca_name>.crt`
- Агрегированное хранилище `/etc/ssl/certs/` (через `update-ca-certificates`).

## Переменные

| Переменная | Тип | Обязательная | Default | Описание |
| --- | --- | --- | --- | --- |
| `base_trust_ca_cert` | string | yes | `null` | PEM корневого сертификата CA. |
| `base_trust_ca_name` | string | no | `"internal-ca"` | Имя файла якоря без расширения. |
| `base_trust_ca_debug_mode` | boolean | no | `false` | Debug-сообщения об изменениях. |

## Пример

```yaml
- hosts: fleet
  pre_tasks:
    - name: Fetch the internal CA root
      ansible.builtin.slurp:
        path: "/etc/step-ca/certs/root_ca.crt"
      delegate_to: ca
      register: root_result
    - name: Expose the root to the role
      ansible.builtin.set_fact:
        base_trust_ca_cert: "{{ root_result.content | b64decode }}"
  roles:
    - role: base_trust_ca
      vars:
        base_trust_ca_name: "dragons-nest-internal-ca"
```

## Handlers

- `Update ca certificates` — `/usr/sbin/update-ca-certificates`.

## Ограничения

- Поддерживаются только Debian-подобные цели (магазин `update-ca-certificates`).
- Роль ставит один сертификат за прогон; удаление якоря не реализовано.
- Check mode поддерживается; handler в check не выполняется.
