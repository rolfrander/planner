import asyncio
import html
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import parse_qs, quote

import websockets
from websockets.asyncio.server import ServerConnection, serve
from websockets.datastructures import Headers
from websockets.http11 import Request, Response

PORT = 8765

users: dict[str, dict] = {}
updated: dict[str, datetime] = {}  # last change per user, for the admin page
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
        if new_id not in users:
            users[new_id] = {"name": "", "avail": {}}
            updated[new_id] = datetime.now()
        asyncio.ensure_future(ws.send(state_msg()))
        return new_id
    check(uid is not None)
    if kind in ("set_name", "set_avail"):
        # The admin page may have deleted this user while its tab is still open.
        users.setdefault(uid, {"name": "", "avail": {}})
        updated[uid] = datetime.now()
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
        updated[uid] = datetime.now()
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
FILES = {
    "/": ("index.html", "text/html"),
    "/dist/main.js": ("dist/main.js", "text/javascript"),
    "/kebab.jpg": ("kebab.jpg", "image/jpeg"),
}


def admin(ws: ServerConnection, query: str) -> Response:
    """Lists all users; /admin?delete=<id> deletes one. No auth, like the rest of the app."""
    global seq
    delete = parse_qs(query).get("delete")
    if delete:
        if delete[0] in users:
            del users[delete[0]], updated[delete[0]]
            seq += 1
            websockets.broadcast(clients, state_msg())
        return Response(303, "See Other", Headers({"Location": "admin", "Content-Length": "0"}), b"")
    rows = ""
    for uid in sorted(users, key=lambda u: updated[u], reverse=True):
        avail = users[uid]["avail"].values()
        rows += (
            f"<tr><td>{html.escape(users[uid]['name']) or '<i>(no name)</i>'}</td><td><code>{html.escape(uid[:8])}</code></td>"
            f"<td>{sum(v == 2 for v in avail)}</td><td>{sum(v == 1 for v in avail)}</td>"
            f"<td>{updated[uid]:%Y-%m-%d %H:%M}</td><td><a href='admin?delete={quote(uid, safe="")}' "
            f"onclick='return confirm(\"Delete this session?\")'>delete</a></td></tr>"
        )
    body = (
        "<!doctype html><meta charset='utf-8'><title>Planner admin</title>"
        "<style>body{font-family:sans-serif;margin:24px}td,th{padding:4px 12px;text-align:left}</style>"
        "<h1>Sessions</h1><table><tr><th>Name</th><th>Id</th><th>Yes</th><th>Maybe</th><th>Last update</th><th></th></tr>"
        f"{rows}</table>"
    ).encode()
    return Response(200, "OK", Headers({"Content-Type": "text/html; charset=utf-8", "Content-Length": str(len(body))}), body)


def serve_file(ws: ServerConnection, request: Request) -> Response | None:
    if request.headers.get("Upgrade", "").lower() == "websocket":
        return None
    path, _, query = request.path.partition("?")
    if path == "/admin":
        return admin(ws, query)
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
