# pve_storage_zfs

`storage_marker` labels a verified ZFS mount for its consumers. Точка входа `storage_marker` добавляет метку на проверенное монтирование ZFS.

Creates guarded ZFS pools and manages datasets, properties, ownership, ZED,
and health validation on a Proxmox VE host.

- [English documentation](README_ENG.md)
- [Русская документация](README_RUS.md)

Dataset-only entry point / только датасеты: `tasks_from: datasets`.

Verified recursive read-only views / проверенные рекурсивные RO-представления — `tasks_from: readonly_view`.

Guarded writable aggregate / объединённое представление с защитой — `tasks_from: aggregate_view`.
