# loki_reader

Укажите утверждённого отправителя в `loki_reader_dns_writer`, чтобы включить `/dns/loki/api/v1/push`. Писать в `dns-<alias>` может только сертификат этого отправителя с зарегистрированного адреса. Укажите tenant в `loki_reader_audit_tenant`. Значение по умолчанию `null` отключает маршрут.

На выделенном Debian-хосте Loki устанавливает nginx и локальную проверку
токенов PyJWT. Проверяются подпись RS256 по HTTPS-ключам issuer, audience,
OAuth-клиент, срок и тип токена. Для маршрута аудита проверяется группа.
Прокси допускает указанный IPv4 Grafana и назначает каждому маршруту свой
tenant. К loopback Loki передаются только запросы, метки, ряды и сведения о версии.

| Переменная | По умолчанию | Назначение |
|---|---|---|
| `loki_reader_address` | `null` | IPv4 слушателя |
| `loki_reader_port` | `3100` | Порт сетевого HTTPS и Loki на loopback |
| `loki_reader_auth_port` | `13100` | Порт локальной проверки токена |
| `loki_reader_client_address` | `null` | IPv4 Grafana |
| `loki_reader_issuer` | `null` | Точный HTTPS issuer |
| `loki_reader_audience` | `null` | Audience токена |
| `loki_reader_oauth_client` | `null` | Допущенный OAuth-клиент |
| `loki_reader_admin_group` | `null` | Группа для аудита |
| `loki_reader_operations_tenant` | `null` | Tenant маршрута `/operations` |
| `loki_reader_audit_tenant` | `null` | Tenant маршрута `/audit` |
| `loki_reader_writer_bindings` | `{}` | Соответствие алиаса CN сертификата и точному адресу отправителя |
| `loki_reader_certificate` | `null` | PEM-цепочка |
| `loki_reader_ca_file` | `/usr/local/share/ca-certificates/internal-ca.crt` | Файл CA для доверия issuer |
| `loki_reader_debug_mode` | `false` | Сводка с тегом `debug` |
| `vault_loki_reader_tls_key` | Внешний секрет | Закрытый ключ TLS |

```yaml
roles:
  - role: loki_reader
    vars:
      loki_reader_address: "192.0.2.10"
      loki_reader_client_address: "192.0.2.20"
      loki_reader_issuer: "https://idp.example.net/realms/internal"
      loki_reader_audience: "loki-query"
      loki_reader_oauth_client: "grafana"
      loki_reader_admin_group: "admins"
      loki_reader_operations_tenant: "operations"
      loki_reader_audit_tenant: "audit"
      loki_reader_certificate: "{{ issued_certificate }}"
```

Роль записывает `/etc/loki-reader` и `/etc/nginx/conf.d/loki-reader.conf`.
Handlers перезапускают проверку токена, проверяют и перечитывают nginx.
Если настроен допуск отправителей, push требует mTLS. Tenant записей
выбирается по сертификату, IP и маршруту `ops` либо `audit`.
В tenant читателей можно перечислить несколько имён через `|`.
На чистом хосте check mode прогнозирует пакеты и откладывает файлы в ещё
не созданных каталогах. Diff TLS-комплекта скрыт.
