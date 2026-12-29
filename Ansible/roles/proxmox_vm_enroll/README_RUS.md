# proxmox_vm_enroll

В peers_only параметр `proxmox_vm_enroll_peers.scraper` задаёт один частный IPv4 вне подсети VM в `source` и `state` из present, absent или preserve для входящего TCP 9100. Изменение требует полной базовой политики без временных правил. Preserve сохраняет существующее разрешение.

## Исходящий SSH при принятии

В режиме peers_only можно задать `proxmox_vm_enroll_peers.bootstrap_ssh`
как `{destination: "192.168.44.20", state: present}` (по умолчанию пустой словарь).
Адрес назначения должен входить в sources. Все входящие правила, включая
запрошенный временный источник, уже должны совпадать. Личность устройства
проверить отдельно. Проба DAD не выполняется. Добавляется одно правило от VM
к устройству на TCP 22. Сразу после попытки, даже неудачной, повторить со
state absent. Автоматического истечения нет. При удалении ошибка проверки
не возвращает доступ. Установленные сеансы сохраняются. При применении
проверяется активная исходящая цепочка. Check mode только прогнозирует изменение.

## Временный источник

В режиме peers_only при уже применённой полной политике можно передать в
`proxmox_vm_enroll_peers` необязательный словарь
`temporary: {source: "192.168.44.20", state: present}`. По умолчанию он пустой.
Добавляется один частный IPv4 вне подсети VM на те же сервисы без проверки
arping. Передать absent для удаления. Роль проверяет активную цепочку после
применения и не завершает открытые сеансы. В check mode доступен только план.
Пока разрешение действует, штатное развёртывание останавливается при расхождении.

Подключает подготовленную VM NoCloud на Proxmox с проверкой SSH через консоль.

## Требования и изменения

Запуск от root на узле PVE с классическим pve-firewall, Python 3, Perl PVE, iputils arping и ssh-keygen. На Ansible нужны ssh-keyscan, ssh-keygen и существующий файл доступа к SSH. Нужны статическая VM с serial0 и отключённым линком, одна NIC с firewall, ciupgrade=0, onboot=0, scsi0, ide2 cloudinit и управляемый proxmox_lxc_firewall LXC на том же узле.
Вычисляемые словари proxmox_vm_enroll_vm и proxmox_vm_enroll_ctl получаются из hostvars. У VM нужны ansible_host, proxmox.node/type/vmid, proxmox_vm_disk_size и network с mac, bridge, prefix, vlan_tag null, firewall, gateway, dns_servers. У LXC нужны ansible_host и proxmox с node/type/vmid. У админа нужен ansible_host. Обязательный внешний vault_proxmox_vm_enroll_public_key передаётся как содержимое публичного ключа.

Роль создаёт фильтр VM и добавляет в фильтр управляющего LXC только исходящий SSH к VM. Разрешены SSH от LXC, HTTPS от ПК, DNS к первому resolver и NTP к шлюзу. Настраивает Cloud-Init, запускает VM, сохраняет отпечаток ED25519 в /var/lib/ansible-enroll-<VMID>.fingerprint и открывает линк. Записывает сверенный ключ в known_hosts оператора. При отсутствии отпечатка оставляет линк закрытым, требуется проверка консоли. Повтор не переподключает остановленного гостя с сохранённым отпечатком.

## Проверка

Check mode сверяет входы, состояние, текущую компиляцию фильтра и доступность IP через DAD без публикации. Diff скрыт. Проверка нового фильтра, консоль и SSH требуют apply. Тег debug показывает только изменение. Обработчиков нет.

## Переменные

| Вход | Тип | Default | Назначение |
|---|---|---|---|
| `proxmox_vm_enroll_target_host` | str | `null` | Имя VM в inventory |
| `proxmox_vm_enroll_controller_host` | str | `null` | Имя LXC Ansible |
| `proxmox_vm_enroll_admin_host` | str | `null` | Имя ПК администратора |
| `proxmox_vm_enroll_recovery_address` | str или null | `null` | Дополнительный IPv4 для того же HTTPS-порта. При null правило отсутствует. Для уже работающей VM правило должно быть заранее установлено |
| `proxmox_vm_enroll_ui_port` | int | `null` | Порт HTTPS администратора |
| `proxmox_vm_enroll_login` | str | `"debian"` | Пользователь SSH облачного образа |
| `proxmox_vm_enroll_debug_mode` | bool | `false` | Отчёт об изменениях |
| `proxmox_vm_enroll_peers` | dict | `{}` | sources со списком IPv4 и services с портами tcp и/или udp |
| `proxmox_vm_enroll_peers_only` | bool | false | Добавить только полный набор разрешений к базовой политике работающей VM |

В обычном режиме допускает уже установленный полный набор правил, но не добавляет его при первом запуске. Режим peers_only требует существующую VM с закреплённым ключом, точное совпадение исходной или итоговой политики, iptables-save и свободные адреса по arping перед добавлением. Меняет только <VMID>.fw. Перед IN DROP добавляет /32 для каждой пары адреса и сервиса, проверяет компиляцию и цепочку tap, при сбое пытается вернуть исходную политику. Не запускает VM и не меняет SSH. Check не проверяет применение новых правил в ядре.

## Использование

```yaml
- hosts: hypervisor
  become: true
  vars_files: [../VARS/secrets.yml]
  roles:
    - role: proxmox_vm_enroll
      vars:
        proxmox_vm_enroll_target_host: application
        proxmox_vm_enroll_controller_host: automation
        proxmox_vm_enroll_admin_host: workstation
        proxmox_vm_enroll_ui_port: 443
```
