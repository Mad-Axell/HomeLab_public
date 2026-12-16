# oidc_session_proxy

Запускает локальный прокси за шлюзом OAuth2. Для каждого запроса проверяет
access token через introspection в IdP и требует активную сессию указанного
клиента и группы. Длительные запросы, включая WebSocket, перепроверяются
каждую секунду. При отзыве или недоступности IdP соединение закрывается.
Тайм-аут introspection составляет две секунды.

Роль проверяет HTTPS-сертификаты IdP и upstream по раздельным доверенным CA.
Из запроса к upstream исключаются access token, заголовки идентичности и
cookie шлюза. Шлюз должен отбрасывать входящий заголовок access token и
передавать собственный X-Forwarded-Access-Token только после аутентификации.

## Требования

Debian, systemd, доступ к Go из репозитория Debian, конфиденциальный OIDC-клиент
с настроенной аудиторией и группой в introspection, два файла CA. Секрет
передаётся через `vault_oidc_session_proxy_client_secret`.

## Переменные

| Переменная | Тип | Значение / назначение |
| --- | --- | --- |
| `oidc_session_proxy_listen` | строка | `127.0.0.1:4181`, только loopback |
| `oidc_session_proxy_issuer` | строка | Обязательный HTTPS URL issuer |
| `oidc_session_proxy_issuer_ca` | строка | Обязательный файл CA issuer |
| `oidc_session_proxy_upstream` | строка | Обязательный HTTPS URL upstream |
| `oidc_session_proxy_upstream_ca` | строка | Обязательный файл CA upstream |
| `oidc_session_proxy_client_id` | строка | Обязательный ID конфиденциального OIDC-клиента |
| `oidc_session_proxy_group` | строка | Обязательная точная группа |
| `oidc_session_proxy_cookie_name` | строка | `_oauth2_proxy`, исключается вместе с фрагментами |
| `oidc_session_proxy_service` | строка | `oidc-session-proxy`, учётная запись и unit |
| `oidc_session_proxy_service_state` | строка | `started`, состояние службы и автозапуска |
| `oidc_session_proxy_config_dir` | строка | `/etc/oidc-session-proxy` |
| `oidc_session_proxy_install_dir` | строка | `/opt/oidc-session-proxy` |
| `oidc_session_proxy_cache_dir` | строка | `/var/cache/oidc-session-proxy` |
| `oidc_session_proxy_source_sha` | строка | Внутренний отпечаток исходника |
| `oidc_session_proxy_debug_mode` | логический | `false`, включает задачу с тегом `debug` |

Роль управляет пакетом Go, системным пользователем и группой, исходником,
бинарным файлом, конфигурацией с правами `0640`, кэшем сборки и службой systemd.
Обработчик перезапускает службу при изменении бинарного файла, конфигурации
или unit. Check mode показывает изменения файлов и пропускает сборку
и действия со службой. Diff файла с секретом отключён.

```yaml
roles:
  - role: oidc_session_proxy
    vars:
      oidc_session_proxy_issuer: "https://idp.example.org/realms/admin"
      oidc_session_proxy_issuer_ca: "/usr/local/share/ca-certificates/idp.crt"
      oidc_session_proxy_upstream: "https://service.example.org:8443"
      oidc_session_proxy_upstream_ca: "/usr/local/share/ca-certificates/service.crt"
      oidc_session_proxy_client_id: "admin-gateway"
      oidc_session_proxy_group: "admins"
```

По умолчанию upstream использует HTTPS с проверкой цепочки. Включайте `oidc_session_proxy_private_http: true` только для изолированного устройства с HTTP. В URL требуется точный IPv4 из RFC1918, а `oidc_session_proxy_upstream_ca` задаётся как `null`. HTTPS issuer по-прежнему проверяется.
