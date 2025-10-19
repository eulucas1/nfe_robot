import os, sys, duckdb, pandas as pd
db = os.path.abspath(os.getenv('BQ_DUCKDB_PATH') or './local_warehouse/nfe_robot.duckdb')
dataset = os.getenv('BQ_DATASET') or 'nfe_robot'
table = os.getenv('BQ_TABLE') or 'invoices'
inp = sys.argv[1] if len(sys.argv)>1 else './out.csv'
os.makedirs(os.path.dirname(db) or '.', exist_ok=True)
con = duckdb.connect()
db_sql = db.replace("'", "''")
con.execute(f"ATTACH '{db_sql}' AS db (READ_ONLY FALSE)")
con.execute(f'CREATE SCHEMA IF NOT EXISTS db."{dataset}"')
con.execute(f'CREATE TABLE IF NOT EXISTS db."{dataset}"."{table}" (chave_acesso VARCHAR, emit_CNPJ VARCHAR, dest_CNPJ VARCHAR, nNF VARCHAR, serie VARCHAR, vNF DOUBLE, dhEmi VARCHAR)')
df = pd.read_csv(inp, dtype=str)
for c in ['chave_acesso','emit_CNPJ','dest_CNPJ','nNF','serie','vNF','dhEmi']:
    if c not in df.columns: df[c]=None
con.register('df', df)
con.execute(f'INSERT INTO db."{dataset}"."{table}" SELECT chave_acesso, emit_CNPJ, dest_CNPJ, nNF, serie, TRY_CAST(vNF AS DOUBLE), dhEmi FROM df')
con.close()
print('OK')
