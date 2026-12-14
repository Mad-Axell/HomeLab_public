# step_ca_issue

Issues a server certificate on a smallstep step-ca host through the JWK
provisioner and drops the material into `/etc/step-ca/out/<service>/` for
service playbooks to fetch.

Выдаёт серверный сертификат на хосте smallstep step-ca через
JWK-провижионер и складывает материал в `/etc/step-ca/out/<service>/`,
откуда его забирают сервисные playbook.

- Русская документация: [README_RUS.md](README_RUS.md)
- English documentation: [README_ENG.md](README_ENG.md)
