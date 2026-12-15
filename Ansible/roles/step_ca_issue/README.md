# step_ca_issue

Issues a server certificate on a smallstep step-ca host through the JWK
provisioner and drops the material into `/etc/step-ca/out/<service>/` for
service playbooks to fetch.
Check mode measures an existing certificate's lifetime without issuing a certificate.

Выдаёт серверный сертификат на хосте smallstep step-ca через
JWK-провижионер и складывает материал в `/etc/step-ca/out/<service>/`,
откуда его забирают сервисные playbook.
Check mode проверяет срок существующего сертификата без выпуска нового.

- Русская документация: [README_RUS.md](README_RUS.md)
- English documentation: [README_ENG.md](README_ENG.md)
