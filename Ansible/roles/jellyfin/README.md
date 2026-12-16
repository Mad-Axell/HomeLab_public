# jellyfin

`media_verifier` проверяет носитель на хосте или в госте.
`media_verifier` checks the backing on the host or in the guest.
На Proxmox проверка сопровождается зависимостью от монтирования.
On Proxmox the verifier supports a guest dependency on the mount.
`convert_lxc` converts an existing LXC with a verified rollback archive.
`convert_lxc` преобразует существующий LXC с проверенным архивом для отката.

`bootstrap_owner` configures the initial native administrator via localhost and verifies logout. Точка входа `bootstrap_owner` настраивает первого администратора через localhost и проверяет завершение сеанса.

Опционально роль подключает зашифрованную CIFS-медиатеку только для чтения и проверяет её при запуске и во время работы. The optional encrypted CIFS library is mounted read-only and checked at startup and during operation.

## Русский

Устанавливает медиа-сервер Jellyfin из официального APT-репозитория `repo.jellyfin.org`, ставит VAAPI-пакеты для аппаратного транскодирования и даёт сервисному пользователю доступ к `/dev/dri` через группы `render`/`video`. Пути медиа передаются входной переменной.

Полная документация: [README_RUS.md](README_RUS.md)

## English

Installs the Jellyfin media server from the official `repo.jellyfin.org` APT repository, installs VAAPI packages for hardware transcoding and grants the service user `/dev/dri` access via the `render`/`video` groups. Media paths are supplied as a role input.

Full documentation: [README_ENG.md](README_ENG.md)
