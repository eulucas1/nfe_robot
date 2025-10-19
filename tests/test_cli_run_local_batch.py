import os
from pathlib import Path
import pandas as pd

from src.cli.run_local_batch import run_local_batch


def test_run_local_batch_with_csv(tmp_path: Path):
    fixtures = Path(__file__).parent / "fixtures"
    inp = tmp_path / "input"
    inp.mkdir(parents=True, exist_ok=True)

    # copia o CSV de fixture para o diretório temporário
    data = (fixtures / "in_cli.csv").read_text(encoding="utf-8")
    (inp / "lote.csv").write_text(data, encoding="utf-8")

    out_csv = tmp_path / "out.csv"

    # roda o batch local apontando para a pasta com o CSV
    out = run_local_batch([str(inp)], str(out_csv))
    assert str(out_csv) == out
    assert out_csv.exists()

    # valida conteúdo consolidado
    df = pd.read_csv(out_csv)
    assert set(
        ["chave_acesso", "emit_CNPJ", "dest_CNPJ", "nNF", "serie", "vNF"]
    ).issubset(df.columns)

    row = df.iloc[0].to_dict()

    # compara como string para neutralizar inferência de dtype do pandas
    assert str(row["emit_CNPJ"]) == "12345678000123"
    assert str(row["dest_CNPJ"]) == "11222333000199"
    assert str(row["nNF"]) == "12345"
    assert str(row["serie"]) == "1"

    # vNF pode ser '59.83' ou '59.830000' dependendo do writer/reader
    assert str(row["vNF"]).startswith("59.83")
