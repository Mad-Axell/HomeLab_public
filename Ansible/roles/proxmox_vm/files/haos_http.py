"""Configure and confirm the native HAOS HTTP settings over loopback."""

import asyncio
import json
import sys

from aiohttp import ClientError, ClientSession, ClientTimeout, ClientWSTimeout


async def post(session, url, field, payload):
    async with session.post(url, **{field: payload}, allow_redirects=False) as response:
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
            return response.status == 200 and isinstance(await response.json(), list)
    except (ClientError, TimeoutError):
        return False


async def configure(current_port, wanted_port, credentials):
    current = f"http://127.0.0.1:{current_port}"
    wanted = f"http://127.0.0.1:{wanted_port}"
    async with ClientSession(timeout=ClientTimeout(total=8), trust_env=False) as session:
        if current == wanted and await healthy(session, wanted):
            return
        tokens = await login(session, current, credentials)
        token = tokens["access_token"]
        try:
            status = await websocket_call(session, current, token, {"type": "http/config"})
            if status["pending"] is not None:
                raise RuntimeError("A separate Core HTTP configuration trial is already pending")
            config = dict(status["stable"] or status["default"])
            config["server_port"] = wanted_port
            await websocket_call(session, current, token, {"type": "http/config/configure", "config": config})
            for _ in range(24):
                if await healthy(session, wanted):
                    break
                await asyncio.sleep(2)
            else:
                raise RuntimeError("Core did not serve its auth providers on the documented new port")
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
