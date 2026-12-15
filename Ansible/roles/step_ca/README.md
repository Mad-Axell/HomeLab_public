# step_ca

Импортирует подписанный промежуточный CA и запускает Smallstep с проверкой
цепочки и списком разрешённых SAN. SHA-256 пакетов проверяется до установки.
Check mode проверяет комплект и допускает ещё не созданную системную учётную запись.
[Подробности](README_RUS.md)

Imports a signed intermediate CA and runs Smallstep with chain validation
and a SAN allowlist. It verifies package SHA-256 digests before installation.
Check mode verifies the bundle before the service account exists.
[Full documentation](README_ENG.md)
