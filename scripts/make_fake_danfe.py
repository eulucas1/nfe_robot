from PIL import Image, ImageDraw

text = '''DANFE - Documento Auxiliar da Nota Fiscal Eletrônica
Chave de Acesso  3519 07 1234 5678 0001 23 55 001 000000001 1 99999999
Emitente: ACME LTDA   CNPJ: 12.345.678/0001-23
Destinatário: CLIENTE TESTE S/A   CNPJ: 11.222.333/0001-99
Série: 1    Nº 12345
Valor Total da Nota: R$ 59,83
'''

img = Image.new("RGB", (1500, 800), "white")
draw = ImageDraw.Draw(img)
draw.multiline_text((40, 40), text, fill="black", spacing=10)
import os
os.makedirs("tests/fixtures", exist_ok=True)
img.save("tests/fixtures/fake_danfe.png")
print("OK -> tests/fixtures/fake_danfe.png")
