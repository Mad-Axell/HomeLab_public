# step_ca_issue

Выпускает серверный сертификат на хосте smallstep step-ca (роль `step_ca`)
через JWK-провижионер и складывает результат в
`/etc/step-ca/out/<service>/`: `<service>.crt`, `<service>.key` и
`root_ca.crt`. Оттуда сервисный playbook забирает материал через `slurp`.

## Действия

- Проверяет обязательные переменные (`assert` до первой изменяющей таски).
- Проверяет существующий сертификат: если он живёт дольше
  `step_ca_issue_renew_margin_seconds`, выпуск пропускается (идемпотентность).
- Создаёт каталог выдачи `/etc/step-ca/out/<service>/`.
- Выполняет `step ca certificate` через локальный API CA; `STEPPATH`
  указывает на состояние CA, поэтому `ca-url`, `root` и `fingerprint`
  берутся из `config/defaults.json`.
- Копирует `root_ca.crt` рядом с leaf — каталог выдачи самодостаточен.

## Требования

- Запуск на хосте CA (`hosts: ca` или `delegate_to: ca`): нужны
  `/usr/bin/step`, работающий `step-ca` и файл пароля провижионера.
- CA должен разрешать запрошенное `--not-after` (см. `step_ca_claims_max`
  в роли `step_ca`).

## Переменные

| Переменная | Тип | Обязателен | Default | Назначение |
|---|---|---|---|---|
| `step_ca_issue_service` | string или null | да | `null` | Короткое имя сервиса: каталог и имена файлов выдачи. |
| `step_ca_issue_common_name` | string или null | да | `null` | Common name сертификата (обычно DNS-имя сервиса). |
| `step_ca_issue_sans` | list | no | `[]` | Subject alternative names; каждая — повторный `--san`. |
| `step_ca_issue_out_dir` | string | no | `/etc/step-ca/out/<service>` | Каталог выдачи. |
| `step_ca_issue_not_after` | string | no | `"2160h"` | Время жизни сертификата (`--not-after`). |
| `step_ca_issue_renew_margin_seconds` | integer | no | `2592000` | Перевыпуск, если до истечения меньше этого запаса. |
| `step_ca_issue_provisioner` | string | no | `"admin"` | Имя JWK-провижионера. |
| `step_ca_issue_password_file` | string | no | `/etc/step-ca/password.txt` | Файл пароля провижионера на хосте CA. |
| `step_ca_issue_steppath` | string | no | `/etc/step-ca` | STEPPATH (config/defaults.json: ca-url/root/fingerprint). |
| `step_ca_issue_debug_mode` | boolean | no | `false` | Debug-вывод об изменениях. |

## Пример

```yaml
- name: Issue the PostgreSQL server certificate on the CA host
  ansible.builtin.include_role:
    name: "step_ca_issue"
  delegate_to: "ca"
  vars:
    step_ca_issue_service: "postgresql"
    step_ca_issue_common_name: "postgresql.svc.dragons-nest.home.arpa"
    step_ca_issue_sans:
      - "postgresql.svc.dragons-nest.home.arpa"
      - "172.25.40.151"
```

## Ограничения

- Ключ выпускается на хосте CA и хранится в каталоге выдачи; роль не
  транспортирует материал — это задача сервисного playbook.
- Check mode проверяет оставшийся срок существующего сертификата. Выпуск и
  копирование корня в ещё не созданный каталог пропускаются. При реальном
  прогоне роль восстанавливает недостающий ключ и перевыпускает сертификат
  при достижении порога продления.
