type Avail = { [date: string]: number };
type User = { name: string; avail: Avail };
type Model = { seq: number; users: { [id: string]: User } };

const id = localStorage.getItem("id") ?? crypto.randomUUID();
localStorage.setItem("id", id);

let model: Model = { seq: 0, users: {} };
// Own state as last seen from the server, kept to restore it after a server restart.
let mine: User = JSON.parse(localStorage.getItem("mine") ?? '{"name":"","avail":{}}');
let ws: WebSocket;
let state: "CONNECTING" | "WAIT_STATE" | "RESTORING" | "SYNCED" | "RESYNC" | "DISCONNECTED" = "DISCONNECTED";

const nameInput = document.getElementById("name") as HTMLInputElement;
const cal = document.getElementById("cal") as HTMLTableElement;

function send(msg: object): void {
  ws.send(JSON.stringify(msg));
}

function isEmpty(u: User): boolean {
  return u.name === "" && Object.values(u.avail).every((v) => v === 0);
}

function ensureUser(uid: string): User {
  return (model.users[uid] ??= { name: "", avail: {} });
}

function iso(d: Date): string {
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

function days(): Date[] {
  const t = new Date();
  return Array.from({ length: 42 }, (_, i) => new Date(t.getFullYear(), t.getMonth(), t.getDate() + i));
}

function render(): void {
  const me = ensureUser(id);
  if (document.activeElement !== nameInput) nameInput.value = me.name;
  cal.innerHTML = "";
  let row: HTMLTableRowElement | null = null;
  for (const [i, d] of days().entries()) {
    if (i % 7 === 0) row = cal.insertRow();
    const date = iso(d);
    const own = me.avail[date] ?? 0;
    const count = Object.values(model.users).filter((u) => (u.avail[date] ?? 0) > 0).length;
    const cell = row!.insertCell();
    cell.className = "v" + own;
    cell.textContent = `${d.getDate()}/${d.getMonth() + 1} (${count})`;
    cell.onclick = () => {
      if (state === "SYNCED") send({ type: "set_avail", date, value: (own + 1) % 3 });
    };
  }
}

// States and transitions follow the client state machine in api.md.
function onMessage(msg: any): void {
  if (msg.type === "state") {
    const serverHasNone = !msg.users[id] || isEmpty(msg.users[id]);
    if (state === "WAIT_STATE" && serverHasNone && !isEmpty(mine)) {
      // The server rejects dates outside its window, and saved votes may be older than that.
      const avail: Avail = {};
      for (const d of days()) if (iso(d) in mine.avail) avail[iso(d)] = mine.avail[iso(d)];
      send({ type: "put_state", name: mine.name, avail });
      state = "RESTORING";
      return;
    }
    model = { seq: msg.seq, users: msg.users };
    state = "SYNCED";
  } else if (msg.type === "update") {
    if (state !== "SYNCED") return;
    if (msg.seq !== model.seq + 1) {
      send({ type: "sync" });
      state = "RESYNC";
      return;
    }
    const u = ensureUser(msg.id);
    if ("name" in msg) u.name = msg.name;
    else u.avail[msg.date] = msg.value;
    model.seq = msg.seq;
  } else {
    return;
  }
  mine = ensureUser(id);
  localStorage.setItem("mine", JSON.stringify(mine));
  render();
}

function connect(): void {
  state = "CONNECTING";
  // Same address the page came from, so it works behind proxies and https (wss).
  const url = new URL(".", location.href);
  url.protocol = url.protocol.replace("http", "ws");
  ws = new WebSocket(url);
  ws.onopen = () => {
    send({ type: "hello", id });
    state = "WAIT_STATE";
  };
  ws.onmessage = (e) => onMessage(JSON.parse(e.data));
  ws.onclose = () => {
    state = "DISCONNECTED";
    setTimeout(connect, 1000);
  };
}

nameInput.onchange = () => {
  if (state === "SYNCED") send({ type: "set_name", name: nameInput.value });
};
render();
connect();
