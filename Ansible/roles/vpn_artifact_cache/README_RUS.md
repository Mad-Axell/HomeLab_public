# vpn_artifact_cache

Загружает один проверенный HTTPS-дистрибутив на Proxmox через временный маршрут pfSense.

## Требования и изменения

Запуск на pfSense с правами UID 0 и PHP pfSense, SSH к PVE с правами root. Узел PVE должен иметь ansible_host, ansible_user, ansible_password, ansible_python_interpreter и proxmox.type=host, классический pve-firewall с политикой proxmox_host_firewall, Python 3.11+, systemd, curl и модули Perl PVE. Необходимы проверенный адрес CDN, именованный шлюз и правило WAN. Секреты самой роли не нужны. На pfSense создаётся /var/run/ansible-artifact-lease.php, в config.xml добавляется временная пара route-to/block по точным IPv4 и TCP443 с откатом в always и страховочным таймером 840 секунд. На PVE временное правило удаляется в finally, с повторной проверкой. Изменения PVE при аварии узла требуют ручной проверки. Загрузка фиксирует адрес только на время curl, проверяет TLS и SHA256. Кэш /var/cache/ansible-artifacts по SHA256, частичный файл .part может остаться для продолжения.

## Проверка

Check mode проверяет параметры и кэш, прогнозирует размещение помощника. Реальные фильтры, загрузка и их откат требуют apply. Diff не показывает runtime правил. Тег debug выводит только результат. Обработчиков нет.

## Переменные

| Вход | Тип | Default | Назначение |
|---|---|---|---|
| `vpn_artifact_cache_node` | str | `null` | Имя узла PVE в inventory |
| `vpn_artifact_cache_url` | str | `null` | HTTPS URL установщика |
| `vpn_artifact_cache_checksum` | str | `null` | Ожидаемая SHA256 |
| `vpn_artifact_cache_address` | str | `null` | Проверенный IPv4 CDN этого запуска |
| `vpn_artifact_cache_interface` | str | `null` | Идентификатор входного интерфейса pfSense |
| `vpn_artifact_cache_gateway` | str | `null` | Имя VPN-шлюза pfSense |
| `vpn_artifact_cache_anchor` | str | `null` | Описание имеющегося WAN-правила |
| `vpn_artifact_cache_debug_mode` | bool | `false` | Отчёт об изменениях |

## Использование

```yaml
- hosts: firewall
  gather_facts: false
  roles:
    - role: vpn_artifact_cache
      vars:
        vpn_artifact_cache_node: hypervisor
        vpn_artifact_cache_url: "{{ approved_url }}"
        vpn_artifact_cache_checksum: "{{ release_sha256 }}"
        vpn_artifact_cache_address: "{{ verified_ipv4 }}"
        vpn_artifact_cache_interface: lan
        vpn_artifact_cache_gateway: VPN_GW
        vpn_artifact_cache_anchor: Web updates
```
