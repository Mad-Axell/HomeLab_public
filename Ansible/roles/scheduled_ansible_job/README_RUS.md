# scheduled_ansible_job

Роль поддерживает одну именованную ежедневную запись в crontab пользователя,
который её запускает. На контроллере нужны cron и доступная этому пользователю
команда.

| Переменная | По умолчанию | Назначение |
| --- | --- | --- |
| `scheduled_ansible_job_name` | `null` | Обязательное уникальное имя записи. |
| `scheduled_ansible_job_command` | `null` | Обязательная команда оболочки. |
| `scheduled_ansible_job_hour` | `"2"` | Час запуска по времени контроллера. |
| `scheduled_ansible_job_minute` | `"17"` | Минута запуска. |
| `scheduled_ansible_job_debug_mode` | `false` | Сообщает об изменении через тег `debug`. |

Пример:

```yaml
roles:
  - role: scheduled_ansible_job
    vars:
      scheduled_ansible_job_name: "Validate inventory"
      scheduled_ansible_job_command: "/path/to/ansible-inventory -i /path/to/hosts.yml --graph"
```

Check mode и diff показывают изменения записи. Команда при этом не выполняется.
