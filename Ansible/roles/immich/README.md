# immich

Точка входа `native_fixture` проверяет вложенный Docker на отдельном LXC с синтетическим носителем.
The `native_fixture` entry point checks nested Docker in a separate LXC with synthetic storage.
На стенде проверяется остановка и повторное создание Compose-процесса при изменении метки носителя.
The fixture exercises stopping and recreating the Compose writer when its backing marker changes.
Отдельный прогон стенда проверяет API реального приложения с синтетическими изображениями.
An optional fixture run exercises the released application API with synthetic images.

Защищённый профиль запускает Immich через один контроллер и проверяет CIFS внутри контейнера.
The guarded profile uses one Compose controller and verifies CIFS inside the container.
Ревизия ML может быть закреплена под подготовленный кэш моделей.
The ML model revision can be pinned to match the staged cache.
Защищённый профиль может установить проверенный архив моделей в отдельный кэш.
The guarded profile can install a verified model archive into a dedicated cache.
Точка входа `bootstrap_admin` проверяет встроенного администратора и отдельного семейного пользователя.
The `bootstrap_admin` entry point verifies the native administrator and separate family user.

## Русский

Разворачивает Immich как проект Docker Compose v2 на хосте с уже установленным Docker: сервер и контейнер машинного обучения, база и расширения на внешнем PostgreSQL, очередь на внешнем Redis. Обратный прокси Traefik и монтирование фотохранилища вне задач роли.

Полная документация: [README_RUS.md](README_RUS.md)

Поддерживаются именованный пользователь Redis ACL и явный номер базы очередей.

## English

Deploys Immich as a Docker Compose v2 project on a host with Docker already installed: the server and the machine-learning container, a database and extensions on an external PostgreSQL, and a job queue on an external Redis. The Traefik reverse proxy and the photo storage mount are out of the role scope.

Full documentation: [README_ENG.md](README_ENG.md)

The role supports a named Redis ACL user and an explicit job database index.
