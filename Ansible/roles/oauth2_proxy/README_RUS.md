# Роль oauth2_proxy

Устанавливает зафиксированный выпуск oauth2-proxy с GitHub и запускает его
под выделенной системной учётной записью как OIDC-гейт для Traefik
forwardAuth. Секреты (client secret, cookie secret) пишутся в файл
окружения 0600 и передаются только именем переменной.

## Что делает

- Проверяет вход: семейство Debian, issuer URL, redirect URL, cookie domain
  и имена двух секретных переменных.
- Создаёт системные `oauth2-proxy` user/group и `/etc/oauth2-proxy`.
- Скачивает `oauth2-proxy-v<version>.linux-<arch>.tar.gz`, распаковывает
  бинарник в `/opt/oauth2-proxy-v<version>/` и линкует в
  `/usr/local/bin/oauth2-proxy`; маркер версии в `/etc/oauth2-proxy/`
  делает обновления идемпотентными.
- Рендерит `oauth2-proxy.cfg` (провайдер keycloak-oidc, upstream
  `static://202`, `set_xauthrequest`, PKCE S256, secure-cookie на
  cookie domain, groups-claim, опциональный `allowed_groups`).
- Рендерит `oauth2-proxy.env` (0600) с `OAUTH2_PROXY_CLIENT_SECRET` и
  `OAUTH2_PROXY_COOKIE_SECRET`.
- Ставит упрочнённый systemd-юнит и проверяет `GET /ping` на слушателе.

## Требования

- Debian-подобная цель.
- Исходящий HTTPS до github.com.
- OIDC issuer должен быть достижим и доверен по TLS — на флоте корень
  внутреннего CA уже раздаёт роль `base_trust_ca`.

## Управляемые ресурсы

- `/opt/oauth2-proxy-v<version>/oauth2-proxy` и
  `/usr/local/bin/oauth2-proxy`.
- `/etc/oauth2-proxy/{oauth2-proxy.cfg,oauth2-proxy.env,.installed-version}`.
- systemd-юнит `oauth2-proxy.service`; системная запись `oauth2-proxy`.

## Переменные

См. таблицу в [README_ENG.md](README_ENG.md); состав и типы полностью
совпадают. Для локального upstream можно включить передачу access token
(`oauth2_proxy_pass_access_token`) и отключить его выдачу через auth endpoint
(`oauth2_proxy_set_xauthrequest`). Сроки обновления и хранения cookie задают
`oauth2_proxy_cookie_refresh` и `oauth2_proxy_cookie_expire`.

## Секретные внешние входы

Указываются только по имени; playbook подключает `VARS/secrets.yml`:

- переменная, названная `oauth2_proxy_client_secret_var`;
- переменная, названная `oauth2_proxy_cookie_secret_var`.

## Handlers

- `Restart oauth2-proxy` — при изменении конфига, env-файла или юнита.

## Пример

См. [README_ENG.md](README_ENG.md) — пример идентичен.

## Ограничения

- Только cookie-сессии; Redis-хранилище сессий не моделируется.
- Один глобальный `allowed_groups` — раздельные группы по маршрутам
  требуют второго экземпляра со своим портом и конфигом.
- Check mode пропускает распаковку, запуск и перезапуск, а на чистом
  хосте также файлы, которым нужна ещё не созданная учётная запись.
- `oauth2_proxy_trusted_proxy_ips` перечисляет прокси, от которых
  принимаются forwarded-заголовки. Пустой список использует значения
  oauth2-proxy по умолчанию.

`oauth2_proxy_cookie_name` задаёт отдельное имя cookie. `oauth2_proxy_binary_path` по умолчанию равен `/usr/local/bin/oauth2-proxy`. Для дополнительного экземпляра задайте отдельные пути бинарника, конфигурации, релиза и маркера версии, а также имя unit и пользователя.
