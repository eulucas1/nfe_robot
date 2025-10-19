from PIL import Image, ImageDraw, ImageFont
from src.extractors.image_extractor import preprocess_image
from src.extractors.pdf_extractor import parse_danfe_text

def test_preprocess_returns_image():
    # cria uma imagem simples de 400x200 branco
    img = Image.new("RGB", (400, 200), "white")
    p = preprocess_image(img)
    assert p.size == (400, 200)

def test_parse_text_reused_for_image_flow():
    # valida que o parser de texto cobre o caminho do OCR (sem chamar o OCR)
    text = """
    DANFE - Documento Auxiliar da Nota Fiscal Eletrônica
    Chave de Acesso  3519 07 1234 5678 0001 23 55 001 000000001 1 99999999
    CNPJ: 12.345.678/0001-23  CNPJ: 11.222.333/0001-99
    Série: 1    Nº 12345
    Valor Total da Nota: R$ 59,83
    """
    d = parse_danfe_text(text)
    assert d["chave_acesso"] and len(d["chave_acesso"]) == 44
    assert d["emit_CNPJ"] == "12345678000123"
    assert d["dest_CNPJ"] == "11222333000199"
