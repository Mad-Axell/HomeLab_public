# proxmox_vm_enroll

В режиме peers_only можно временно разрешить исходящий SSH к одному устройству из списка.
In peers_only mode, allow outbound SSH to a single listed peer until explicitly removed.

Временный доступ одного устройства можно добавить и снять отдельно.
One temporary device exception can be added and removed independently.

Отдельный режим добавляет разрешения для заданных IPv4 работающей VM.
An independent mode adds explicit IPv4 peer permits to a running VM.

Подключает подготовленную VM NoCloud на Proxmox с проверкой SSH через консоль и опциональным резервным доступом к HTTPS. [Русский](README_RUS.md)

Enroll a staged Proxmox NoCloud VM with SSH attestation over the serial console and optional recovery HTTPS access. [English](README_ENG.md)
