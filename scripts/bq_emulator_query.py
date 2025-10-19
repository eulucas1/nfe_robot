import os, duckdb
db = os.path.abspath(os.getenv('BQ_DUCKDB_PATH') or './local_warehouse/nfe_robot.duckdb')
dataset = os.getenv('BQ_DATASET') or 'nfe_robot'
table = os.getenv('BQ_TABLE') or 'invoices'
con = duckdb.connect()
db_sql = db.replace("'", "''")
con.execute(f"ATTACH '{db_sql}' AS db (READ_ONLY TRUE)")
full = f'db."{dataset}"."{table}"'
rows = con.execute(f'SELECT COUNT(*) FROM {full}').fetchone()[0]
top = con.execute(f'SELECT emit_CNPJ, SUM(vNF) AS total FROM {full} GROUP BY 1 ORDER BY 2 DESC').fetchall()
con.close()
print('rows:', rows)
print('by_emit:', top[:5])
