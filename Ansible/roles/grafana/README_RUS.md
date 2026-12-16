# grafana

Роль устанавливает Grafana на Debian-хост из официального APT-репозитория
`apt.grafana.com`, пишет `/etc/grafana/grafana.ini` из шаблона (HTTP-порт,
domain/root_url, встроенный администратор, подключение к базе данных),
декларативно провизионирует источники данных и дашборды и ставит плагины
через `grafana-cli`. По умолчанию Grafana работает на внешнем PostgreSQL и
роль сама создаёт свою базу и роль в нём (`grafana_database_manage`);
встроенный sqlite3 выбирается через `grafana_database_type`. Пароли
приходят из внешних секретов по имени переменной; SSO через Keycloak -
осознанно следующий этап и в эту роль не входит.

APT проверяет репозиторий Grafana по отдельному ключу подписи. Пакет устанавливается без автоматического запуска до применения конфигурации роли.

При включении TLS передай закрытый ключ в `vault_grafana_tls_private_key`. Роль проверяет оба файла до перезапуска Grafana. На новом хосте check mode пропускает установку файлов, пока прогнозируется установка пакета.

## Что делает

- Проверяет платформу Debian, структуру входных списков, имена секретных
  переменных (`grafana_admin_password_var`, при postgres также
  `grafana_database_host` и `grafana_database_password_var`, а при
  `grafana_database_manage` ещё и `grafana_database_admin_password_var`)
  ранним `ansible.builtin.assert`, а затем отдельной проверкой убеждается,
  что названные секреты существуют - всё до любых изменений.
- Скачивает armored-ключ подписи в `/etc/apt/keyrings/grafana.asc` и
  подключает репозиторий
  `deb [arch=amd64 signed-by=...] https://apt.grafana.com stable main`.
- Устанавливает пакет `grafana` и, при `grafana_database_type: "postgres"`,
  пакеты из `grafana_database_packages` (`python3-psycopg2`), нужные модулям
  `community.postgresql` на целевом хосте.
- При `grafana_database_type: "postgres"` и `grafana_database_manage: true`
  создаёт роль PostgreSQL `grafana_database_user` (LOGIN, пароль из
  `grafana_database_password_var`) и базу `grafana_database_name` с
  владельцем `grafana_database_user`; подключение выполняется
  привилегированной учётной записью `grafana_database_admin_user`. Обе таски
  идут с `no_log: true`.
- Пишет `grafana.ini` из шаблона, включая секцию `[database]` при
  `grafana_database_type: "postgres"`. Файл содержит пароли, поэтому таска
  использует `no_log: true` и `diff: false`.
- Пишет `/etc/grafana/provisioning/datasources/datasources.yaml` из списка
  `grafana_datasources` и провайдер
  `/etc/grafana/provisioning/dashboards/dashboards.yaml`, указывающий на
  `grafana_dashboards_path`.
- Копирует JSON-файлы дашбордов из `grafana_dashboards` в
  `grafana_dashboards_path`; провайдер перечитывает каталог по интервалу, без
  перезапуска.
- Ставит плагины из `grafana_plugins` (по умолчанию
  `alexanderzobnin-zabbix-app`) через `grafana-cli plugins install`, но только
  отсутствующие в выводе `grafana-cli plugins ls` - поэтому установка
  идемпотентна.
- Управляет сервисом `grafana-server`; изменения конфигурации и установка
  плагинов перезапускают его через handler.

## Требования

- Debian (целевая платформа проекта - Debian 13, LXC); `become: true`.
- Исходящий HTTPS-доступ к `apt.grafana.com`.
- При `grafana_database_type: "postgres"`: доступный по сети PostgreSQL.
  При `grafana_database_manage: true` (по умолчанию) роль создаёт базу и
  роль сама от имени `grafana_database_admin_user`; при `false` ожидает их
  уже созданными (см. раздел "Примечания").
- Секреты из `VARS/secrets.yml`, названные в `grafana_admin_password_var` и
  `grafana_database_password_var` (а при управлении базой также в
  `grafana_database_admin_password_var`), подключённые playbook'ом (см.
  раздел "Секреты").

## Изменяемые ресурсы

- Packages: `ca-certificates`, `python3-apt`, пакеты из `grafana_packages`
  (`grafana`) и, при бэкенде postgres, `python3-psycopg2` из
  `grafana_database_packages`.
- Files: `/etc/apt/keyrings/grafana.asc`,
  `/etc/apt/sources.list.d/grafana.list`, `/etc/grafana/grafana.ini`,
  `/etc/grafana/provisioning/datasources/datasources.yaml`,
  `/etc/grafana/provisioning/dashboards/dashboards.yaml`, каталог
  `/var/lib/grafana/dashboards` и JSON-файлы дашбордов в нём, плагины в
  `/var/lib/grafana/plugins`.
- Services: `grafana-server`.
- Database objects: при `grafana_database_manage: true` роль PostgreSQL
  `grafana_database_user` и база `grafana_database_name`.
- Users/groups, firewall/API objects: не управляются. Доступ к
  `grafana_http_port` настраивается отдельной ролью firewall.

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `grafana_debug_mode` | boolean | no | `false` | Включает debug-сводку после значимых изменений. |
| `grafana_repository_url` | string | no | `"https://apt.grafana.com"` | URL APT-репозитория Grafana. |
| `grafana_repository_key_url` | string | no | `"https://apt.grafana.com/gpg.key"` | URL armored-ключа подписи. |
| `grafana_repository_keyring` | string | no | `"/etc/apt/keyrings/grafana.asc"` | Локальный путь ключа подписи (расширение `.asc` обязательно для armored-ключа). |
| `grafana_repository_filename` | string | no | `"grafana"` | Имя файла источника в `/etc/apt/sources.list.d`. |
| `grafana_repository_suite` | string | no | `"stable"` | Сьюта репозитория. |
| `grafana_repository_component` | string | no | `"main"` | Компонент репозитория. |
| `grafana_apt_architecture` | string | no | `"amd64"` | APT-архитектура пакетов. |
| `grafana_packages` | list | no | `["grafana"]` | Устанавливаемые пакеты. |
| `grafana_config_path` | string | no | `"/etc/grafana/grafana.ini"` | Путь основного конфигурационного файла. |
| `grafana_http_port` | integer | no | `3000` | HTTP-порт Grafana. |
| `grafana_http_address` | string | no | `""` | Адрес HTTP-прослушивания. Пустое значение сохраняет привязку Grafana по умолчанию. |
| `grafana_tls_enabled` | boolean | no | `false` | Включить HTTPS |
| `grafana_tls_certificate` | string | when TLS enabled | `""` | Цепочка сертификата сервера в PEM |
| `grafana_tls_certificate_path` | string | no | `"/etc/grafana/server.crt"` | Путь сертификата |
| `grafana_tls_key_path` | string | no | `"/etc/grafana/server.key"` | Путь закрытого ключа |
| `grafana_secure_cookie` | boolean | no | `false` | Установить Secure для cookie аутентификации |
| `grafana_disable_login_form` | boolean | no | `false` | Отключает нативную веб-форму пароля |
| `grafana_login_maximum_inactive_lifetime_duration` | string или null | no | `null` | Максимальное бездействие сессии, например `12h` |
| `grafana_login_maximum_lifetime_duration` | string или null | no | `null` | Максимальный общий срок сессии, например `7d` |
| `grafana_oauth_login_attribute_path` | string | no | `"preferred_username"` | Выражение JMESPath для логина OAuth |
| `grafana_manage_datasources` | boolean | no | `true` | Записывать файл источников во время установки. |
| `grafana_domain` | string | no | `"localhost"` | Публичное доменное имя инстанса (`domain` в grafana.ini). |
| `grafana_root_url` | string или null | no | `null` | Полный root URL для ссылок; при `null` Grafana вычисляет его из protocol/domain/http_port. |
| `grafana_admin_user` | string | no | `"admin"` | Логин встроенного администратора. |
| `grafana_admin_password_var` | string или null | yes | `null` | Имя переменной с паролем администратора в `VARS/secrets.yml`; задаётся по имени, чтобы значение не попадало в host_vars. |
| `grafana_database_type` | string | no | `"postgres"` | Бэкенд базы: `"postgres"` или `"sqlite3"`. |
| `grafana_database_host` | string или null | при postgres | `null` | Хост PostgreSQL; проверяется `assert`, когда `grafana_database_type` равен `"postgres"`. |
| `grafana_database_port` | integer | no | `5432` | Порт PostgreSQL. |
| `grafana_database_name` | string | no | `"grafana"` | Имя базы Grafana. |
| `grafana_database_user` | string | no | `"grafana"` | Логин подключения к базе. |
| `grafana_database_password_var` | string или null | при postgres | `null` | Имя переменной с паролем к базе в `VARS/secrets.yml`; обязательно при `grafana_database_type: "postgres"`. |
| `grafana_database_manage` | boolean | no | `true` | Создавать базу и её роль до первого запуска; при `false` ожидаются готовые объекты. |
| `grafana_database_ssl_mode` | string | no | `""` | Значение `ssl_mode` в `[database]` (`disable`/`require`/`verify-ca`/`verify-full`); пусто — TLS не задаётся. |
| `grafana_database_ssl_ca_cert` | string | no | `""` | Путь к CA-файлу на хосте для verify-ca/verify-full; пишется как `ca_cert_path`. |
| `grafana_database_admin_user` | string | no | `"postgres"` | Привилегированная учётная запись, используемая только для создания базы и роли. |
| `grafana_database_admin_password_var` | string или null | при postgres и manage | `null` | Имя переменной с привилегированным паролем в `VARS/secrets.yml`; обязательно при `grafana_database_type: "postgres"` и `grafana_database_manage: true`. |
| `grafana_database_packages` | list | no | `["python3-psycopg2"]` | Внутреннее: пакеты для модулей `community.postgresql` на целевом хосте. |
| `grafana_datasources_config_path` | string | no | `"/etc/grafana/provisioning/datasources/datasources.yaml"` | Путь файла провизионирования источников. |
| `grafana_datasources` | list | Для `datasources` | `[]` | Записи с `name`, `type`, `url`. Можно задать `access` (`"proxy"`), `is_default` (`false`), `uid`, `json_data` (словарь настроек плагина) и `secure_json_data` (строковый словарь значений из внешних секретов). |
| `grafana_dashboards_provider_path` | string | no | `"/etc/grafana/provisioning/dashboards/dashboards.yaml"` | Путь файла провайдера дашбордов. |
| `grafana_dashboards_path` | string | no | `"/var/lib/grafana/dashboards"` | Каталог, сканируемый провайдером. |
| `grafana_dashboards` | list | no | `[]` | JSON-файлы дашбордов; относительные имена ищутся в `files/` роли. |
| `grafana_dashboard_templates` | list of dicts or null | Для `dashboard_templates` | `null` | Непустой список записей `uid` и `src`. UID уникален и состоит из 1–40 букв ASCII, цифр, дефисов или подчёркиваний. `src` указывает на Jinja-шаблон контроллера. |
| `grafana_homepath` | string | no | `"/usr/share/grafana"` | Домашний каталог установки Grafana; рабочий каталог команд grafana-cli. |
| `grafana_plugins_path` | string | no | `"/var/lib/grafana/plugins"` | Каталог плагинов; создаётся ролью до `grafana-cli plugins ls`, который без него падает. |
| `grafana_plugins` | list | no | `["alexanderzobnin-zabbix-app"]` | ID плагинов для `grafana-cli plugins install`. |
| `grafana_service_name` | string | no | `"grafana-server"` | Имя systemd-юнита. |
| `grafana_service_state` | string | no | `"started"` | Устойчивое состояние сервиса (`started`/`stopped`). |
| `grafana_service_enabled` | boolean | no | `true` | Включать сервис при загрузке. || `grafana_oauth_enabled` | boolean | no | `false` | Рендерить секцию `[auth.generic_oauth]` (SSO); при `false` остаётся только встроенная форма входа. |
| `grafana_oauth_name` | string | no | `"SSO"` | Имя провайдера на кнопке страницы входа. |
| `grafana_oauth_client_id` | string или null | при включённом SSO | `null` | OAuth client id; проверяется `assert` при `grafana_oauth_enabled`. |
| `grafana_oauth_client_secret_var` | string или null | при включённом SSO | `null` | Имя переменной с секретом клиента в `VARS/secrets.yml`; обязательно при `grafana_oauth_enabled`. |
| `grafana_oauth_auth_url` | string или null | при включённом SSO | `null` | URL endpoint авторизации провайдера. |
| `grafana_oauth_token_url` | string или null | при включённом SSO | `null` | URL endpoint токенов (серверные вызовы Grafana). |
| `grafana_oauth_api_url` | string или null | при включённом SSO | `null` | URL endpoint userinfo (серверные вызовы Grafana). |
| `grafana_oauth_scopes` | string | no | `"openid profile email groups"` | Запрашиваемые OAuth-скоупы. |
| `grafana_oauth_role_attribute_path` | string или null | no | `null` | JMESPath-выражение маппинга ролей (`role_attribute_path`); при `null` всем назначается роль по умолчанию. |
| `grafana_oauth_signout_redirect_url` | string или null | no | `null` | Полный URL логаута провайдера для браузера при выходе; при `null` только локальный выход. |
| `grafana_oauth_allow_sign_up` | boolean | no | `true` | Создавать учётки Grafana для новых пользователей при первом OAuth-входе. |

## Секреты

Секреты задаются не прямыми именами, а через переменные `*_password_var`,
указывающие на ключи `VARS/secrets.yml` (конвенция проекта, как в
`zabbix_server` и `netbox`): значение секрета остаётся только в secrets.yml
и не попадает в host_vars. Playbook подключает `VARS/secrets.yml` через
`vars_files`.

| Variable | Type | Required | Description |
| --- | --- | --- | --- |
| секрет из `grafana_admin_password_var` | string | yes | Пароль встроенного администратора, например ключ `grafana_admin_password`. Проверяется ранним `assert`; роль падает до внесения изменений, если переменная не существует. |
| секрет из `grafana_database_password_var` | string | при postgres | Пароль подключения к PostgreSQL, например ключ `grafana_db_password`. Обязателен при `grafana_database_type: "postgres"`. |
| секрет из `grafana_oauth_client_secret_var` | string | при включённом SSO | Секрет OAuth-клиента, например ключ `vault_keycloak_grafana_secret`. Обязателен при `grafana_oauth_enabled: true`. |
| секрет из `grafana_database_admin_password_var` | string | при postgres и manage | Пароль привилегированной учётной записи `grafana_database_admin_user` на сервере PostgreSQL, например общий ключ `db_admin_password`. Обязателен при `grafana_database_type: "postgres"` и `grafana_database_manage: true`; используется только для создания базы и роли. |

Таска, пишущая `grafana.ini`, использует `no_log: true` и `diff: false`:
секреты попадают только в файл на целевом хосте и не показываются в выводе и
diff. Пароль администратора применяется один раз - когда Grafana создаёт
учётную запись при первом старте (файл пишется до первого запуска сервиса).
Смена пароля существующего администратора ролью не выполняется; это делается
вручную через `grafana-cli admin reset-admin-password` или через UI/API.

## Handlers

- `Restart Grafana server` - `systemd restart grafana-server`. Вызывается при
  изменении `grafana.ini`, файлов провизионирования (`datasources.yaml`,
  `dashboards.yaml`) и при установке плагинов. Копии JSON-дашбордов перезапуск
  не вызывают: провайдер перечитывает каталог каждые
  `updateIntervalSeconds`.

## Использование

```yaml
---
- name: Configure Grafana
  hosts: grafana
  become: true
  vars_files:
    - "../VARS/secrets.yml"
  roles:
    - role: grafana
      vars:
        grafana_admin_password_var: "grafana_admin_password"
        grafana_database_host: "postgresql.example.internal"
        grafana_database_password_var: "grafana_db_password"
        grafana_database_admin_password_var: "db_admin_password"
        grafana_domain: "grafana.example.internal"
        grafana_root_url: "http://grafana.example.internal:3000/"
        grafana_datasources:
          - name: "Prometheus"
            type: "prometheus"
            url: "http://prometheus.example.internal:9090"
            is_default: true
          - name: "Loki"
            type: "loki"
            url: "http://loki.example.internal:3100"
          - name: "Zabbix"
            type: "alexanderzobnin-zabbix-datasource"
            url: "http://zabbix.example.internal/api_jsonrpc.php"
```

### Настройка источников установленной Grafana

Вызови `ansible.builtin.import_role` с `name: grafana` и
`tasks_from: datasources`. Передай непустой `grafana_datasources`.
Сценарий проверяет входы и наличие основной конфигурации Grafana,
записывает файл источников и уведомляет обработчик перезапуска при
изменении файла. Проверка получения данных из backend выполняется
отдельно через Grafana. В `--check` задача прогнозирует изменение.
На файле источников отключён diff из-за возможных учётных данных.

### Публикация через существующий провайдер

Подготовь Jinja-шаблон с JSON-моделью, содержащей `uid`, `title`
и непустой список `panels`. UID модели совпадает с UID записи.
На хосте должны существовать Grafana, файл провайдера и указанный в нём
каталог. Следующий вызов проверяет назначение провайдера и модели, затем
пишет файлы `<uid>.json` в этот каталог. Работающая Grafana подхватывает
их при сканировании. Этот вызов обходится без секретов и без перезапуска.

```yaml
    - name: Publish the application dashboard
      ansible.builtin.import_role:
        name: grafana
        tasks_from: dashboard_templates
      vars:
        grafana_dashboard_templates:
          - uid: application
            src: "{{ playbook_dir }}/templates/application.json.j2"
```

Для этого сценария `--check --diff` проверяет назначение и рендеринг и
показывает изменения файлов. Публикация и наличие данных в панелях
проверяются отдельно в работающей Grafana. Тег `debug` выводит сводку
изменений при включённом `grafana_debug_mode`. Тег `grafana_tls` обновляет
TLS-файлы уже установленного сервера и уведомляет handler о перезапуске.

## Check mode и diff mode

Роль поддерживает запуск с `--check --diff` со следующими ограничениями:

- `diff` для `grafana.ini` отключён (`diff: false`) - файл содержит секрет.
- На первом `--check`-прогоне установка пакета `grafana` пропускается:
  спрогнозированный репозиторий ещё не индексируется APT. Когда репозиторий
  уже существует, проверка пакета выполняется как обычно.
- Список плагинов в check mode читается только при наличии CLI.
  В check mode пропускается установка плагинов. На новом хосте также
  пропускается настройка отсутствующего юнита.
- `--tags debug` и `--skip-tags debug` безопасны: сводка проверяет
  `result is defined` для каждого register.

## Зависимости

- Коллекция `community.postgresql` (модули `postgresql_user` и
  `postgresql_db` для создания базы и роли); остальные модули -
  `ansible.builtin`.

## Примечания

- При `grafana_database_manage: true` (по умолчанию) роль сама создаёт свою
  базу и роль в PostgreSQL - по конвенции проекта приложение владеет своей
  схемой. Для этого нужен пароль привилегированной учётной записи
  `grafana_database_admin_user`, названный в
  `grafana_database_admin_password_var` (например, общий секрет
  `db_admin_password`). При `grafana_database_manage: false` роль ожидает,
  что база и роль уже созданы внешним способом.
- Перевод существующего инстанса с sqlite3 на PostgreSQL не переносит данные:
  при смене `grafana_database_type` Grafana стартует с пустой базой и
  накатывает схему сама; миграция содержимого - ручная операция вне роли.
- Ключ репозитория хранится как armored `.asc`: APT принимает armored-keyring
  через `signed-by` только с расширением `.asc`, поэтому отдельный шаг
  `gpg --dearmor` не нужен - как и в ролях `docker` и `yandex_disk`.
- SSO/OIDC через Keycloak - запланированный второй этап; в этой роли
  намеренно используется только локальный администратор.
- Список `grafana_datasources` пуст по умолчанию: конкретные адреса
  Prometheus/Loki/Zabbix - значения приватного репозитория.
- JSON-дашборды для `grafana_dashboards` кладутся в каталог `files/` этой
  роли; абсолютные пути в списке копируются как заданы.
