# proxmox_vm

Creates a KVM virtual machine on the Proxmox node the role runs on: downloads a
qcow2 (or `.qcow2.xz`) appliance image, imports it as the VM disk and reconciles
the basic compute parameters. Used for appliance guests like Home Assistant OS.

Создаёт KVM-виртуальную машину на ноде Proxmox, где запущена роль: скачивает
образ qcow2 (или `.qcow2.xz`), импортирует его как диск VM и сверяет базовые
вычислительные параметры. Применяется для appliance-гостей вроде Home Assistant OS.

Supports pinned SHA-256 for the download and the prepared QCOW2 disk.
Поддерживает закреплённые SHA-256 для скачиваемого файла и готового QCOW2.
The `offline_boot` entry point verifies a cached appliance through an isolated sandbox VM.
Точка входа `offline_boot` проверяет подготовленный образ в изолированной VM песочницы.
Protected bootstrap applies the guest firewall before appliance enrollment.
Для защищённой первичной настройки файрвол гостя применяется до регистрации владельца.

- [English documentation](README_ENG.md)
- [Русская документация](README_RUS.md)

`haos_http` configures the native enrollment port and permits one admin source.

`haos_http` задаёт штатный порт HAOS и разрешает один административный источник.
