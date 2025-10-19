import os, sys, duckdb, pandas as pd
db = os.path.abspath(os.getenv('BQ_DUCKDB_PATH') or './local_warehouse/nfe_robot.duckdb')
dataset = os.getenv('BQ_DATASET') or 'nfe_robot'
table = os.getenv('BQ_TABLE') or 'invoices'
inp = sys.argv[1] if len(sys.argv)>1 else './out.csv'
os.makedirs(os.path.dirname(db) or '.', exist_ok=True)
con = duckdb.connect()
db_sql = db.replace("'", "''")
con.execute(f"ATTACH '{db_sql}' AS db (READ_ONLY FALSE)")
full = f'db."{dataset}"."{table}"'
con.execute(f'CREATE SCHEMA IF NOT EXISTS db."{dataset}"')
con.execute(f'CREATE TABLE IF NOT EXISTS {full} (chave_acesso VARCHAR, emit_CNPJ VARCHAR, dest_CNPJ VARCHAR, nNF VARCHAR, serie VARCHAR, vNF DOUBLE, dhEmi VARCHAR)')
df = pd.read_csv(inp, dtype=str)
for c in ['chave_acesso','emit_CNPJ','dest_CNPJ','nNF','serie','vNF','dhEmi']:
    if c not in df.columns: df[c]=None
con.register('df', df)
con.execute('CREATE OR REPLACE TEMP VIEW _tmp AS SELECT CAST(chave_acesso AS VARCHAR) AS chave_acesso, CAST(emit_CNPJ AS VARCHAR) AS emit_CNPJ, CAST(dest_CNPJ AS VARCHAR) AS dest_CNPJ, CAST(nNF AS VARCHAR) AS nNF, CAST(serie AS VARCHAR) AS serie, TRY_CAST(vNF AS DOUBLE) AS vNF, CAST(dhEmi AS VARCHAR) AS dhEmi FROM df')
before = con.execute(f'SELECT COUNT(*) FROM {full}').fetchone()[0]
con.execute(f'DELETE FROM {full} WHERE chave_acesso IS NOT NULL AND chave_acesso IN (SELECT chave_acesso FROM _tmp WHERE chave_acesso IS NOT NULL)')
con.execute(f'''DELETE FROM {full} t WHERE t.chave_acesso IS NULL AND EXISTS (
    SELECT 1 FROM _tmp s
    WHERE COALESCE(t.emit_CNPJ,'')=COALESCE(s.emit_CNPJ,'')
      AND COALESCE(t.dest_CNPJ,'')=COALESCE(s.dest_CNPJ,'')
      AND COALESCE(t.nNF,'')=COALESCE(s.nNF,'')
      AND COALESCE(t.serie,'')=COALESCE(s.serie,'')
)''')
con.execute(f'INSERT INTO {full} SELECT * FROM _tmp')
after = con.execute(f'SELECT COUNT(*) FROM {full}').fetchone()[0]
con.close()
print(f'UPSERT OK: before={before} after={after}')
