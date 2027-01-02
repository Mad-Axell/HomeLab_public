# base_apparmor

Проверяет AppArmor и фильтр seccomp PID 1 в LXC.

## Действия и ресурсы

Проверяет границу через systemd-detect-virt. На хосте читает параметр enabled модуля AppArmor. В LXC проверяет именованную метку enforce в /proc/1/attr/current и Seccomp 2 в /proc/1/status. При отсутствии данных или изоляции останавливает запуск. Не загружает профили, не меняет службы и файлы. Контроль PID 1 не доказывает покрытие каждого дочернего процесса.

## Требования

Linux, systemd, доступ к procfs в LXC или sysfs на хосте. Нужны собранные факты и become. Внешних секретов и дополнительных коллекций нет.

## Переменные

| Имя | Тип | По умолчанию | Назначение |
|---|---|---|---|
| `base_apparmor_scope` | string | `null` | Обязательное значение host или lxc |

## Пример

```yaml
---
- name: Inspect Linux controls
  hosts: linux_group
  gather_facts: true
  become: true
  roles:
    - role: base_apparmor
      vars:
        base_apparmor_scope: "lxc"
```

## Check / diff

В `--check --diff` чтение выполняется без изменений. Прогноз файлов ограничен возможностями модулей. Чувствительное содержимое в отчёт не включается.
