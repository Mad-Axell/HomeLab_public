# proxmox_lxc

Создаёт LXC и управляет его настройками через API Proxmox.
`latest` выбирает свежий шаблон заданной ветки и проверяет SHA-512.
Существующий контейнер сохраняет корневую ФС.
Для первичного запуска можно требовать свободный VMID.
Для выбранных ZFS bind mounts роль может проверять GUID перед каждым запуском.
Подготовка пустого каталога учитывает UID/GID запущенного LXC.
[Руководство на русском](README_RUS.md)

Creates and configures an LXC through the Proxmox API.
`latest` selects a current template within the chosen OS branch and
verifies SHA-512. Existing guests keep their root filesystem.
Initial provisioning can require a free VMID.
Selected ZFS bind mounts can be checked by GUID before every start.
Empty bind directories can be prepared using the running guest's ID map.
[English guide](README_ENG.md)

A running guest bind transition can use `tasks_from: bind_transition`. Для смены монтирований действующего гостя предусмотрен `tasks_from: bind_transition`.
Composed mount trees are verified by the Proxmox host service before it starts LXC. Составные деревья проверяются юнитом хоста Proxmox перед запуском LXC.
