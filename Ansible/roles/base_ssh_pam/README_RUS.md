# base_ssh_pam

Проверяет SSH, PAM и состояние службы Wazuh. Изменения входа разделены.

## Действия и ресурсы

report читает sshd -T, проверяет common-auth в sshd и sudo, сообщает локальное состояние агента без регистрации. ssh пишет /etc/ssh/sshd_config.d/00-ansible-access.conf с резервной копией. Ограничивает MaxAuthTries четырьмя, запрещает пустые пароли, X11 и пользовательское окружение, задаёт VERBOSE. Проверяет итоговый sshd -T до вызова обработчика Apply verified SSH policy. Для активной самостоятельной службы с CanReload=yes используется reload. При активации единственным активным ssh.socket с Accept=no, Triggers=ssh.service и KillMode=process перезапускается только ssh.service. Возможна краткая пауза новых подключений. При неизвестной схеме роль останавливается до записи. Проверка файлов не гарантирует работу обработчика, при его отказе требуется восстановление с консоли. При отклонении возвращает прежний файл или удаляет новый. Для Match проверяйте конкретные подключения отдельно. pam добавляет в /etc/pam.d/sshd только optional pam_faildelay.so с запросом задержки 3 секунды для ошибок PAM. Существующую задержку сохраняет. Резервирует файл. Проверяйте второй вход до завершения исходного сеанса. Не меняет пароли, ключи, общие правила PAM или sudo. Проверочный режим не подтверждает вход или перечитывание службы.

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

## Автономное испытание

Только `tasks_from: sandbox` через community.proxmox.proxmox_pct_remote. Нужен изолированный непривилегированный Debian 13 LXC с одним lo, root через PCT, собранные факты, AppArmor и seccomp, systemd, OpenSSH с PAMServiceName и базовым фрагментом этой роли, Python 3, sudo с политикой base_sudo, pamtester, pam_faillock и pam_pwquality со словарём. Предварительно проверить границу контейнера и доступ. Оба дополнительных входа имеют тип string и default null. base_ssh_pam_test_user — специально созданный локальный пользователь с единственным ! в поле пароля shadow, без дополнительных групп, ключей и прав sudo. Использовать только одноразовую запись, её пароль будет заменён и затем сброшен в заблокированное состояние. base_ssh_pam_quality_module — абсолютный путь к доверенному pam_pwquality.so под контролем root.

Изолированный PAM-сервис sandbox-access проверяет минимум 14 символов, три класса, три отказа за 300 секунд и блокировку парольной проверки на 60 секунд. Проверяет отказ, сброс отдельного счётчика из консоли и автоматический возврат после повторной блокировки с ожиданием 62 с. Слушатели запускаются временными службами systemd. Маркер audit-send-errors-N сообщает число ошибок отправки pam_faillock в Linux Audit. PASS относится к функциональным проверкам и локальному журналу. Доставку в Audit и Wazuh проверять отдельно. Временный sshd на loopback переходит на ключ после успешного входа. Установка ограничений sudo проверяется по разрешению id -u, отказу id -g и отсутствию кеша. Локальный журнал проверяется с курсора. Одноразовые ключ, пароль и разрешение создаются только внутри гостя. Очистка в finally удаляет временные /etc/pam.d/sandbox-access, /etc/sudoers.d/81-sandbox-access и данные испытания в /run. Остаются журнал, служебный файл блокировки и записи об изменении тестового пароля. При принудительном прерывании проверить эти пути и блокировку пользователя через консоль. Общая политика входа остаётся прежней. В check mode выполняются только проверки окружения. Временные действия не считаются постоянными изменениями. Тег debug даёт сводку без содержимого журнала.

```yaml
- name: Test offline access
  hosts: offline_fixture
  tasks:
    # Validate a disposable user after checking the console.
    # Проверяем одноразового пользователя после проверки консоли.
    - name: Test the independent listener
      ansible.builtin.import_role:
        name: base_ssh_pam
        tasks_from: sandbox
      vars:
        base_ssh_pam_recovery_confirmed: true
        base_ssh_pam_test_user: "probe"
        base_ssh_pam_quality_module: "/usr/lib/x86_64-linux-gnu/security/pam_pwquality.so"
```
