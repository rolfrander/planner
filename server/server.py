import asyncio
import json
from datetime import date, timedelta
from pathlib import Path

import websockets
from websockets.asyncio.server import ServerConnection, serve
from websockets.datastructures import Headers
from websockets.http11 import Request, Response

PORT = 8765

users: dict[str, dict] = {}
seq = 0
clients: set[ServerConnection] = set()


def valid_dates() -> set[str]:
    today = date.today()
    return {(today + timedelta(days=i)).isoformat() for i in range(42)}


def check(ok: bool) -> None:
    if not ok:
        raise ValueError("invalid input")


def check_name(name: object) -> str:
    check(isinstance(name, str) and len(name) <= 50)
    return name


def check_value(value: object) -> int:
    check(type(value) is int and 0 <= value <= 2)
    return value


def check_date(d: object) -> str:
    check(isinstance(d, str) and d in valid_dates())
    return d


def check_avail(avail: object) -> dict[str, int]:
    check(isinstance(avail, dict))
    return {check_date(d): check_value(v) for d, v in avail.items()}


def state_msg() -> str:
    return json.dumps({"type": "state", "seq": seq, "users": users})


def handle(ws: ServerConnection, uid: str | None, msg: object) -> str | None:
    """Applies one message; returns the (possibly new) user id."""
    global seq
    check(isinstance(msg, dict))
    kind = msg.get("type")
    if kind == "hello":
        new_id = msg.get("id")
        check(isinstance(new_id, str))
        users.setdefault(new_id, {"name": "", "avail": {}})
        asyncio.ensure_future(ws.send(state_msg()))
        return new_id
    check(uid is not None)
    if kind == "sync":
        asyncio.ensure_future(ws.send(state_msg()))
    elif kind == "set_name":
        users[uid]["name"] = check_name(msg.get("name"))
        seq += 1
        out = json.dumps({"type": "update", "seq": seq, "id": uid, "name": users[uid]["name"]})
        websockets.broadcast(clients, out)
    elif kind == "set_avail":
        d, v = check_date(msg.get("date")), check_value(msg.get("value"))
        users[uid]["avail"][d] = v
        seq += 1
        out = json.dumps({"type": "update", "seq": seq, "id": uid, "date": d, "value": v})
        websockets.broadcast(clients, out)
    elif kind == "put_state":
        users[uid] = {"name": check_name(msg.get("name")), "avail": check_avail(msg.get("avail"))}
        seq += 1
        websockets.broadcast(clients, state_msg())
    else:
        check(False)
    return uid


async def serve_client(ws: ServerConnection) -> None:
    uid = None
    clients.add(ws)
    try:
        async for raw in ws:
            try:
                uid = handle(ws, uid, json.loads(raw))
            except ValueError:  # includes JSON decode errors
                await ws.close(1008)
                return
    finally:
        clients.discard(ws)


CLIENT = Path(__file__).parent.parent / "client"
# Fixed list instead of mapping paths to files, so nothing outside these can be requested.
FILES = {"/": ("index.html", "text/html"), "/dist/main.js": ("dist/main.js", "text/javascript")}


def serve_file(ws: ServerConnection, request: Request) -> Response | None:
    if request.headers.get("Upgrade", "").lower() == "websocket":
        return None
    if request.path not in FILES:
        return ws.respond(404, "Not found\n")
    name, ctype = FILES[request.path]
    body = (CLIENT / name).read_bytes()
    return Response(200, "OK", Headers({"Content-Type": ctype, "Content-Length": str(len(body))}), body)


async def main() -> None:
    async with serve(serve_client, "0.0.0.0", PORT, process_request=serve_file):
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
