# base_apparmor

Проверяет AppArmor и фильтр seccomp PID 1 в LXC.

## Действия и ресурсы

Проверяет границу через systemd-detect-virt. На хосте читает параметр enabled модуля AppArmor. Для LXC делегирует чтение родительскому PVE. Через lxc-info определяет PID init, проверяет внешний профиль lxc-VMID_ в режиме enforce и Seccomp 2 по procfs хоста. При смене PID проверка отклоняется. При отсутствии данных или изоляции останавливает запуск. Не загружает профили, не меняет службы и файлы. Контроль PID 1 не доказывает покрытие каждого дочернего процесса.

## Требования

Linux, systemd, доступ к procfs на PVE или sysfs на хосте. Нужны собранные факты и become. Внешних секретов и дополнительных коллекций нет.

## Переменные

| Имя | Тип | По умолчанию | Назначение |
|---|---|---|---|
| `base_apparmor_scope` | string | `null` | Обязательное значение host или lxc |
| `base_apparmor_node` | string | `null` | Для LXC обязателен PVE alias с доступом через become |
| `base_apparmor_vmid` | integer | `null` | Для LXC обязателен VMID проверяемого гостя |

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
        base_apparmor_node: "{{ hostvars[inventory_hostname].proxmox.node }}"
        base_apparmor_vmid: "{{ hostvars[inventory_hostname].proxmox.vmid }}"
```

## Check / diff

В `--check --diff` чтение выполняется без изменений. Прогноз файлов ограничен возможностями модулей. Чувствительное содержимое в отчёт не включается.
