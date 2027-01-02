# base_update_debian

Роль обновляет индекс APT и установленные пакеты Debian отдельным шагом от установки прикладных пакетов.

## Что делает

- Обновляет индекс APT с указанным сроком актуальности кэша.
- Выполняет обновление установленных пакетов выбранным режимом APT.

## Требования

- Debian/Ubuntu с собранными Ansible facts.
- `become: true`.

## Изменяемые ресурсы

- Packages: все установленные пакеты могут быть обновлены.
- Files: индекс APT в `/var/lib/apt/lists`.
- Автоматический режим требует systemd и штатных источников безопасности Debian или Ubuntu. Устанавливает `unattended-upgrades`, пишет `/etc/apt/apt.conf.d/99zz-ansible-security`, включает и запускает `apt-daily.timer` и `apt-daily-upgrade.timer`.
- Заменяет списки разрешённых источников только для автоматической установки. Допускаются исправления безопасности текущего выпуска. Автоперезагрузка отключена. Перезапуски служб при обновлении пакетов возможны. Проверить `apt-config dump` и `unattended-upgrade --dry-run` в госте. Check mode не подтверждает доставку обновлений. Тег `debug` выводит сводку при изменениях и включённой отладке.

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `base_update_debian_debug_mode` | boolean | no | `false` | Показывает сводку об изменении. |
| `base_update_debian_cache_valid_time` | integer | no | `86400` | Срок актуальности индекса APT в секундах. |
| `base_update_debian_upgrade_mode` | string | no | `"dist"` | Режим APT: `safe`, `full` или `dist`. |
| `base_update_debian_upgrade_packages` | boolean | no | `true` | Разово обновить установленные пакеты. |
| `base_update_debian_security_auto` | boolean | no | `false` | Включить ежедневные исправления безопасности. false оставляет политику без изменений. |

## Использование

```yaml
---
- name: Update Debian host
  hosts: debian_hosts_group
  become: true
  roles:
    - role: base_update_debian
      vars:
        base_update_debian_security_auto: true
```

## Check mode и diff mode

`ansible.builtin.apt` поддерживает `--check`; содержательный diff для обновления пакетов не выводится.

## Зависимости

- None.
