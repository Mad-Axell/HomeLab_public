# nas_server

`nas_server_samba_reload_config_in_place` allows configuration updates without restarting Samba. `nas_server_samba_reload_config_in_place` позволяет перечитать конфигурацию без перезапуска Samba.
An individual share can explicitly choose Samba's temporary-directory behaviour. Для отдельной шары можно явно задать режим использования временных каталогов Samba.

## Русский

Публикует один каталог NAS по Samba и/или NFS на Debian. Cockpit и управление дисками не входят в роль.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Publishes one NAS directory through Samba and/or NFS on Debian. Cockpit and disk management are outside the role.

Full documentation: [README_ENG.md](README_ENG.md)

The `fence_shares` entry point applies surgical share containment. Точка входа `fence_shares` ограничивает доступ к указанным ресурсам.

Optional native mount checks use `nas_server_guard_mounts`. Опциональная защита монтирований использует `nas_server_guard_mounts`.
