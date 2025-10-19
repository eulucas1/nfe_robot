from pathlib import Path
from src.extractors.xml_extractor import parse_dir, to_dataframe, parse_nfe_xml, to_rows

def test_dataframe_from_dir():
    fixtures = Path(__file__).parent / "fixtures"
    nfes = parse_dir(str(fixtures), pattern="sample_*.xml")
    df = to_dataframe(nfes)
    assert not df.empty
    assert set(df["operacao"].unique()) == {"saida", "entrada"}
    for col in ["chave_acesso","dhEmi","operacao","emit_xNome","dest_xNome","nItem","CFOP","CST"]:
        assert col in df.columns

def test_single_parse_and_rows():
    fixtures = Path(__file__).parent / "fixtures"
    nfe = parse_nfe_xml(str(fixtures / "sample_saida.xml"))
    rows = to_rows(nfe)
    assert rows and rows[0]["CFOP"] == "5102"
