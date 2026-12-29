# node_exporter

При автономной подготовке пакета отключите `node_exporter_manage_packages`. В таком check mode роль проверяет аргументы и пропускает управление службой.

For an offline package, disable `node_exporter_manage_packages`. In that check mode the role previews arguments and skips service management.

## Русский

Устанавливает `prometheus-node-exporter` из пакетов Debian на любой наблюдаемый
хост и управляет его флагами через `/etc/default/prometheus-node-exporter`
(адрес и порт прослушивания, дополнительные коллекторы). Аналог `zabbix_agent`
для стека Prometheus. На чистом хосте check mode прогнозирует установку пакета.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Installs `prometheus-node-exporter` from the Debian packages on any monitored
host and manages its flags through `/etc/default/prometheus-node-exporter`
(listen address and port, extra collectors). The `zabbix_agent` counterpart for
the Prometheus stack. Check mode forecasts installation on a fresh host.

Full documentation: [README_ENG.md](README_ENG.md)
