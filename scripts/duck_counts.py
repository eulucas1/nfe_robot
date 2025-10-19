import duckdb, pathlib, sys
db = pathlib.Path(r".\local_warehouse\nfe_robot.duckdb")
con = duckdb.connect(str(db))

qualifiers = ['"main".', '']  # tenta com e sem catalog "main"
ok = False
for prefix in qualifiers:
    table = f'{prefix}"nfe_robot"."invoices"'
    try:
        linhas = con.execute(f'select count(*) from {table}').fetchone()[0]
        chaves = con.execute(f'select count(distinct chave_acesso) from {table}').fetchone()[0]
        print("linhas=", linhas)
        print("chaves=", chaves)
        ok = True
        break
    except Exception as e:
        last_err = e

if not ok:
    print("erro:", last_err)
    sys.exit(1)
