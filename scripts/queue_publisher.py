import os, time, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from scripts.local_pubsub import publish

SUPPORTED_EXT = {'.csv','.txt','.tsv','.xlsx','.xlsm','.xml','.pdf','.png','.jpg','.jpeg'}
WATCH_DIR = os.getenv('WATCH_DIR') or './inbox'
TOPIC = os.getenv('QUEUE_TOPIC') or 'invoices'

Path(WATCH_DIR).mkdir(parents=True, exist_ok=True)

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

def handle_file(p):
    if not Path(p).is_file(): return
    if Path(p).suffix.lower() not in SUPPORTED_EXT: return
    stable_wait(p)
    publish(TOPIC, {"path": str(Path(p).resolve())})
    print("PUBLISHED:", p, flush=True)

class H(FileSystemEventHandler):
    def on_created(self, event):
        if not event.is_directory:
            handle_file(event.src_path)
    def on_moved(self, event):
        if not event.is_directory:
            handle_file(event.dest_path)

if __name__ == '__main__':
    for n in os.listdir(WATCH_DIR):
        p = str(Path(WATCH_DIR)/n)
        if Path(p).is_file():
            handle_file(p)
    obs = Observer(); obs.schedule(H(), WATCH_DIR, recursive=False); obs.start()
    print(f"publisher watching {WATCH_DIR} -> topic={TOPIC}", flush=True)
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        obs.stop()
    obs.join()
