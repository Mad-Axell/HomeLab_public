# whisper_webui

Роль разворачивает [Whisper-WebUI](https://github.com/jhj0517/Whisper-WebUI) —
веб-интерфейс распознавания речи в текст поверх faster-whisper с инференсом на
CPU. В HomeLab роль применяется к LXC `stt` (`172.25.40.204`) на pve-main;
интерфейс публикуется через Traefik как `stt.dragons-nest.home.arpa`.

## Что делает

- Ставит системные пакеты: `git`, `ffmpeg`, `rubberband-cli`, Python и
  инструментарий сборки.
- Создаёт системную учётную запись и каталог данных `/opt/whisper-webui-data`
  (модели и результаты — вне версионированного дерева).
- Скачивает tarball релиза Whisper-WebUI в `/opt/Whisper-WebUI-<version>` и
  переключает на него симлинк `/opt/whisper-webui`.
- Исправляет `requirements.txt`: удаляет wheel-индекс PyTorch (его хост
  `download-r2.pytorch.org` недоступен из WAN лаборатории) и закрепляет
  git+-зависимости на проверенных коммитах
  (`whisper_webui_pinned_git_deps`), чтобы pip-прогон был идемпотентен.
- Скачивает CPU-сборки `torch`/`torchaudio` через CloudFront-фронт
  `download.pytorch.org` и ставит их локальными wheel-файлами до запуска
  requirements-прогона.
- Форк `jhj0517-whisper` ставится из локального клона
  `/opt/whisper-webui-build` с пропатченным `setup.py`: его
  `exec()`/`locals()`-чтение версии несовместимо с Python 3.13 (PEP 667), а
  `pkg_resources` требует `setuptools<81` в сборочном окружении
  (`PIP_CONSTRAINT`).
- Дописывает в `requirements.txt` пины `av>=11,<16` (в PyAV 16+ удалён параметр
  `metadata_errors` из `av.open`, который вызывает faster-whisper) и
  `matplotlib` (нужен импортам pyannote, апстрим его не объявляет).
- Собирает venv и ставит Python-зависимости (PyTorch CPU, faster-whisper,
  gradio, pyannote, UVR).
- Патчит `modules/diarize/diarize_pipeline.py`: возвращает `torch.load`
  `weights_only=False` — чекпойнты pyannote 3.3.x содержат pickle-объекты,
  которые torch 2.6+ по умолчанию отвергает; модели грузятся из доверенных
  репозиториев pyannote по аутентифицированному HTTPS, что соответствует
  модели доверия torch<2.6.
- При `whisper_webui_diarize_merge: true` патчит
  `modules/diarize/diarizer.py`: соседние сегменты одного спикера склеиваются
  в абзацные блоки до простановки `SPEAKER_XX|`, поэтому txt/srt возвращаются
  уже слитыми.
- Рендерит `configs/default_parameters.yaml` (предвыбранные модель, язык, VAD,
  токен диаризации) и systemd-юнит `whisper-webui.service`.
- Ставит `/usr/local/bin/whisper-merge-speakers`: пост-обработка диализированного
  txt — склеивает последовательные строки одного `SPEAKER_XX` в абзацы и пишет
  `<имя>_merged.txt` рядом с исходником (`whisper-merge-speakers file.txt`).
- Предзагружает перечисленные модели faster-whisper в общий каталог данных.
- Управляет состоянием сервиса; перезапуск — через handler.

## Требования

- Целевая ОС: Debian (проверяется assert; развёртывание лаборатории — Debian 13).
- `become: true`; `become_user` используется для предзагрузки моделей (sudo
  ставится ролью `base_install_packages` раньше в playbook).
- Доступ хоста в интернет: tarball с GitHub, пакеты pip, модели с Hugging Face.
- Секреты передаются только именами переменных из `VARS/secrets.yml`.

## Изменяемые ресурсы

- Packages: `git`, `ffmpeg`, `rubberband-cli`, `python3`, `python3-dev`,
  `python3-venv`, `python3-packaging`, `build-essential`, `ca-certificates`
- Files: `/opt/Whisper-WebUI-<version>/`, симлинк `/opt/whisper-webui`,
  `/opt/whisper-webui-data`, `requirements.txt` внутри дерева,
  `configs/default_parameters.yaml`, `/etc/systemd/system/whisper-webui.service`
- Services: `whisper-webui`
- Users/groups: системная учётная запись `stt` (по умолчанию)
- Firewall/API objects: none

## Переменные

| Variable | Type | Required | Default | Description |
| --- | --- | --- | --- | --- |
| `whisper_webui_debug_mode` | bool | no | `false` | Debug-вывод после изменений. |
| `whisper_webui_version` | string | no | `"1.0.8"` | Выпуск Whisper-WebUI без ведущей `v`. |
| `whisper_webui_download_url` | string | no | GitHub tarball | URL архива релиза. |
| `whisper_webui_release_dir` | string | no | `/opt/Whisper-WebUI-<version>` | Каталог распакованного выпуска. |
| `whisper_webui_pinned_git_deps` | dict | no | см. defaults | Коммиты для git+-зависимостей; пересматривать при обновлении версии. |
| `whisper_webui_whisper_fork_commit` | string | no | `19724431…` | Закреплённый коммит форка jhj0517-whisper. |
| `whisper_webui_build_root` | string | no | `"/opt/whisper-webui-build"` | Каталог пропатченного клона форка. |
| `whisper_webui_build_constraints` | string | no | `"setuptools<81"` | Содержимое `PIP_CONSTRAINT`-файла сборки. |
| `whisper_webui_install_root` | string | no | `"/opt/whisper-webui"` | Симлинк на каталог выпуска. |
| `whisper_webui_data_root` | string | no | `"/opt/whisper-webui-data"` | Модели и результаты вне дерева релиза. |
| `whisper_webui_system_user` | string | no | `"stt"` | Системная учётная запись сервиса. |
| `whisper_webui_packages` | list | no | см. defaults | Системные пакеты. |
| `whisper_webui_torch_wheels` | list | no | torch/torchaudio 2.8.0+cpu, torchvision 0.23.0+cpu | CPU-сборки PyTorch ({package, version}), ставятся из файлов через CloudFront-фронт. |
| `whisper_webui_torch_wheel_base_url` | string | no | `https://download.pytorch.org/whl/cpu/` | Базовый URL фронта индекса wheel-файлов PyTorch. |
| `whisper_webui_server_name` | string | no | `"0.0.0.0"` | Адрес прослушивания Gradio. |
| `whisper_webui_server_port` | int | no | `7860` | Порт Gradio. |
| `whisper_webui_root_path` | string | no | `""` | Публичный подпуть за прокси. |
| `whisper_webui_allowed_paths` | string/empty | no | `{{ data_root }}/outputs` | Каталог, добавляемый в `allowed_paths` Gradio для отдачи файлов результата. |
| `whisper_webui_diarize_merge` | bool | no | `true` | Склейка подряд идущих сегментов одного спикера в абзацы (патч diarizer.py). |
| `whisper_webui_auth_user_var` | string/null | no | `null` | Имя переменной с логином basic-auth; оба или ни одного. |
| `whisper_webui_auth_password_var` | string/null | no | `null` | Имя переменной с паролем basic-auth. |
| `whisper_webui_default_model` | string | no | `"large-v3-turbo"` | Предвыбранная модель faster-whisper. |
| `whisper_webui_default_language` | string | no | `"Russian"` | Предвыбранный язык распознавания. |
| `whisper_webui_default_file_format` | string | no | `"SRT"` | Предвыбранный формат выдачи. |
| `whisper_webui_vad_filter` | bool | no | `true` | Предвыбор фильтра Silero VAD. |
| `whisper_webui_diarization_token_var` | string/null | no | `null` | Имя переменной с HF-токеном для pyannote. |
| `whisper_webui_preload_models` | list | no | `["large-v3-turbo"]` | Модели для предзагрузки при развёртывании. |
| `whisper_webui_model_repos` | dict | no | `{large-v3-turbo: mobiuslabsgmbh/…}` | Переопределение репозитория HF по имени модели (проверка идемпотентности). |
| `whisper_webui_hf_endpoint` | string/empty | no | `""` | `HF_ENDPOINT` сервиса и предзагрузчика (зеркало, если CDN HF недоступен). |
| `whisper_webui_cpu_threads` | int | no | `4` | `OMP_NUM_THREADS` для инференса. |
| `whisper_webui_service_state` | string | no | `"started"` | Устойчивое состояние сервиса. |
| `whisper_webui_service_enabled` | bool | no | `true` | Автозапуск сервиса. |

## Использование

```yaml
---
- name: Install Whisper-WebUI
  hosts: stt
  become: true
  vars_files:
    - ../VARS/secrets.yml
  roles:
    - role: whisper_webui
      vars:
        whisper_webui_cpu_threads: 8
        whisper_webui_auth_user_var: vault_whisper_webui_admin_user
        whisper_webui_auth_password_var: vault_whisper_webui_admin_password
```

## Check mode и diff mode

Роль в целом работает с `--check --diff`: пакеты, каталоги, шаблоны и сервис
отчитываются о прогнозируемых изменениях. Ограничения:

- `unarchive` и `command` (venv, предзагрузка моделей) в check mode пропускаются
  без выполнения — это внешние загрузки, прогнозировать их нельзя.
- Шаблоны с секретами и юнит записываются с `no_log`/`diff: false`, поэтому diff
  по ним не показывается.

## Зависимости

- None. В playbook роль идёт после `base_install_packages` и `base_set_locale`.

## Примечания

- Basic-auth пароль передаётся аргументом командной строки и виден в списке
  процессов на хосте; юнит при этом читаем только root. Это барьер на случай,
  настоящая граница доступа — Traefik + Keycloak.
- Диаризация (pyannote) требует HF-токен с принятыми условиями моделей
  `pyannote/speaker-diarization-3.1` и `pyannote/segmentation-3.0`; без
  `whisper_webui_diarization_token_var` функция в UI не работает.
- Wheel-индекс PyTorch в `requirements.txt` удаляется: `download-r2.pytorch.org`
  недоступен из WAN лаборатории, а `torch`/`torchaudio` ставятся из локальных
  CPU-wheel-файлов, скачанных через CloudFront-фронт `download.pytorch.org`.
- При обновлении `whisper_webui_version` сверить и перезакрепить коммиты в
  `whisper_webui_pinned_git_deps` и шаблон `default_parameters.yaml` с апстримом.
- Сервис публикуется отдельно через Traefik как `stt.dragons-nest.home.arpa`;
  маршрут и Host Override на pfSense настраиваются вне этой роли.

## Офлайн-проверка в песочнице

Подключите `tasks_from: sandbox` на узле Proxmox с существующим изолированным
пулом и кэшированным шаблоном Debian с Python 3.13. В `whisper_webui_sandbox`
задайте `vmid`, `pool`, `owner`, `ttl` (1–24 часа), `storage`, `template`
(идентификатор тома), `bundle` (абсолютный путь на контроллере) и `sha256` архива.
В архиве нужны `manifest.json` с SHA-256, модель CTranslate2 в `model/`,
зафиксированные Python wheels, включая pip и faster-whisper 1.2.1 и PyAV 16.1.0, в `wheels/`
и синтетический русский `fixture.wav`. Контрольная фраза задана в пробе.
`whisper_webui_debug_mode: true` показывает результат без транскрипта.

Остальные гости песочницы должны быть остановлены. Проба запускается в
непривилегированном госте с 4 GiB RAM без сети и общих томов, проверяет
отказ без модели и транскрипцию, затем выключает гостя. Срок аренды виден
в Proxmox. В check mode оценивается доставка архива без запуска гостя.
