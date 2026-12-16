# scheduled_ansible_job

The role manages one named daily entry in the executing user's crontab.
It requires cron and a complete command executable by that user.

| Variable | Default | Purpose |
| --- | --- | --- |
| `scheduled_ansible_job_name` | `null` | Required unique entry name. |
| `scheduled_ansible_job_command` | `null` | Required complete shell command. |
| `scheduled_ansible_job_hour` | `"2"` | Start hour in the controller time zone. |
| `scheduled_ansible_job_minute` | `"17"` | Start minute. |
| `scheduled_ansible_job_debug_mode` | `false` | Report a changed entry with the `debug` tag. |

Example:

```yaml
roles:
  - role: scheduled_ansible_job
    vars:
      scheduled_ansible_job_name: "Validate inventory"
      scheduled_ansible_job_command: "/path/to/ansible-inventory -i /path/to/hosts.yml --graph"
```

Check mode and diff preview the entry. They do not execute the command.
