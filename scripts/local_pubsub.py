import os, json, time, sqlite3, argparse
from pathlib import Path

DB_PATH = os.getenv("QUEUE_DB") or "./local_queue.db"
Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)

def _conn():
    con = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    return con

def init():
    con = _conn()
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS messages(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            topic TEXT NOT NULL,
            payload TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            visible_at REAL NOT NULL,
            attempts INTEGER NOT NULL DEFAULT 0,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )
        """
    )
    con.execute(
        """
        CREATE TABLE IF NOT EXISTS deadletters(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            orig_id INTEGER,
            topic TEXT NOT NULL,
            payload TEXT NOT NULL,
            attempts INTEGER NOT NULL,
            reason TEXT,
            failed_at REAL NOT NULL
        )
        """
    )
    con.close()

def publish(topic, payload: dict, delay_sec=0):
    init()
    now = time.time()
    con = _conn()
    con.execute(
        "INSERT INTO messages(topic,payload,status,visible_at,attempts,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
        (topic, json.dumps(payload), "queued", now + delay_sec, 0, now, now),
    )
    con.close()

def pull(topic, vt=30):
    init()
    now = time.time()
    con = _conn()
    cur = con.cursor()
    cur.execute("BEGIN IMMEDIATE")
    cur.execute(
        """
        SELECT id,payload,attempts FROM messages
        WHERE topic=? AND status IN ('queued','leased') AND visible_at<=?
        ORDER BY id ASC LIMIT 1
        """,
        (topic, now),
    )
    row = cur.fetchone()
    if not row:
        con.execute("COMMIT"); con.close(); return None
    mid, payload, attempts = row
    cur.execute(
        "UPDATE messages SET status='leased', visible_at=?, attempts=attempts+1, updated_at=? WHERE id=?",
        (now + vt, now, mid),
    )
    con.execute("COMMIT"); con.close()
    return {"id": mid, "payload": json.loads(payload), "attempts": attempts + 1}

def ack(mid: int):
    con = _conn()
    con.execute("DELETE FROM messages WHERE id=?", (mid,))
    con.close()

def nack(mid: int, delay_sec: int):
    now = time.time()
    con = _conn()
    con.execute(
        "UPDATE messages SET status='queued', visible_at=?, updated_at=? WHERE id=?",
        (now + delay_sec, now, mid),
    )
    con.close()

def to_dlq(mid: int, reason: str = None):
    con = _conn()
    cur = con.cursor()
    cur.execute("SELECT topic,payload,attempts FROM messages WHERE id=?", (mid,))
    row = cur.fetchone()
    if row:
        topic, payload, attempts = row
        cur.execute(
            "INSERT INTO deadletters(orig_id,topic,payload,attempts,reason,failed_at) VALUES(?,?,?,?,?,?)",
            (mid, topic, payload, attempts, reason, time.time()),
        )
    con.commit(); con.close()

# ---- DLQ helpers ----
def dlq_list(limit=20, include_payload=False):
    con = _conn()
    if include_payload:
        rows = list(con.execute("SELECT id,orig_id,topic,attempts,reason,payload FROM deadletters ORDER BY id DESC LIMIT ?", (limit,)))
    else:
        rows = list(con.execute("SELECT id,orig_id,topic,attempts,reason FROM deadletters ORDER BY id DESC LIMIT ?", (limit,)))
    con.close()
    return rows

def dlq_redrive_one(dlq_id: int, delay_sec=0):
    con = _conn()
    cur = con.cursor()
    cur.execute("SELECT topic,payload FROM deadletters WHERE id=?", (dlq_id,))
    row = cur.fetchone()
    if not row:
        con.close()
        raise ValueError(f"DLQ id {dlq_id} não encontrado")
    topic, payload = row
    now = time.time()
    cur.execute(
        "INSERT INTO messages(topic,payload,status,visible_at,attempts,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
        (topic, payload, "queued", now + delay_sec, 0, now, now),
    )
    cur.execute("DELETE FROM deadletters WHERE id=?", (dlq_id,))
    con.commit(); con.close()

def dlq_redrive_all(topic: str|None = None, limit: int = 100, delay_sec=0):
    con = _conn()
    cur = con.cursor()
    if topic:
        cur.execute("SELECT id FROM deadletters WHERE topic=? ORDER BY id ASC LIMIT ?", (topic, limit))
    else:
        cur.execute("SELECT id FROM deadletters ORDER BY id ASC LIMIT ?", (limit,))
    ids = [r[0] for r in cur.fetchall()]
    con.close()
    for i in ids:
        dlq_redrive_one(i, delay_sec=delay_sec)
    return ids

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)

    pub = sub.add_parser("publish")
    pub.add_argument("--topic", required=True)
    pub.add_argument("--data", help="JSON inline")
    pub.add_argument("--data-file", help="arquivo JSON")
    pub.add_argument("--path", help="atalho: publica {'path': <valor>}")

    get = sub.add_parser("pull")
    get.add_argument("--topic", required=True)
    get.add_argument("--vt", type=int, default=30)

    ak = sub.add_parser("ack")
    ak.add_argument("--id", type=int, required=True)

    nk = sub.add_parser("nack")
    nk.add_argument("--id", type=int, required=True)
    nk.add_argument("--delay", type=int, required=True)

    dlp = sub.add_parser("peek-dlq")
    dlp.add_argument("--limit", type=int, default=20)
    dlp.add_argument("--full", action="store_true")

    rdlq = sub.add_parser("redrive-dlq")
    rdlq.add_argument("--id", type=int)
    rdlq.add_argument("--all", action="store_true")
    rdlq.add_argument("--topic", help="filtra por tópico quando usar --all")
    rdlq.add_argument("--limit", type=int, default=100)
    rdlq.add_argument("--delay", type=int, default=0)

    args = p.parse_args()
    if args.cmd == "publish":
        if args.path:
            payload = {"path": args.path}
        elif args.data_file:
            with open(args.data_file, "r", encoding="utf-8") as f:
                payload = json.load(f)
        elif args.data:
            payload = json.loads(args.data)
        else:
            p.error("Forneça --path, --data ou --data-file")
        publish(args.topic, payload); print("OK published")
    elif args.cmd == "pull":
        m = pull(args.topic, args.vt); print(json.dumps(m) if m else "NONE")
    elif args.cmd == "ack":
        ack(args.id); print("OK ack")
    elif args.cmd == "nack":
        nack(args.id, args.delay); print("OK nack")
    elif args.cmd == "peek-dlq":
        rows = dlq_list(limit=args.limit, include_payload=args.full)
        if args.full:
            out = []
            for r in rows:
                if len(r) == 6:
                    id_, orig, topic, attempts, reason, payload = r
                    try:
                        payload_json = json.loads(payload)
                    except Exception:
                        payload_json = payload
                    out.append({"id": id_, "orig_id": orig, "topic": topic, "attempts": attempts, "reason": reason, "payload": payload_json})
                else:
                    out.append(tuple(r))
            print(json.dumps(out, ensure_ascii=False, indent=2))
        else:
            print(rows)
    elif args.cmd == "redrive-dlq":
        if args.id:
            dlq_redrive_one(args.id, delay_sec=args.delay)
            print(f"OK redrive id={args.id}")
        elif args.all:
            ids = dlq_redrive_all(topic=args.topic, limit=args.limit, delay_sec=args.delay)
            print("OK redrive ids:", ids)
        else:
            p.error("Use --id <ID> ou --all [--topic ...]")
