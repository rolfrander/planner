# Client-server API

Transport: a single WebSocket at the same address the page was loaded from (`ws://` or `wss://`; the server listens on port 8765). Every message is one JSON object with a `type` field. The same port serves the client over plain HTTP (`/` and `/dist/main.js`); there is no other HTTP API.

## Types

- `id`: opaque string chosen by the client (e.g. `crypto.randomUUID()`), stored in localStorage. Identifies a user across reconnects.
- `date`: ISO string `YYYY-MM-DD`.
- `value`: integer availability: `0` = no (red), `1` = maybe (orange), `2` = yes (green).
- `name`: string, max 50 characters, may be empty.
- `avail`: object `{date: value}`. A missing date means `0`.
- `user`: `{"name": name, "avail": avail}`.
- Valid dates: the 42 days starting at the server's current local date (today through today+41). Any other date is an error.

## Server state

- `users: {id: user}` — kept for the lifetime of the server process, also while a user is disconnected.
- `seq: int` — global change counter, starts at 0.

## Client → server

| type | fields | effect |
|---|---|---|
| `hello` | `id` | Must be the first message. Creates the user (`name: ""`, empty `avail`) if `id` is new. Server replies with `state` to this client only. No `seq` change. |
| `set_name` | `name` | Sets the user's name. |
| `set_avail` | `date`, `value` | Sets availability for one date. |
| `put_state` | `name`, `avail` | Replaces the user's whole state. Used by a client to restore its local state, e.g. after a server restart. |
| `sync` | — | Server replies with `state` to this client only. No `seq` change. |

Each of `set_name`, `set_avail`, `put_state` increments `seq` by exactly 1 and is then broadcast (see below), even if the value did not change.

## Server → client

### `state` — complete sync

```json
{"type": "state", "seq": 17, "users": {"<id>": {"name": "Ann", "avail": {"2026-12-01": 2}}}}
```

Contains all users, including the receiving client. The client replaces its whole local model and sets its `seq` to the one given.

### `update` — incremental sync

Sent to **all** connected clients, including the sender.

```json
{"type": "update", "seq": 18, "id": "<id>", "name": "Ann"}
{"type": "update", "seq": 19, "id": "<id>", "date": "2026-12-01", "value": 1}
```

- `set_name` → `update` with `id` and `name`.
- `set_avail` → `update` with `id`, `date`, `value`.
- `put_state` → there is no incremental form; the server broadcasts a `state` message with the new `seq` to **all** clients instead.

An update for an `id` the client does not know creates that user (`name: ""`, empty `avail`) before applying.

## Sequence numbers

- A client keeps `seq` from the last `state` or `update` it applied.
- On `update` with `seq == local seq + 1`: apply it. Otherwise: ignore it and send `sync`.
- On `state`: always apply, no seq check.
- `hello` and `sync` never change `seq` and are never broadcast. So when a new user connects, other clients don't hear about it until that user's first change (`set_name`, `set_avail` or `put_state`). That's fine because a new user has no name or votes to show.

## State machines

Transitions are written `event / action`. An event that a state does not list is invalid input for the server, and an ignored message for the client.

### Server, one per connection

```mermaid
stateDiagram-v2
    [*] --> NEW: connect
    NEW --> READY: hello
    READY --> READY: hello / sync / set_name / set_avail / put_state
    NEW --> CLOSED: anything else
    READY --> CLOSED: invalid input
    CLOSED --> [*]
```

| state | event | action | next |
|---|---|---|---|
| `NEW` | `hello(id)` | create user `id` if unknown; send `state` to this client | `READY(id)` |
| `NEW` | any other message | close 1008 | `CLOSED` |
| `READY(id)` | `hello(id2)` | as in `NEW` (the connection switches to `id2`) | `READY(id2)` |
| `READY(id)` | `sync` | send `state` to this client | `READY(id)` |
| `READY(id)` | `set_name` / `set_avail` | update user `id`; `seq += 1`; broadcast `update` | `READY(id)` |
| `READY(id)` | `put_state` | replace user `id`; `seq += 1`; broadcast `state` | `READY(id)` |
| `READY(id)` | invalid message | close 1008 | `CLOSED` |
| any | socket closed | stop sending to this client (user `id` is kept) | `CLOSED` |

`users` and `seq` are shared by all connections. Every change goes to all clients in `READY`, and all of them receive changes in the same order.

### Client

```mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> WAIT_STATE: open / send hello
    WAIT_STATE --> RESTORING: state, server lost my data / send put_state
    WAIT_STATE --> SYNCED: state / apply
    RESTORING --> SYNCED: state / apply
    SYNCED --> SYNCED: update in order / apply
    SYNCED --> RESYNC: update out of order / send sync
    RESYNC --> SYNCED: state / apply
    CONNECTING --> DISCONNECTED: close
    WAIT_STATE --> DISCONNECTED: close
    RESTORING --> DISCONNECTED: close
    SYNCED --> DISCONNECTED: close
    RESYNC --> DISCONNECTED: close
    DISCONNECTED --> CONNECTING: after 1 s
```

`mine` is the client's own user as last applied from the server, stored in localStorage. "Server lost my data" means the user for my `id` in the received `state` is empty (name `""`, no vote other than `0`), and `mine` is not empty. This happens after a server restart.

| state | event | action | next |
|---|---|---|---|
| `CONNECTING` | socket open | send `hello(id)` | `WAIT_STATE` |
| `WAIT_STATE` | `state`, server lost my data | send `put_state(mine)`, with dates outside the window removed; do not apply | `RESTORING` |
| `WAIT_STATE` | `state`, otherwise | apply | `SYNCED` |
| `RESTORING` | `state` | apply | `SYNCED` |
| `SYNCED` | `update`, `seq == local seq + 1` | apply | `SYNCED` |
| `SYNCED` | `update`, any other `seq` | send `sync` | `RESYNC` |
| `SYNCED` | `state` (from someone's `put_state`) | apply | `SYNCED` |
| `SYNCED` | user clicks a date | send `set_avail` with the next value; local model unchanged | `SYNCED` |
| `SYNCED` | user edits name | send `set_name`; local model unchanged | `SYNCED` |
| `RESYNC` | `state` | apply | `SYNCED` |
| any but `DISCONNECTED` | socket closed | start 1 s timer | `DISCONNECTED` |
| `DISCONNECTED` | timer fires | open socket | `CONNECTING` |

"Apply" means updating the local model, saving `mine` and re-rendering. `update` messages that arrive in `WAIT_STATE`, `RESTORING` or `RESYNC` are ignored. The `state` that ends those states replaces the whole model anyway.

## Errors

There are no error messages. On any invalid input (not JSON, unknown `type`, missing or ill-typed field, bad date or value, message before `hello`) the server closes the connection with code 1008. The client reconnects as usual.

## Admin page

`GET /admin` (plain HTTP, no auth) lists every user: name, first 8 characters of the id, number of yes and maybe votes, and the time of the last change. Each row has a delete link, `GET /admin?delete=<id>`. It removes the user, increments `seq`, broadcasts `state` to all clients and redirects back to `/admin`.

If the deleted user still has a tab open, that tab applies the `state` like any other, which leaves it with an empty user and saves that to `mine`, so nothing gets restored. Its next `set_name` or `set_avail` creates the user again.
