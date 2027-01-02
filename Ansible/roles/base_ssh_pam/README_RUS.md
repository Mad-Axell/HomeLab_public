# base_ssh_pam

Проверяет SSH, PAM и состояние службы Wazuh. Изменения входа разделены.

## Действия и ресурсы

report читает sshd -T, проверяет common-auth в sshd и sudo, сообщает локальное состояние агента без регистрации. ssh пишет /etc/ssh/sshd_config.d/00-ansible-access.conf с резервной копией. Ограничивает MaxAuthTries четырьмя, запрещает пустые пароли, X11 и пользовательское окружение, задаёт VERBOSE. Итоговый sshd -T проверяется до handler Reload verified SSH daemon. При отклонении возвращает прежний файл или удаляет новый. Для Match проверяйте конкретные подключения отдельно. pam добавляет в /etc/pam.d/sshd только optional pam_faildelay.so с запросом задержки 3 секунды для ошибок PAM. Существующую задержку сохраняет. Резервирует файл. Проверяйте второй вход до завершения исходного сеанса. Не меняет пароли, ключи, общие правила PAM или sudo. Проверочный режим не подтверждает вход или перечитывание службы.

## Требования

Debian или Ubuntu, OpenSSH Server, PAM, sudo и systemd. Для изменений нужны UsePAM yes, стандартные цепочки и проверенная консоль. Нужны собранные факты и become. Внешних секретов и дополнительных коллекций нет.

## Переменные

| Имя | Тип | По умолчанию | Назначение |
|---|---|---|---|
| `base_ssh_pam_mode` | string | `report` | Один из report, ssh, pam |
| `base_ssh_pam_recovery_confirmed` | boolean | `false` | Подтверждён независимый доступ для изменений |
| `base_ssh_pam_debug_mode` | boolean | `false` | Сводка с тегом debug |

## Пример

```yaml
---
- name: Inspect Linux controls
  hosts: linux_group
  gather_facts: true
  become: true
  roles:
    - role: base_ssh_pam
      vars:
        base_ssh_pam_mode: "report"
```

## Check / diff

В `--check --diff` чтение выполняется без изменений. Прогноз файлов ограничен возможностями модулей. Чувствительное содержимое в отчёт не включается.
