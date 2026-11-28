# AGENTS.md

Meetup date planner. Functional spec: `spec.md` (source of truth for behavior).
One-off project: optimize for **small, simple, reviewable code**. Do not add documentation, abstractions, or extensibility.

## Layout

```
server/server.py     # whole backend, single file
client/index.html    # loads dist/main.js
client/main.ts       # whole frontend, single file
client/tsconfig.json
```

Keep it to these files unless a file exceeds ~300 lines.

## Stack

- Server: Python 3.11+, `websockets` (the only third-party dependency), asyncio. Serves both the WebSocket and the client files (`index.html`, `dist/main.js`) on port 8765.
- Client: TypeScript compiled with `tsc` (only dev dependency). No framework, no bundler, no runtime dependencies. Plain DOM APIs.
- No database, no persistence, no auth (see spec).

## Rules

1. Prefer the standard library and built-ins. Adding a dependency requires a strong reason.
2. No classes where a dict, dataclass, or function suffices.
3. No config files, env vars, logging frameworks, or CLI parsing beyond a hardcoded port constant.
4. No comments that restate code. Comment only non-obvious decisions (e.g. why a resync is triggered).
5. No tests, docs, or READMEs unless asked.
6. Straight-line code over clever code. Short functions, no premature generalization.
7. Fail loudly: no defensive try/except that hides errors. Ignore malformed messages by closing the connection.
8. Type-annotate Python function signatures and use TypeScript `strict` mode.

## Protocol

See `api.md` (source of truth for messages, sequence numbers, errors). Do not deviate from it without updating it.

## Server behavior

- One in-memory dict `users: dict[str, User]` and one `seq: int`.
- On `hello`: register the id if new, then send `state`.
- On each change message: mutate state, increment `seq`, broadcast `update` to all connected sockets.
- Validate only what is needed to avoid corrupting state (date in range, value in 0..2).

## Client behavior

- Local model: `{seq, users}`. The view is a pure function of the model; re-render fully on every change (6 weeks is tiny).
- Clicking a cell **only sends** `set_avail` (next value = (current + 1) % 3, starting at 0). It never edits the local model. The view changes only when the server's `update` arrives.
- Calendar: next 6 weeks, week rows, each cell shows the user's own color plus a count of users with value 1 or 2.
- Name input sends `set_name` on change.
- Reconnect on close and re-send `hello`.

## Workflow

- Build client: `cd client && npx tsc`
- Run server: `python server/server.py`, open http://localhost:8765/
- After any change, run both and manually load the page in two browser tabs to verify votes appear in both.
- Keep diffs small and focused; do not refactor unrelated code.
