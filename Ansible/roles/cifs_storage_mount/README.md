# cifs_storage_mount

Монтирует зашифрованную SMB-шару на Linux-хосте и проверяет её метку.
Mounts an encrypted SMB share on a Linux host and verifies its marker.
На Proxmox роль может проверять носитель перед каждым запуском гостя.
On Proxmox the role can verify the backing before each guest start.
The `install_probe` entry point installs the same verifier for an existing bind.
Точка входа `install_probe` устанавливает проверку для существующего bind.

[Русский](README_RUS.md) · [English](README_ENG.md)
