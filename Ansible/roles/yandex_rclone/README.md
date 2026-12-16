# yandex_rclone

## Русский

Роль поднимает одностороннее зеркало Яндекс.Диска через `rclone`: монтирует
SMB-шару как целевой каталог, ставит upstream-пакет rclone, пишет конфиг с
OAuth-приложением лаборатории и включает `systemd` таймер, запускающий прогон
`rclone sync` по расписанию. Проверка носителя работает до старта и во время синхронизации.

Полная документация: [README_RUS.md](README_RUS.md)

## English

This role sets up a one-way Yandex Disk mirror via `rclone`: it mounts an SMB
share as the target directory, installs the upstream rclone package, writes
the lab OAuth application configuration and enables a `systemd` timer that
runs a `rclone sync` pass on a schedule. The backing is verified before and during each pass.

Existing CIFS mounts with obsolete options require approval to reconnect. Для переподключения шары с устаревшими параметрами требуется подтверждение.
The mirror can limit requests to the cloud provider. Для зеркала можно ограничить частоту запросов к облаку.
A shorter temporary suffix can accommodate longer final names. Короткий суффикс временного файла позволяет сохранить длинное итоговое имя.
Explicit filename aliases preserve files that need shorter local names. Явные соответствия позволяют сохранить файлы под короткими локальными именами.

Full documentation: [README_ENG.md](README_ENG.md)
