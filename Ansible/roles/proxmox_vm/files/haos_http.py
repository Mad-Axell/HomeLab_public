"""Configure and confirm the native HAOS HTTP settings over loopback."""

import asyncio
import json
import sys

import socket

from aiohttp import ClientError, ClientSession, ClientTimeout, ClientWSTimeout


async def post(session, url, field, payload, headers=None):
    async with session.post(url, **{field: payload}, headers=headers, allow_redirects=False) as response:
        if response.status != 200:
            raise RuntimeError(f"Local authentication operation failed ({response.status})")
        return await response.json()


async def login(session, base, credentials):
    client_id = base + "/"
    data = {"client_id": client_id, "redirect_uri": client_id, "handler": ["homeassistant", None]}
    flow = await post(session, base + "/auth/login_flow", "json", data)
    result = await post(session, base + "/auth/login_flow/" + flow["flow_id"], "json",
                        {"client_id": client_id, **credentials})
    if result.get("type") != "create_entry":
        raise RuntimeError("The enrollment owner requires interactive authentication")
    return await post(session, base + "/auth/token", "data",
                      {"grant_type": "authorization_code", "code": result["result"], "client_id": client_id})


async def websocket_call(session, base, token, message):
    timeout = ClientWSTimeout(ws_receive=8, ws_close=2)
    async with session.ws_connect(base + "/api/websocket", timeout=timeout) as socket:
        if (await socket.receive_json())["type"] != "auth_required":
            raise RuntimeError("Unexpected Core WebSocket authentication handshake")
        await socket.send_json({"type": "auth", "access_token": token})
        if (await socket.receive_json())["type"] != "auth_ok":
            raise RuntimeError("Core rejected the temporary enrollment session")
        await socket.send_json({"id": 1, **message})
        result = await socket.receive_json()
        if not result.get("success"):
            code = result.get("error", {}).get("code", "unknown")
            raise RuntimeError(f"Core rejected {message['type']} ({code})")
        return result.get("result")


async def healthy(session, base):
    try:
        async with session.get(base + "/auth/providers", allow_redirects=False) as response:
            if response.status != 200:
                return False
            body = await response.json()
            providers = body.get("providers") if isinstance(body, dict) else body
            return isinstance(providers, list) and bool(providers)
    except (ClientError, TimeoutError):
        return False


async def finish_initial_setup(session, base, token, wanted_port):
    headers = {"Authorization": "Bearer " + token}
    async with session.get(base + "/api/onboarding", allow_redirects=False) as response:
        if response.status == 404:
            return False
        if response.status != 200:
            raise RuntimeError("Core onboarding state is unavailable")
        steps = {step["step"]: step["done"] for step in await response.json()}
    if not steps.get("user"):
        raise RuntimeError("The initial owner has not been enrolled")
    if all(steps.values()):
        return False

    endpoint = base + "/api/onboarding/"
    if not steps.get("core_config"):
        await post(session, endpoint + "core_config", "json", {}, headers)
        # Native setup can create these online entries before the UI is configured.
        # Remove only the new default entries to preserve the lab's local-only profile.
        online = {"google_translate", "met", "radio_browser"}
        for _ in range(5):
            await asyncio.sleep(1)
            async with session.get(base + "/api/config/config_entries/entry", headers=headers,
                                   allow_redirects=False) as response:
                if response.status != 200:
                    raise RuntimeError("Could not verify the default integration entries")
                entries = await response.json()
            for entry in entries:
                if entry["domain"] in online:
                    async with session.delete(base + "/api/config/config_entries/entry/" + entry["entry_id"],
                                              headers=headers, allow_redirects=False) as response:
                        if response.status not in (200, 404):
                            raise RuntimeError("Could not retire a default online integration")

    if not steps.get("analytics"):
        await post(session, endpoint + "analytics", "json", {}, headers)
    if not steps.get("integration"):
        await post(session, endpoint + "integration", "json",
                   {"client_id": base + "/", "redirect_uri": base + "/"}, headers)
    for _ in range(15):
        if wanted_port_is_free(wanted_port):
            return True
        await asyncio.sleep(1)
    raise RuntimeError("The Core legacy listener is still active")


def wanted_port_is_free(port):
    with socket.socket() as test_socket:
        test_socket.settimeout(1)
        return test_socket.connect_ex(("127.0.0.1", port)) != 0


async def retire_previous_setup_sessions(session, base, token, wanted_port):
    client_ids = {"http://127.0.0.1:80/", f"http://127.0.0.1:{wanted_port}/"}
    sessions = await websocket_call(session, base, token, {"type": "auth/refresh_tokens"})
    old = [item for item in sessions if not item["is_current"] and item["client_id"] in client_ids]
    for item in old:
        await websocket_call(session, base, token,
                             {"type": "auth/delete_refresh_token", "refresh_token_id": item["id"]})
    if old:
        print("SESSIONS_RETIRED", flush=True)


async def configure(current_port, wanted_port, credentials):
    current = f"http://127.0.0.1:{current_port}"
    wanted = f"http://127.0.0.1:{wanted_port}"
    async with ClientSession(timeout=ClientTimeout(total=8), trust_env=False) as session:
        print("STAGE_AUTH", flush=True)
        tokens = await login(session, current, credentials)
        token = tokens["access_token"]
        try:
            print("STAGE_SESSIONS", flush=True)
            await retire_previous_setup_sessions(session, current, token, wanted_port)
            if current == wanted and sys.argv[3] == "stable":
                return
            print("STAGE_ONBOARDING", flush=True)
            await finish_initial_setup(session, current, token, wanted_port)
            print("STAGE_SETTINGS", flush=True)
            status = await websocket_call(session, current, token, {"type": "http/config"})
            pending = status["pending"]
            if pending is None:
                # The read API includes trial metadata that the write schema does not accept.
                metadata = {"created_at", "error", "error_message"}
                config = {name: value for name, value in (status["stable"] or status["default"]).items()
                          if name not in metadata}
                config["server_port"] = wanted_port
                print("STAGE_BIND", flush=True)
                try:
                    await websocket_call(session, current, token, {"type": "http/config/configure", "config": config})
                except (ClientError, TimeoutError, TypeError):
                    # Core can close the socket while restarting. Only read-back can confirm that the write applied.
                    print("STAGE_RESTART", flush=True)
            elif pending.get("server_port") != wanted_port or pending.get("error"):
                raise RuntimeError("A separate or failed Core HTTP configuration trial is pending")

            for _ in range(24):
                if await healthy(session, wanted):
                    break
                await asyncio.sleep(2)
            else:
                raise RuntimeError("Core did not serve its auth providers on the documented new port")
            print("STAGE_CONFIRM", flush=True)
            status = await websocket_call(session, wanted, token, {"type": "http/config"})
            if status["pending"] is None or status["pending"].get("server_port") != wanted_port:
                raise RuntimeError("The live listener does not match the requested Core configuration trial")
            await websocket_call(session, wanted, token, {"type": "http/config/promote"})
            print("CONFIG_UPDATED", flush=True)
        finally:
            revoke_url = wanted if await healthy(session, wanted) else current
            async with session.post(revoke_url + "/auth/revoke", data={"token": tokens["refresh_token"]},
                                    allow_redirects=False) as response:
                if response.status != 200:
                    raise RuntimeError("Core token revocation requires verification")
            async with session.get(revoke_url + "/api/", headers={"Authorization": "Bearer " + token},
                                   allow_redirects=False) as response:
                if response.status != 401:
                    raise RuntimeError("Core did not reject the revoked access token")


if __name__ == "__main__":
    try:
        asyncio.run(configure(int(sys.argv[1]), int(sys.argv[2]), json.load(sys.stdin)))
    except (ClientError, KeyError, RuntimeError, TimeoutError, ValueError) as error:
        sys.exit(str(error))
