# debian_offline_packages

Устанавливает недостающие пакеты Debian 13 amd64 без внешнего доступа гостя.

## Требования и изменения

На контроллере нужны Debian 13 amd64 с актуальным архивным keyring, Python 3, APT, доступ к подписанным репозиториям Debian и свободное место в /var/tmp. На госте нужны Python 3, tar, APT, dpkg-query, root и /var/tmp. Из inventory используется обязательный общий список install_packages_names. Секреты не нужны. Роль считывает статус dpkg, создаёт временное состояние APT на контроллере и передаёт гостю архив проверенных зависимостей. APT запрещено скачивать или удалять пакеты на госте. Изменяются пакеты и их зависимости. Каталоги обоих временных наборов удаляются в always. Уже установленные пакеты самостоятельно не обновляются.

## Проверка

Check mode только вычисляет недостающие пакеты. План зависимостей и diff содержимого пакетов недоступны. Debug сообщает о изменении по тегу debug. Обработчиков нет.

## Переменные

| Вход | Тип | Default | Назначение |
|---|---|---|---|
| `debian_offline_packages_packages` | list | `[]` | Дополнительные пакеты гостя |
| `debian_offline_packages_debug_mode` | bool | `false` | Отчёт об установке |
| `debian_offline_packages_sources` | list | `
  - "deb http://deb.debian.org/debian trixie main"
  - "deb http://deb.debian.org/debian-security trixie-security main"` | Источники Debian с проверкой подписей APT |

## Использование

```yaml
- hosts: isolated_debian
  become: true
  roles:
    - role: debian_offline_packages
      vars:
        debian_offline_packages_packages: [curl, jq]
```
