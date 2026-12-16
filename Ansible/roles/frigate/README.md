# frigate

## Русский

Развёртывает Frigate через Docker Compose v2 и проверяет источник и корень хранилища записей перед запуском. Тег `frigate_app_config` позволяет отдельно управлять записью конфигурации приложения.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Deploys Frigate through Docker Compose v2 and verifies the recording mount source and root at startup. The `frigate_app_config` tag controls application configuration writes separately.

Full documentation: [README_ENG.md](README_ENG.md)

The configured image is fetched before service startup when it is absent.
