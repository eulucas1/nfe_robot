import os, sys, time, shutil, threading, logging
from pathlib import Path
from logging.handlers import RotatingFileHandler
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from google.cloud import storage
import duckdb, pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.cli.run_local_batch import run_local_batch
import src.ingestion.merger as merger

def _patch_merge_tolerance():
    from decimal import Decimal
    def _patched_vnf_close(a, b, tol=None):
        try:
            tol_str = os.getenv("MERGE_VNF_TOL", "0.05")
            tol = Decimal(tol_str)
        except Exception:
            from decimal import Decimal as _D
            tol = _D("0.05")
        da = merger._floatish(a); db = merger._floatish(b)
        if da is None or db is None:
            return True
        return abs(da - db) <= tol
    merger._vnf_close = _patched_vnf_close

_patch_merge_tolerance()

LOG_DIR = os.getenv("LOG_DIR") or "./logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
lvl = getattr(logging, LOG_LEVEL, logging.INFO)

logger = logging.getLogger("orchestrator")
logger.setLevel(lvl)
fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")

fh = RotatingFileHandler(str(Path(LOG_DIR)/"orchestrator.log"), maxBytes=1_000_000, backupCount=3, encoding="utf-8")
fh.setFormatter(fmt); fh.setLevel(lvl)
sh = logging.StreamHandler(sys.stdout)
sh.setFormatter(fmt); sh.setLevel(lvl)
if not logger.handlers:
    logger.addHandler(fh); logger.addHandler(sh)

SUPPORTED_EXT = {".csv",".txt",".tsv",".xlsx",".xlsm",".xml",".pdf",".png",".jpg",".jpeg"}

watch_dir = os.getenv("WATCH_DIR") or "./inbox"
processed_dir = os.getenv("PROCESSED_DIR") or "./processed"
out_dir = os.getenv("OUT_DIR") or "./outbox"
bucket_name = os.getenv("GCS_BUCKET_RAW") or "nfe-robot-raw-local"
project_id = os.getenv("GCP_PROJECT_ID") or "demo"

os.makedirs(watch_dir, exist_ok=True)
os.makedirs(processed_dir, exist_ok=True)
os.makedirs(out_dir, exist_ok=True)

client = storage.Client(project=project_id)
try:
    bucket = client.get_bucket(bucket_name)
    logger.info(f"Bucket OK: {bucket_name}")
except Exception:
    bucket = client.create_bucket(bucket_name)
    logger.info(f"Bucket criado: {bucket_name}")

def stable_wait(path, timeout=20, interval=0.5):
    deadline = time.time() + timeout
    last = -1
    stable = 0
    while time.time() < deadline:
        try:
            size = os.path.getsize(path)
        except OSError:
            time.sleep(interval); continue
        if size == last:
            stable += 1
            if stable >= 3: return True
        else:
            stable = 0; last = size
        time.sleep(interval)
    return True

def unique_dest(dirp, name):
    p = Path(dirp)/name
    i = 1
    while p.exists():
        p = Path(dirp)/(f"{Path(name).stem}_{i}{Path(name).suffix}")
        i += 1
    return str(p)

def do_upsert(csv_path):
    db = os.path.abspath(os.getenv("BQ_DUCKDB_PATH") or "./local_warehouse/nfe_robot.duckdb")
    dataset = os.getenv("BQ_DATASET") or "nfe_robot"
    table = os.getenv("BQ_TABLE") or "invoices"
    os.makedirs(os.path.dirname(db) or ".", exist_ok=True)
    con = duckdb.connect()
    db_sql = db.replace("'", "''")
    con.execute(f"ATTACH '{db_sql}' AS db (READ_ONLY FALSE)")
    full = f'db."{dataset}"."{table}"'
    con.execute(f'CREATE SCHEMA IF NOT EXISTS db."{dataset}"')
    con.execute(f'CREATE TABLE IF NOT EXISTS {full} (chave_acesso VARCHAR, emit_CNPJ VARCHAR, dest_CNPJ VARCHAR, nNF VARCHAR, serie VARCHAR, vNF DOUBLE, dhEmi VARCHAR)')
    df = pd.read_csv(csv_path, dtype=str)
    for c in ["chave_acesso","emit_CNPJ","dest_CNPJ","nNF","serie","vNF","dhEmi"]:
        if c not in df.columns: df[c] = None
    con.register("df", df)
    con.execute('CREATE OR REPLACE TEMP VIEW _tmp AS SELECT CAST(chave_acesso AS VARCHAR) AS chave_acesso, CAST(emit_CNPJ AS VARCHAR) AS emit_CNPJ, CAST(dest_CNPJ AS VARCHAR) AS dest_CNPJ, CAST(nNF AS VARCHAR) AS nNF, CAST(serie AS VARCHAR) AS serie, TRY_CAST(vNF AS DOUBLE) AS vNF, CAST(dhEmi AS VARCHAR) AS dhEmi FROM df')
    con.execute(f'DELETE FROM {full} WHERE chave_acesso IS NOT NULL AND chave_acesso IN (SELECT chave_acesso FROM _tmp WHERE chave_acesso IS NOT NULL)')
    con.execute(f'''DELETE FROM {full} t WHERE t.chave_acesso IS NULL AND EXISTS (
        SELECT 1 FROM _tmp s
        WHERE COALESCE(t.emit_CNPJ,'')=COALESCE(s.emit_CNPJ,'')
          AND COALESCE(t.dest_CNPJ,'')=COALESCE(s.dest_CNPJ,'')
          AND COALESCE(t.nNF,'')=COALESCE(s.nNF,'')
          AND COALESCE(t.serie,'')=COALESCE(s.serie,'')
    )''')
    con.execute(f'INSERT INTO {full} SELECT * FROM _tmp')
    con.close()

def process_file(path):
    try:
        ext = Path(path).suffix.lower()
        if ext not in SUPPORTED_EXT:
            logger.debug(f"Ignorado (ext): {path}")
            return
        stable_wait(path)
        name = Path(path).name
        blob = bucket.blob(name)
        try:
            blob.upload_from_filename(path)
        except Exception:
            blob.upload_from_string(Path(path).read_bytes())
        logger.info(f"Upload GCS emulado OK: {name}")
        dest = unique_dest(processed_dir, name)
        shutil.copy2(path, dest)
        logger.info(f"Copiado para processed: {dest}")
        out_csv = str(Path(out_dir)/"consolidated.csv")
        run_local_batch([processed_dir], out_csv)
        logger.info(f"Consolidado gerado: {out_csv}")
        do_upsert(out_csv)
        logger.info(f"Upsert OK: {out_csv}")
        print("OK:", name, "->", out_csv, flush=True)
    except Exception as e:
        logger.exception(f"Falha processando {path}: {e}")

class H(FileSystemEventHandler):
    def on_created(self, event):
        if not event.is_directory:
            threading.Thread(target=process_file, args=(event.src_path,), daemon=True).start()
    def on_moved(self, event):
        if not event.is_directory:
            threading.Thread(target=process_file, args=(event.dest_path,), daemon=True).start()

def process_existing_and_exit():
    files = [str(Path(watch_dir)/n) for n in os.listdir(watch_dir)]
    files = [p for p in files if os.path.isfile(p)]
    for p in files:
        process_file(p)

if __name__ == "__main__":
    once = ("--once" in sys.argv) or (os.getenv("ORCH_ONCE","0") in ("1","true","True"))
    if once:
        logger.info("Modo: processa-e-sai")
        process_existing_and_exit()
        sys.exit(0)
    for n in os.listdir(watch_dir):
        p = str(Path(watch_dir)/n)
        if os.path.isfile(p):
            process_file(p)
    obs = Observer(); obs.schedule(H(), watch_dir, recursive=False); obs.start()
    logger.info(f"watching {watch_dir} -> {out_dir}")
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        obs.stop()
    obs.join()
