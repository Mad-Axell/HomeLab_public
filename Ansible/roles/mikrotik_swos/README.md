# mikrotik_swos

Пустой пароль допустим только в check mode по явному разрешению.
An empty password requires explicit opt-in and check mode.

## Русский

Роль декларативно настраивает MikroTik CSS326 под классическим SwOS через парольный HTTP Digest с Ansible-контроллера, без SSH к коммутатору, создаёт обязательный `.swb` backup перед реальным исправлением drift и получает реальное состояние портов/VLAN только от вызывающего проекта.

Полная документация: [README_RUS.md](README_RUS.md)

## English

The role declaratively configures MikroTik CSS326 switches as classic SwOS devices over password-protected HTTP Digest from the Ansible controller, without SSH access to the switches, creates a mandatory `.swb` backup before real drift remediation, and receives real port/VLAN state only from the calling project.

Full documentation: [README_ENG.md](README_ENG.md)
