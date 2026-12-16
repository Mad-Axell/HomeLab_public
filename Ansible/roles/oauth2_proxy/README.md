# oauth2_proxy

Устанавливает oauth2-proxy как OIDC-гейт для Traefik forwardAuth
(провайдер keycloak-oidc, cookie-сессии, groups-claim и список доверенных прокси).
Полная документация
[README_RUS.md](README_RUS.md).

Installs oauth2-proxy as an OIDC gate for Traefik forwardAuth
(keycloak-oidc provider, cookie sessions, groups claim and trusted proxy addresses).
Full documentation [README_ENG.md](README_ENG.md).

Supports access-token forwarding to a private upstream without returning the token from the auth endpoint.

Локальный проверяющий upstream может получать access token без его публикации в ответе auth endpoint.

Supports isolated service instances. Поддерживаются отдельные экземпляры.
