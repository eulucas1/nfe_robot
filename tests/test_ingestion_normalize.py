from pathlib import Path
import pandas as pd
from src.ingestion.csv_excel_loader import load_table, normalize_dataframe, clean_cnpj, clean_chave
from src.validators.nfe_validator import validate_chave

def test_cleaners_basic():
    assert clean_cnpj("12.345.678/0001-23") == "12345678000123"
    assert clean_cnpj("11222333000199") == "11222333000199"
    assert clean_chave("3519 07 1234 5678 0001 23 55 001 000000001 1 99999999")[:4] == "3519"

def test_load_and_normalize_csv():
    fixtures = Path(__file__).parent / "fixtures"
    df = load_table(str(fixtures / "in_ingest.csv"))
    # columns present
    for col in ["chave_acesso","emit_CNPJ","dest_CNPJ","nNF","serie","vNF"]:
        assert col in df.columns
    # row values normalized
    row = df.iloc[0].to_dict()
    assert row["emit_CNPJ"] == "12345678000123"
    assert row["dest_CNPJ"] == "11222333000199"
    assert row["nNF"] == "12345"
    assert row["serie"] == "1"
    assert row["vNF"] == "59.83"
    # chave must be 44 and valid
    chave = row["chave_acesso"]
    assert isinstance(chave, str) and len(chave) == 44
    ok, errs = validate_chave(chave)
    assert ok, f"Chave inválida: {chave} / {errs}"
