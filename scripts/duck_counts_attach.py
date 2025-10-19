import duckdb, pathlib, sys

db_path = pathlib.Path(r".\local_warehouse\nfe_robot.duckdb").resolve()
con = duckdb.connect()  # conexão vazia
db_sql = str(db_path).replace("'", "''")
con.execute(f"ATTACH '{db_sql}' AS db (READ_ONLY TRUE)")

table = 'db."nfe_robot"."invoices"'

try:
    linhas = con.execute(f"select count(*) from {table}").fetchone()[0]
    chaves = con.execute(f"select count(distinct chave_acesso) from {table}").fetchone()[0]
    print("linhas=", linhas)
    print("chaves=", chaves)
except Exception as e:
    # Diagnóstico extra: lista bancos, schemas e tabelas
    print("erro:", e)
    print("databases:", con.execute("PRAGMA database_list").fetchall())
    print("schemas:", con.execute("select catalog_name, schema_name from information_schema.schemata order by 1,2").fetchall())
    print("tables:", con.execute("select table_catalog, table_schema, table_name from information_schema.tables order by 1,2,3").fetchall())
    sys.exit(1)
