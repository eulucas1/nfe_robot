from pathlib import Path
import pandas as pd

from src.ingestion.csv_excel_loader import load_table
from src.ingestion.merger import merge_sources

def test_merge_by_chave_priority():
    # csv has full data; ocr misses vNF. Same chave.
    csv_df = load_table(str(Path(__file__).parent/"fixtures"/"in_ingest.csv"))
    ocr_df = pd.DataFrame([{
        "chave_acesso": csv_df.iloc[0]["chave_acesso"],
        "emit_CNPJ": csv_df.iloc[0]["emit_CNPJ"],
        "dest_CNPJ": csv_df.iloc[0]["dest_CNPJ"],
        "nNF": csv_df.iloc[0]["nNF"],
        "serie": csv_df.iloc[0]["serie"],
        "vNF": None,  # missing in OCR
    }])
    out = merge_sources({"csv": csv_df, "ocr": ocr_df}, priority=["csv","ocr"])
    assert out.shape[0] == 1
    row = out.iloc[0].to_dict()
    assert row["vNF"] == "59.83"  # came from csv

def test_merge_by_secondary_key_when_chave_missing():
    # ocr has no chave, should match by (emit,dest,nnf,serie)
    csv_df = load_table(str(Path(__file__).parent/"fixtures"/"in_ingest.csv"))
    ocr_df = pd.DataFrame([{
        # chave missing
        "emit_CNPJ": csv_df.iloc[0]["emit_CNPJ"],
        "dest_CNPJ": csv_df.iloc[0]["dest_CNPJ"],
        "nNF": csv_df.iloc[0]["nNF"],
        "serie": csv_df.iloc[0]["serie"],
        "vNF": "59.84",  # tiny rounding difference, within tol
    }])
    out = merge_sources({"csv": csv_df, "ocr": ocr_df}, priority=["csv","ocr"])
    assert out.shape[0] == 1
    row = out.iloc[0].to_dict()
    assert row["vNF"] == "59.83"  # csv kept as priority
    assert isinstance(row["chave_acesso"], str) and len(row["chave_acesso"]) == 44
