import pandas as pd
df = pd.read_csv(r'.\tests\fixtures\in_cli.csv', sep=';')
df.to_excel(r'.\tests\fixtures\lote.xlsx', index=False)
print('OK')
