# proxmox_vm_enroll

В peers_only параметр `proxmox_vm_enroll_peers.scraper` задаёт один частный IPv4 вне подсети VM в `source` и `state` из present, absent или preserve для входящего TCP 9100. Изменение требует полной базовой политики без временных правил. Preserve сохраняет существующее разрешение.

In peers_only, optional `proxmox_vm_enroll_peers.scraper` takes a private IPv4 `source` outside the VM subnet and a `state` of present, absent or preserve for inbound TCP 9100. Changes require the full peer policy without temporary rules. Preserve retains an existing permit.

В режиме peers_only можно временно разрешить исходящий SSH к одному устройству из списка.
In peers_only mode, allow outbound SSH to a single listed peer until explicitly removed.

Временный доступ одного устройства можно добавить и снять отдельно.
One temporary device exception can be added and removed independently.

Отдельный режим добавляет разрешения для заданных IPv4 работающей VM.
An independent mode adds explicit IPv4 peer permits to a running VM.

Подключает подготовленную VM NoCloud на Proxmox с проверкой SSH через консоль и опциональным резервным доступом к HTTPS. [Русский](README_RUS.md)

Enroll a staged Proxmox NoCloud VM with SSH attestation over the serial console and optional recovery HTTPS access. [English](README_ENG.md)
