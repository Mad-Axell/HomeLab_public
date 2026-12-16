"""Verify the released Immich API on synthetic storage in the networkless guest."""

import hashlib
import json
from pathlib import Path
import secrets
import socket
import struct
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
import zlib

from __main__ import ROOT, command, wait_for


SERVICES = ("server", "machine-learning", "postgres", "valkey")
API = "http://127.0.0.1:2283/api"


def load_images(env):
    source = ROOT / "images"
    expected_names = dict(zip(SERVICES, ("immich-server.tar", "immich-machine-learning.tar",
                                        "immich-fixture-postgres.tar", "immich-fixture-valkey.tar"), strict=True))
    expected_hashes = dict(reversed(line.split()) for line in (source / "SHA256SUMS").read_text().splitlines())
    assert set(expected_hashes) == set(expected_names.values()), "Unexpected OCI archives in the manifest"
    aliases = {}
    for service, archive in expected_names.items():
        path = source / archive
        with path.open("rb") as file:
            assert hashlib.file_digest(file, "sha256").hexdigest() == expected_hashes[archive]
        result = command("docker", "load", "--input", str(path), env=env, timeout=100)
        loaded = next(line.rsplit(": ", 1)[1] for line in result.stdout.splitlines()
                      if line.startswith(("Loaded image: ", "Loaded image ID: ")))
        aliases[service] = f"homelab-immich-fixture-{service}:verified"
        command("docker", "tag", loaded, aliases[service], env=env)
    return aliases


def request(url, body=None, token=None, content_type="application/json"):
    headers = {"User-Agent": "Immich HomeLab synthetic mobile API fixture"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        headers["Content-Type"] = content_type
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
    try:
        with urlopen(Request(url, data=body, headers=headers), timeout=12) as result:
            return result.status, result.read()
    except HTTPError as error:
        return error.code, b""
    except (TimeoutError, URLError):
        return 0, b""


def synthetic_png(seed):
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))

    width = height = 96
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for x in range(width):
            rows.extend(((x * 3 + seed) % 256, (y * 3) % 256, ((x + y) * 2) % 256))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">2I5B", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def upload(token, seed):
    boundary = secrets.token_hex(18)
    body = bytearray()
    for name in ("fileCreatedAt", "fileModifiedAt"):
        body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n2026-01-01T10:00:00Z\r\n'.encode())
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="assetData"; filename="synthetic.png"\r\n'
                'Content-Type: image/png\r\n\r\n'.encode())
    body.extend(synthetic_png(seed))
    body.extend(f"\r\n--{boundary}--\r\n".encode())
    status, data = request(f"{API}/assets", bytes(body), token, f"multipart/form-data; boundary={boundary}")
    assert status in (200, 201), f"Immich rejected the synthetic upload with HTTP {status}"
    asset = json.loads(data)["id"]
    wait_for(lambda: request(f"{API}/assets/{asset}/thumbnail", token=token)[0] == 200,
             65, "Immich did not generate the synthetic thumbnail")
    return asset


def compose_config(images, root, media, pg_secret, app_secret, queue_secret):
    redis_conf = root / "valkey.conf"
    redis_conf.write_text(f"bind 127.0.0.1\nuser default off\n"
                          f"user fixture on >{queue_secret} ~* &* +@all\n", encoding="ascii")
    services = {name: {"image": img, "network_mode": "host", "restart": "no", "pull_policy": "never"}
                for name, img in images.items()}
    services["postgres"]["environment"] = {"POSTGRES_PASSWORD": pg_secret,
                                           "POSTGRES_INITDB_ARGS": "--data-checksums"}
    services["valkey"].update(command=["valkey-server", "/config/fixture.conf"],
                              volumes=[f"{redis_conf}:/config/fixture.conf:ro"])
    services["machine-learning"]["environment"] = {
        "HF_HUB_OFFLINE": "1", "MACHINE_LEARNING_HOST": "127.0.0.1",
    }
    services["server"].update(
        extra_hosts=["immich-machine-learning:127.0.0.1"],
        environment={"DB_HOSTNAME": "127.0.0.1", "DB_USERNAME": "fixture",
                     "DB_PASSWORD": app_secret, "DB_DATABASE_NAME": "fixture",
                     "REDIS_HOSTNAME": "127.0.0.1", "REDIS_USERNAME": "fixture", "REDIS_PASSWORD": queue_secret,
                     "REDIS_DBINDEX": "2", "IMMICH_ALLOW_SETUP": "true", "IMMICH_HOST": "127.0.0.1",
                     "IMMICH_TELEMETRY_INCLUDE": "none"},
        volumes=[{"type": "bind", "source": str(media), "target": "/data", "bind": {"create_host_path": False}}],
    )
    return {"services": services}


def prove_application(env, root):
    interfaces = {name for _, name in socket.if_nameindex()}
    assert interfaces == {"lo"}, f"Unexpected interfaces in the application fixture: {interfaces}"
    images = load_images(env)
    pg_secret, app_secret, queue_secret, admin_secret = (secrets.token_hex(24) for _ in range(4))
    with tempfile.TemporaryDirectory(prefix="application-", dir="/mnt/immich") as data:
        project = root / "application.yml"
        project.touch(mode=0o600)
        project.write_text(json.dumps(compose_config(images, root, Path(data), pg_secret, app_secret, queue_secret)))
        compose = ["docker", "compose", "-p", "immich-application-fixture", "-f", str(project)]

        def run(*args, **kwargs):
            return command(*compose, *args, env=env, **kwargs)

        def sql(statement, database="postgres"):
            return run("exec", "-T", "postgres", "psql", "-XAt", "-U", "postgres",
                       "-v", "ON_ERROR_STOP=1", "-d", database, "-c", statement).stdout.strip()

        try:
            run("up", "-d", "postgres", "valkey", "machine-learning", timeout=90)
            wait_for(lambda: run("exec", "-T", "postgres", "pg_isready", "-h", "127.0.0.1",
                                 "-U", "postgres", check=False).returncode == 0,
                     75, "The fixture PostgreSQL did not reach TCP readiness")
            sql(f"CREATE ROLE fixture LOGIN PASSWORD '{app_secret}' NOSUPERUSER NOCREATEDB NOCREATEROLE")
            sql("CREATE DATABASE fixture OWNER fixture")
            sql("CREATE EXTENSION IF NOT EXISTS vchord CASCADE; CREATE EXTENSION IF NOT EXISTS earthdistance CASCADE",
                "fixture")
            wait_for(lambda: request("http://127.0.0.1:3003/ping")[0] == 200,
                     60, "The offline Immich ML service did not reach HTTP readiness")
            print("PASS the pinned Immich ML container reached HTTP readiness", flush=True)
            run("up", "-d", "server")
            wait_for(lambda: request(f"{API}/server/ping")[0] == 200,
                     120, "The native Immich server did not reach HTTP readiness")
            public_tables = sql("SELECT count(*) FROM pg_tables WHERE schemaname='public' AND tableowner='fixture'",
                                "fixture")
            assert int(public_tables) > 10, "The non-superuser Immich account did not migrate the application database"
            print("PASS native Immich completed migrations with a non-superuser database account", flush=True)
            credentials = {"email": "fixture@localhost.invalid", "password": admin_secret}
            status, _ = request(f"{API}/auth/admin-sign-up", credentials | {"name": "Synthetic fixture"})
            assert status in (200, 201), f"First administrator setup returned HTTP {status}"
            status, session = request(f"{API}/auth/login", credentials)
            assert status in (200, 201), f"Native mobile API login returned HTTP {status}"
            token = json.loads(session)["accessToken"]
            assert request(f"{API}/users/me", token=token)[0] == 200, "The API session did not authenticate"
            asset = upload(token, 17)
            assert request(f"{API}/assets/{asset}", token=token)[0] == 200, "The uploaded asset was not indexed"
            print("PASS native mobile API login, upload, indexing and thumbnail", flush=True)
            run("stop", "valkey")
            run("start", "valkey")
            upload(token, 71)
            print("PASS the application processed a new upload after queue reconnection", flush=True)
            status, _ = request(f"{API}/auth/logout", {}, token)
            assert status in (200, 201, 204), f"Native logout returned HTTP {status}"
            assert request(f"{API}/users/me", token=token)[0] == 401, "Logout left the native session active"
            print("PASS the native session was revoked after logout", flush=True)
        except Exception as error:
            logs = run("logs", "--no-color", "--tail", "18", check=False).stdout
            for value in (pg_secret, app_secret, queue_secret, admin_secret):
                logs = logs.replace(value, "[redacted]")
            raise RuntimeError(f"{error}\n{logs}") from error
        finally:
            run("down", "-v", "--timeout", "8", timeout=70)
