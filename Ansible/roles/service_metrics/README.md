# service_metrics

Проба UniFi OS проверяет закреплённый сертификат при каждом подключении к loopback, читает Network через отдельную локальную запись только для чтения и закрывает сеанс. В stdin команды `/usr/local/bin/service-metrics-unifi` передайте JSON с port, fingerprint (SHA-256 в нижнем регистре), site, devices (имя → MAC), username и password из `vault_service_metrics_unifi_username` и `vault_service_metrics_unifi_password`. Оба секрета обязательны при включённой пробе. Для пропавшего устройства adoption и connected равны нулю. Нулевое число клиентов допустимо.

The UniFi OS probe pins the certificate on every loopback connection, reads Network with a dedicated local read-only account and logs out. Pass JSON on stdin to `/usr/local/bin/service-metrics-unifi` with port, fingerprint (lowercase SHA-256), site, devices (alias to MAC), username and password from `vault_service_metrics_unifi_username` and `vault_service_metrics_unifi_password`. Both secrets are required when enabled. Missing devices report zero adoption and connected status. Zero clients is valid.

Локальные прикладные пробы и монтирования для node_exporter.
[Документация](README_RUS.md)

Local application probes, selected native metrics, optional OIDC and controller probes and visible mount checks for node_exporter. A collector can also publish separate profiles for monitored remote services.
[Documentation](README_ENG.md)
