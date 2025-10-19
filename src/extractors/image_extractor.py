from __future__ import annotations
import os, io, shutil
from typing import Optional, Union
from PIL import Image, ImageOps, ImageFilter, ImageEnhance

# We reuse pdf_extractor.parse_danfe_text for the DANFe parsing
from src.extractors.pdf_extractor import parse_danfe_text


# --------- Preprocess ----------
def load_image(img_or_path: Union[str, Image.Image]) -> Image.Image:
    if isinstance(img_or_path, Image.Image):
        return img_or_path
    return Image.open(img_or_path)


def preprocess_image(
    img_or_path: Union[str, Image.Image],
    grayscale: bool = True,
    enhance_contrast: float = 1.5,
    sharpen: bool = True,
    binarize: bool = True,
) -> Image.Image:
    """
    Prepara a imagem para OCR:
      - converte para escala de cinza
      - aumenta contraste
      - aplica sharpen
      - binariza (threshold simples)
    """
    img = load_image(img_or_path)
    if grayscale:
        img = ImageOps.grayscale(img)
    if enhance_contrast and enhance_contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(enhance_contrast)
    if sharpen:
        img = img.filter(ImageFilter.SHARPEN)
    if binarize:
        # threshold adaptativo simples usando mediana
        t = ImageOps.autocontrast(img)
        # converte para 1-bit com dithering desligado
        img = t.point(lambda p: 255 if p > 128 else 0, mode="1")
    return img


# --------- Tesseract wiring (lazy) ----------
def _resolve_tesseract_cmd() -> Optional[str]:
    env = os.environ.get("TESSERACT_CMD") or os.environ.get("TESSERACT_PATH")
    if env and os.path.exists(env):
        return env
    # caminhos comuns no Windows
    candidates = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    # se estiver no PATH, shutil.which encontra
    return shutil.which("tesseract")


def _setup_pytesseract():
    import pytesseract  # type: ignore

    cmd = _resolve_tesseract_cmd()
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    return pytesseract, cmd


def ocr_to_text(
    img_or_path,
    lang: str = "por",
    config: str = "--psm 6 -c preserve_interword_spaces=1",
):
    """
    Executa OCR com parâmetros que costumam funcionar bem para DANFe:
    --psm 6  -> blocos de texto uniformes
    preserve_interword_spaces=1 -> mantém espaços para nossos regexes
    """
    try:
        pytesseract, cmd = _setup_pytesseract()
    except Exception as e:
        raise RuntimeError(
            "pytesseract não instalado. Instale com 'pip install pytesseract pillow'."
        ) from e
    if not cmd:
        raise RuntimeError(
            "Tesseract não encontrado. Defina TESSERACT_CMD com o caminho do tesseract.exe."
        )
    # Evita binarização agressiva; melhora OCR de texto “limpo”
    img = preprocess_image(
        img_or_path, binarize=False, enhance_contrast=1.6, sharpen=True
    )
    return pytesseract.image_to_string(img, lang=lang, config=config) or ""


def parse_danfe_image(
    img_or_path,
    lang: str = "por",
    config: str = "--psm 6 -c preserve_interword_spaces=1",
):
    text = ocr_to_text(img_or_path, lang=lang, config=config)
    data = parse_danfe_text(text)
    data["source"] = "image_ocr"
    return data
