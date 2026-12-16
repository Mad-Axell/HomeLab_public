# netbox_seed

## Русский

Идемпотентно применяет объекты NetBox через REST API в порядке зависимостей: RIR, сайты, стойки, производители, роли, типы устройств, VLAN, кластеры, префиксы, устройства, VM, интерфейсы, MAC-адреса и IP-адреса. Полная документация: [README_RUS.md](README_RUS.md)

## English

Idempotently applies NetBox objects through the REST API in dependency order: RIRs, sites, racks, manufacturers, roles, device types, VLANs, clusters, prefixes, devices, VMs, interfaces, MAC addresses, and IP addresses. Full documentation: [README_ENG.md](README_ENG.md)
The `native_ipam` entry point handles canonical VLANs and prefixes. Точка входа `native_ipam` применяет канонические VLAN и префиксы.

The `native_connections` entry point reconciles interfaces, addresses, passive ports, cables and listeners. Точка входа `native_connections` применяет интерфейсы, адреса, пассивные порты, кабели и сервисы.

The native entry point also accepts the generated inventory plan. Нативная точка входа принимает и сгенерированный план инвентаря.
