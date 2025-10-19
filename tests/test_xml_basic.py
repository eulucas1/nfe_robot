from pathlib import Path
from src.extractors.xml_extractor import parse_nfe_xml, parse_to_dict

def test_parse_sample_basic():
    xml_path = Path(__file__).parent / "fixtures" / "sample_nfe.xml"
    data = parse_nfe_xml(str(xml_path))
    assert data.ide["mod"] == "55"
    assert data.emit["xNome"] == "ACME LTDA"
    assert data.dest["xNome"] == "CLIENTE TESTE SA"
    assert data.itens and data.itens[0].CFOP == "5102"
    d = parse_to_dict(str(xml_path))
    assert d["total"]["vNF"] == "59.83"
