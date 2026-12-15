# Роль step_ca

Устанавливает step-ca (smallstep) из закреплённых `.deb` GitHub-релизов и
выполняет первичную инициализацию CA с ACME-провижионером.

## Что делает

- Скачивает `step-cli` и `step-ca` `.deb` из GitHub releases (пины в defaults)
  и ставит через `apt`.
- Создаёт системного пользователя `{{ step_ca_user }}` и каталог состояния
  `{{ step_ca_state_dir }}` (deb содержит только бинарник, без пользователя
  и unit-файла).
- Пишет файл пароля CA-ключей `{{ step_ca_state_dir }}/password.txt` (0600,
  владелец `{{ step_ca_user }}`) — он нужен `step ca init` и каждому старту
  сервиса (unit читает его для расшифровки CA-ключей).
- Выполняет `step ca init --acme` от имени `{{ step_ca_user }}` один раз: создаёт root+intermediate ключи,
  `config/ca.json`, JWK-провижионер `{{ step_ca_provisioner_name }}` и
  ACME-провижионер `{{ step_ca_acme_provisioner_name }}`.
- Устанавливает `/etc/systemd/system/step-ca.service` (с `CAP_NET_BIND_SERVICE`
  для :443 под непривилегированным пользователем), включает и запускает его,
  проверяет ответ ACME directory.

## Требования

- Debian-подобная цель с systemd; egress до github.com /
  objects.githubusercontent.com.
- `vault_step_ca_password` — секрет пароля CA-ключей (playbook подключает
  файл секретов; в defaults его нет).

## Изменяемые ресурсы

- `/tmp/step-{cli,ca}_*-1_amd64.deb` — скачанные пакеты.
- `{{ step_ca_state_dir }}` (`/etc/step-ca`): `password.txt`, `config/ca.json`,
  `secrets/`, `certs/`, `db/` — вся ключевая материя CA.
- systemd: `/etc/systemd/system/step-ca.service` enabled+started;
  пользователь/группа `{{ step_ca_user }}`.

## Переменные

См. `defaults/main.yml` — все прокомментированы. Ключевые:
`step_ca_version` / `step_ca_step_cli_version` (пины версий),
`step_ca_dns_name` (обязательная, DNS-имя CA), `step_ca_listen_port`,
`step_ca_name`, `step_ca_provisioner_name`, `step_ca_acme_provisioner_name`,
`step_ca_state_dir`, `step_ca_debug_mode`.
- Ограничения времени жизни сертификатов в `ca.json`: `step_ca_claims_min`
  (`5m`), `step_ca_claims_default` (`720h`), `step_ca_claims_max` (`2160h`) —
  дефолт step-ca 24h слишком короток для сервисных leaf.

Секретные входы (обязательные): `vault_step_ca_password`.

## Пример

```yaml
- hosts: ca
  roles:
    - role: step_ca
      vars:
        step_ca_dns_name: "ca.dragons-nest.home.arpa"
```

## Ограничения

- `step ca init` одноразовый: при существующем `config/ca.json` пропускается
  (реинициализация = ручная процедура смены CA).
- Смена `vault_step_ca_password` после init не перешифровывает CA-ключи —
  рассматривать как разрушительную операцию вне роли.
- `--check --diff`: dpkg/stat проверки честны, uri-верификация и init
  пропускаются check-mode согласно поведению модулей.
