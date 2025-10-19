from src.extractors.pdf_extractor import parse_danfe_text

def test_parse_danfe_text_basic():
    text = """
    DANFE - Documento Auxiliar da Nota Fiscal Eletrônica
    Chave de Acesso  3519 07 1234 5678 0001 23 55 001 000000001 1 99999999
    Emitente: ACME LTDA   CNPJ: 12.345.678/0001-23
    Destinatário: CLIENTE TESTE S/A   CNPJ: 11.222.333/0001-99
    Série: 1    Nº 12345
    Valor Total da Nota: R$ 59,83
    """
    d = parse_danfe_text(text)
    assert d["chave_acesso"] and len(d["chave_acesso"]) == 44
    assert d["emit_CNPJ"] == "12345678000123"
    assert d["dest_CNPJ"] == "11222333000199"
    assert d["nNF"] == "12345"
    assert d["serie"] == "1"
    assert d["vNF"] == "59.83"
