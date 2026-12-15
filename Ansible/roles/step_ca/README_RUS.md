# step_ca

## Что делает

Устанавливает закреплённые версии Smallstep и импортирует подписанный
промежуточный CA. Проверяет комплект на Ansible-контроллере до изменения
целевого хоста. Закрытый ключ офлайн-корня остаётся вне комплекта и хоста
службы. При обнаружении старого корневого ключа роль останавливается.
Роль запускает step-ca, задаёт точный список SAN и проверяет HTTPS через
сверенный корень. ACME можно включить для HTTP-01.

## Требования

Debian amd64 с systemd. На контроллере нужны Python и OpenSSL.
Сначала проведите офлайн-церемонию и независимо сверьте SHA-256 отпечаток
корня. Закрытый абсолютный каталог на Ansible-контроллере содержит
следующие обычные файлы:

| Файл | Содержимое |
| --- | --- |
| `root_ca.crt` | Один публичный сертификат офлайн-корня в PEM |
| `intermediate_ca.crt` | Один сертификат intermediate, подписанный этим корнем |
| `intermediate_ca_key` | Соответствующий зашифрованный закрытый ключ PKCS#8 |
| `provisioner.jwk` | Публичный JWK для локального выпуска |
| `provisioner.jwe` | Зашифрованный ключ провижионера в компактном JWE или штатном плоском JSON Smallstep |

Intermediate и JWE используют переданный `vault_step_ca_password`
для совместимости с локальным выпуском. Комплект и пароли поступают
из внешних источников.

## Изменяемые ресурсы

Пакеты `step-cli` и `step-ca`, системный пользователь и группа, каталог
состояния CA и `/etc/systemd/system/step-ca.service`. Handler
перезапускает step-ca при изменении конфигурации или импортированного
материала. Роль включает сервис и проверяет HTTPS.

## Переменные

| Вход | По умолчанию | Назначение |
| --- | --- | --- |
| `step_ca_version`, `step_ca_step_cli_version` | `0.30.2`, `0.31.0` | Закреплённые версии CA и CLI |
| `step_ca_deb_url`, `step_ca_step_cli_deb_url` | GitHub releases | Debian-пакеты CA и CLI |
| `step_ca_deb_sha256`, `step_ca_step_cli_deb_sha256` | SHA-256 закреплённых пакетов | Обновляйте соответствующую сумму при смене пакета |
| `step_ca_deb_cache_dir` | `/var/cache/step-ca` | Каталог root для проверенных пакетов |
| `step_ca_dns_name` | Обязателен | Имя службы и TLS-идентичность |
| `step_ca_listen_port` | `443` | Порт HTTPS |
| `step_ca_bundle_dir` | Обязателен | Закрытый абсолютный путь на контроллере |
| `step_ca_root_sha256` | Обязателен | Независимо сверенный SHA-256 корня, 64 шестнадцатеричных символа |
| `step_ca_allowed_dns_names`, `step_ca_allowed_ip_addresses` | `[]`, `[]` | Дополнительные точные DNS-имена и IP-адреса для выдачи |
| `step_ca_provisioner_name` | `admin` | Имя JWK-провижионера |
| `step_ca_acme_enabled`, `step_ca_acme_provisioner_name` | `false`, `acme` | Включение и имя HTTP-01 провижионера |
| `step_ca_state_dir` | `/etc/step-ca` | Конфигурация, сертификаты и база |
| `step_ca_user`, `step_ca_group` | `step-ca` | Системный пользователь и группа |
| `step_ca_password_file_mode` | `0600` | Права локального файла пароля |
| `step_ca_claims_min`, `step_ca_claims_default`, `step_ca_claims_max` | `5m`, `168h`, `168h` | Сроки конечных сертификатов |
| `step_ca_debug_mode` | `false` | Безопасная сводка с тегом `debug` |
| `vault_step_ca_password` | Обязательный секрет | Расшифровывает ключ intermediate и JWE локального провижионера |

## Использование

```yaml
roles:
  - role: step_ca
    vars:
      step_ca_dns_name: "ca.example.test"
      step_ca_bundle_dir: "{{ ca_bundle_path }}"
      step_ca_root_sha256: "{{ ca_root_pin }}"
      step_ca_allowed_dns_names:
        - "database.example.test"
```

Передайте `ca_bundle_path`, `ca_root_pin` и `vault_step_ca_password` в playbook.

## Check mode и diff mode

Если на новом хосте ещё нужно создать группу или учётную запись CA, check mode
пропускает операции с владельцами, которые зависят от этих учётных данных.
Handler перезапуска службы в check mode не запускается.

Проверки комплекта выполняются и в check mode. Установка пакетов, импорт
материала и HTTPS-проба выполняются в обычном режиме. Diff отключён
для импортируемых файлов и конфигурации с зашифрованным ключом.
