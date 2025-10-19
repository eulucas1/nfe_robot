import os, time, sys
from google.cloud import storage

emul = os.getenv('STORAGE_EMULATOR_HOST') or 'http://localhost:9090'
bucket_raw = os.getenv('GCS_BUCKET_RAW') or 'nfe-robot-raw-local'
project_id = os.getenv('GCP_PROJECT_ID') or 'demo'

print('Usando emulador:', emul)
print('Bucket alvo:', bucket_raw)

client = storage.Client(project=project_id)
try:
    bucket = client.get_bucket(bucket_raw)
    print('Bucket já existe.')
except Exception:
    bucket = client.create_bucket(bucket_raw)
    print('Bucket criado.')

blob_name = f"_ping_{int(time.time())}.txt"
blob = bucket.blob(blob_name)
blob.upload_from_string('hello from nfe_robot emulador')
print('Upload OK:', blob_name)
names = [b.name for b in client.list_blobs(bucket_raw)]
print('Objetos no bucket (amostra):', names[-5:])
