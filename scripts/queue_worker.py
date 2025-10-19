import os, sys, time, shutil, traceback
from pathlib import Path
from google.cloud import storage
import duckdb, pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.cli.run_local_batch import run_local_batch  # type: ignore
from scripts.local_pubsub import pull, ack, nack, to_dlq  # type: ignore

SUPPORTED_EXT = {".csv", ".txt", ".tsv", ".xlsx", ".xlsm", ".xml", ".pdf", ".png", ".jpg", ".jpeg"}

MAX_ATTEMPTS = int(os.getenv("QUEUE_MAX_ATTEMPTS", "5"))
BACKOFF_BASE = int(os.getenv("QUEUE_BACKOFF_BASE", "5"))  # segundos

def unique_dest(dirp: str, name: str) -> str:
    p = Path(dirp) / name
    i = 1
    while p.exists():
        p = Path(dirp) / (f"{Path(name).stem}_{i}{Path(name).suffix}")
        i += 1
    return str(p)

def do_upsert(csv_path: str) -> None:
    db = os.path.abspath(os.getenv("BQ_DUCKDB_PATH") or "./local_warehouse/nfe_robot.duckdb")
    dataset = os.getenv("BQ_DATASET") or "nfe_robot"
    table = os.getenv("BQ_TABLE") or "invoices"
    Path(os.path.dirname(db) or ".").mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    db_sql = db.replace("'", "''")
    con.execute(f"ATTACH '{db_sql}' AS db (READ_ONLY FALSE)")
    full = f'db."{dataset}"."{table}"'
    con.execute(f'CREATE SCHEMA IF NOT EXISTS db."{dataset}"')
    con.execute(f'CREATE TABLE IF NOT EXISTS {full} (chave_acesso VARCHAR, emit_CNPJ VARCHAR, dest_CNPJ VARCHAR, nNF VARCHAR, serie VARCHAR, vNF DOUBLE, dhEmi VARCHAR)')
    df = pd.read_csv(csv_path, dtype=str)
    for c in ["chave_acesso","emit_CNPJ","dest_CNPJ","nNF","serie","vNF","dhEmi"]:
        if c not in df.columns:
            df[c] = None
    con.register("df", df)
    con.execute('CREATE OR REPLACE TEMP VIEW _tmp AS SELECT CAST(chave_acesso AS VARCHAR) AS chave_acesso, CAST(emit_CNPJ AS VARCHAR) AS emit_CNPJ, CAST(dest_CNPJ AS VARCHAR) AS dest_CNPJ, CAST(nNF AS VARCHAR) AS nNF, CAST(serie AS VARCHAR) AS serie, TRY_CAST(vNF AS DOUBLE) AS vNF, CAST(dhEmi AS VARCHAR) AS dhEmi FROM df')
    con.execute(f'DELETE FROM {full} WHERE chave_acesso IS NOT NULL AND chave_acesso IN (SELECT chave_acesso FROM _tmp WHERE chave_acesso IS NOT NULL)')
    con.execute(f"""DELETE FROM {full} t WHERE t.chave_acesso IS NULL AND EXISTS (
        SELECT 1 FROM _tmp s
        WHERE COALESCE(t.emit_CNPJ,'')=COALESCE(s.emit_CNPJ,'')
          AND COALESCE(t.dest_CNPJ,'')=COALESCE(s.dest_CNPJ,'')
          AND COALESCE(t.nNF,'')=COALESCE(s.nNF,'')
          AND COALESCE(t.serie,'')=COALESCE(s.serie,'')
    )""")
    con.execute(f'INSERT INTO {full} SELECT * FROM _tmp')
    con.close()

def process_path(path: str) -> None:
    processed_dir = os.getenv("PROCESSED_DIR") or "./processed"
    out_dir = os.getenv("OUT_DIR") or "./outbox"
    bucket_name = os.getenv("GCS_BUCKET_RAW") or "nfe-robot-raw-local"
    project_id = os.getenv("GCP_PROJECT_ID") or "demo"
    Path(processed_dir).mkdir(exist_ok=True, parents=True)
    Path(out_dir).mkdir(exist_ok=True, parents=True)

    ext = Path(path).suffix.lower()
    if ext not in SUPPORTED_EXT:
        print("IGNORADO (ext):", path)
        return

    client = storage.Client(project=project_id)
    try:
        bucket = client.get_bucket(bucket_name)
    except Exception:
        bucket = client.create_bucket(bucket_name)

    name = Path(path).name
    blob = bucket.blob(name)
    try:
        blob.upload_from_filename(path)
    except Exception:
        blob.upload_from_string(Path(path).read_bytes())

    dest = unique_dest(processed_dir, name)
    shutil.copy2(path, dest)

    out_csv = str(Path(out_dir) / "consolidated.csv")
    run_local_batch([processed_dir], out_csv)
    do_upsert(out_csv)
    print("OK(worker):", name, "->", out_csv)

def _backoff_delay(attempts: int) -> int:
    exp = min(max(attempts - 1, 0), 6)  # cap em 2^6
    return BACKOFF_BASE * (2 ** exp)

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--topic", default="invoices")
    ap.add_argument("--vt", type=int, default=30)
    ap.add_argument("--once", action="store_true")
    args = ap.parse_args()

    def _handle_message(m) -> bool:
        path = m["payload"].get("path")
        attempts = int(m.get("attempts", 1))
        if not path or not Path(path).exists():
            if attempts >= MAX_ATTEMPTS:
                to_dlq(m["id"], reason=f"file not found: {path}")
                ack(m["id"])
                print("DLQ (file not found):", path)
            else:
                delay = _backoff_delay(attempts)
                nack(m["id"], delay)
                print(f"reagendado em {delay}s (file not found):", path)
            return True
        try:
            process_path(path)
            ack(m["id"])
            return True
        except Exception as e:
            tb = traceback.format_exc()
            if attempts >= MAX_ATTEMPTS:
                to_dlq(m["id"], reason=f"exception: {e}\n{tb}")
                ack(m["id"])
                print("DLQ (exception):", e)
            else:
                delay = _backoff_delay(attempts)
                nack(m["id"], delay)
                print(f"reagendado em {delay}s (exception):", e)
            return True

    def _loop_once() -> bool:
        m = pull(args.topic, vt=args.vt)
        if not m:
            print("vazio")
            return False
        return _handle_message(m)

    if args.once:
        _loop_once()
    else:
        while True:
            if not _loop_once():
                time.sleep(1)
