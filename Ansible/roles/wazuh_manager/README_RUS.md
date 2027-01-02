# wazuh_manager

Запускает автономный менеджер Wazuh для проверки правил.

Только чистый автономный гость KVM Debian 13 amd64 с loopback,
root, фактами, systemd, python3-apt, xz-utils и зависимостями пакета
(включая lsb-release). Проверяет SHA-256 заранее подготовленного DEB
4.14.12-1, устанавливает его, заменяет /var/ossec/etc/ossec.conf целиком,
проверяет конфигурацию и отключает автозапуск. Только для испытаний.
Обработчик Restart wazuh-manager применяет изменения профиля.
При первой проверке без пакета пропускаются конфигурация и служба,
проверка демонов возможна только при применении.

Слушает события на 127.0.0.1 TCP 1514, пишет alerts.json от уровня 3. Встроенные правила, без Indexer и Dashboard. API пакета изолирован границей VM.

Автоматическая регистрация и активное реагирование отключены. Секреты не передаются. Diff конфигурации скрыт. Тег debug показывает только сводки.

## Входы

- `wazuh_manager_sandbox` (false) — явный допуск автономного гостя.
- `wazuh_manager_deb` (null) — обязательный абсолютный путь DEB.
- `wazuh_manager_sha256` — внутренняя сумма из defaults, не переопределять.
- `wazuh_manager_debug_mode` (false) — сводки изменений.

## Пример

```yaml
- hosts: fixture
  gather_facts: true
  roles:
    - role: wazuh_manager
      vars:
        wazuh_manager_sandbox: true
        wazuh_manager_deb: "/mnt/wazuh-manager.deb"
```
