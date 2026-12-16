# Отзыв сессии Grafana через Back-Channel Logout

Роль запускает внутренний HTTPS-обработчик для одного клиента OIDC. Обработчик проверяет события выхода RS256 и ограничивает срок действия и повторное использование события. Подтверждённый subject сопоставляется точному логину Grafana. Штатный Admin API по loopback отзывает все сессии этого пользователя. Выход пользователя, которого нет в Grafana, успешно завершается без изменений.

Тег `grafana_tls` обновляет TLS-файлы установленного обработчика и
уведомляет handler о перезапуске.

## Входы

| Переменная | Тип | По умолчанию | Назначение |
| --- | --- | --- | --- |
| `grafana_logout_packages` | список | `python3-jwt`, `python3-cryptography` | Пакеты Debian |
| `grafana_logout_issuer` | строка | `null` | Обязательный HTTPS issuer realm |
| `grafana_logout_audience` | строка | `null` | Обязательный ID клиента Grafana |
| `grafana_logout_listen_address` | строка | `null` | Обязательный внутренний адрес слушателя |
| `grafana_logout_listen_port` | целое число | `3001` | Внутренний HTTPS-порт |
| `grafana_logout_grafana_hostname` | строка | `null` | Обязательное DNS-имя в TLS-сертификате Grafana |
| `grafana_logout_grafana_port` | целое число | `3000` | Порт API Grafana на loopback |
| `grafana_logout_login_prefix` | строка | `"keycloak-"` | Префикс логина Grafana при построении из subject |
| `grafana_logout_admin_user` | строка | `null` | Обязательный логин локального серверного администратора Grafana |
| `grafana_logout_tls_certificate` | строка | `null` | Обязательная TLS-цепочка сертификатов слушателя |
| `grafana_logout_ca_file` | строка | `"/usr/local/share/ca-certificates/internal-ca.crt"` | CA для проверки HTTPS Grafana и Keycloak |
| `grafana_logout_debug_mode` | логическое | `false` | Сводка изменений с тегом `debug` |

Передай `vault_grafana_logout_tls_key` и `vault_grafana_logout_admin_password` из приватных переменных. Для Grafana и обработчика используй одинаковое сопоставление subject и логина. Разреши доступ к слушателю только от поставщика идентификации в файрволе хоста.

Роль устанавливает `/usr/local/lib/grafana-logout`, `/etc/grafana-logout` и юнит `grafana-logout`. systemd передаёт закрытый ключ и пароль API как закрытые учётные данные. Обработчик хранит идентификаторы принятых событий в каталоге состояния. Изменения юнита, кода и настроек вызывают обработчик перезапуска. В check mode прогнозируются пакеты, юнит и каталоги. Запись файлов учётных данных пропускается, пока их каталог ещё отсутствует.

```yaml
- role: grafana_logout
  vars:
    grafana_logout_issuer: "https://id.example.test/realms/admin"
    grafana_logout_audience: "grafana"
    grafana_logout_listen_address: "192.0.2.42"
    grafana_logout_grafana_hostname: "grafana.example.test"
    grafana_logout_admin_user: "admin"
    grafana_logout_tls_certificate: "{{ issued_certificate }}"
```
