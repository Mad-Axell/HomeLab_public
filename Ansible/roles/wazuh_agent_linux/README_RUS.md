# wazuh_agent_linux

Готовит автономный Linux-агент с контролем целостности.

Только чистый автономный гость LXC Debian 13 amd64 с loopback,
root, фактами, systemd, python3-apt, xz-utils и зависимостями пакета
(включая lsb-release). Проверяет SHA-256 заранее подготовленного DEB
4.14.12-1, устанавливает его, заменяет /var/ossec/etc/ossec.conf целиком,
проверяет конфигурацию и отключает автозапуск. Только для испытаний.
Обработчик Restart wazuh-agent применяет изменения профиля.
При первой проверке без пакета пропускаются конфигурация и служба,
проверка демонов возможна только при применении.

Контроль метаданных SSH, PAM, sudo и учётных записей без отправки содержимого. Читает только тестовый syslog /var/log/wazuh-probe.log. Запуск и перезапуск требуют непустой /var/ossec/etc/client.keys, подготовленный отдельно. Менеджер ожидается на 127.0.0.1 TCP 1514.

Автоматическая регистрация и активное реагирование отключены. Секреты не передаются. Diff конфигурации скрыт. Тег debug показывает только сводки.

## Входы

- `wazuh_agent_linux_sandbox` (false) — явный допуск автономного гостя.
- `wazuh_agent_linux_deb` (null) — обязательный абсолютный путь DEB.
- `wazuh_agent_linux_sha256` — внутренняя сумма из defaults, не переопределять.
- `wazuh_agent_linux_debug_mode` (false) — сводки изменений.

## Пример

```yaml
- hosts: fixture
  gather_facts: true
  roles:
    - role: wazuh_agent_linux
      vars:
        wazuh_agent_linux_sandbox: true
        wazuh_agent_linux_deb: "/mnt/wazuh-agent.deb"
```
