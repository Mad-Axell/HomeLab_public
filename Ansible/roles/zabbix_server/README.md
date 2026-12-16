# zabbix_server

Installs the Zabbix server and its web frontend against an external PostgreSQL,
loads the schema in one transaction, and replaces the password Zabbix ships with.
It supports separate listener addresses and verified PostgreSQL TLS.

Роль может ограничить адреса веб-интерфейса и сервера, а также проверять
сертификат PostgreSQL. Схема загружается одной транзакцией.

- [English documentation](README_ENG.md)
- [Русская документация](README_RUS.md)
