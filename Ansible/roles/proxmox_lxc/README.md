# proxmox_lxc

Создаёт LXC и управляет его настройками через API Proxmox.
`latest` выбирает свежий шаблон заданной ветки и проверяет SHA-512.
Существующий контейнер сохраняет корневую ФС.
Для первичного запуска можно требовать свободный VMID.
[Руководство на русском](README_RUS.md)

Creates and configures an LXC through the Proxmox API.
`latest` selects a current template within the chosen OS branch and
verifies SHA-512. Existing guests keep their root filesystem.
Initial provisioning can require a free VMID.
[English guide](README_ENG.md)
