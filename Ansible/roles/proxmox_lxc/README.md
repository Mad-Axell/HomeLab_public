# proxmox_lxc

AppArmor is required on PVE. Роль запрещает unconfined.

Создаёт LXC и управляет его настройками через API Proxmox.
Достаточно семейства ОС. Роль выбирает свежий выпуск или указанную версию,
находит последнюю сборку и проверяет SHA-512.
Существующий контейнер сохраняет корневую ФС.
Для первичного запуска можно требовать свободный VMID.
Для выбранных ZFS bind mounts роль может проверять GUID перед каждым запуском.
Подготовка пустого каталога учитывает UID/GID запущенного LXC.
[Руководство на русском](README_RUS.md)

Creates and configures an LXC through the Proxmox API.
An OS family selects the newest release or an optional pinned version,
then the newest build with SHA-512 verification. Existing guests keep their root filesystem.
Initial provisioning can require a free VMID.
Selected ZFS bind mounts can be checked by GUID before every start.
Empty bind directories can be prepared using the running guest's ID map.
[English guide](README_ENG.md)

A running guest bind transition can use `tasks_from: bind_transition`. Для смены монтирований действующего гостя предусмотрен `tasks_from: bind_transition`.
Composed mount trees are verified by the Proxmox host service before it starts LXC. Составные деревья проверяются юнитом хоста Proxmox перед запуском LXC.
