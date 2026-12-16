# coral_edge_tpu

## Русский

Устанавливает Coral Edge TPU runtime на хосте Proxmox и добавляет явно заданные строки проброса устройств в один LXC-контейнер. Роль не открывает контейнеру доступ ко всем устройствам.

Полная документация: [README_RUS.md](README_RUS.md)

Сценарий `usb_permissions` выдаёт точному USB-ускорителю права для UID потребителя на хосте.

## English

Installs the Coral Edge TPU runtime on a Proxmox host and adds explicitly declared device-forwarding lines to one LXC container. The role never grants access to all devices.

Full documentation: [README_ENG.md](README_ENG.md)

The `usb_permissions` entry point assigns the USB accelerator to the consumer's host UID.
