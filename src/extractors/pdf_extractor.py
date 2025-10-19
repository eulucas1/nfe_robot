# src/extractors/pdf_extractor.py
from __future__ import annotations

import re
from typing import Optional, Dict

# -------------------- Utils gerais --------------------

# Regex utilitária para “limpar” e deixar só dígitos
DIGITS = re.compile(r"\D+")


def _only_digits(s: Optional[str]) -> Optional[str]:
    """Remove tudo que não for dígito. Retorna None se ficar vazio."""
    if s is None:
        return None
    d = DIGITS.sub("", s)
    return d or None


# -------------------- Chave de acesso --------------------


def _find_chave(text: str) -> Optional[str]:
    """
    Extrai a chave da NFe no DANFe, mesmo quando:
      - vem com separadores (espaços, pontos, hífens etc.);
      - vem sem o DV (43 dígitos). Nesse caso, calcula o DV e retorna 44 dígitos.

    Regras:
      1) tenta primeiro logo após “Chave de Acesso”;
      2) fallback: busca sequências longas de dígitos+separadores no documento.
    """
    txt = text or ""

    def norm(s: str) -> str:
        return re.sub(r"\D", "", s or "")

    def with_dv(dig: str) -> Optional[str]:
        if len(dig) == 44:
            return dig
        if len(dig) == 43:
            try:
                # import lazy p/ não criar dependência forte
                from src.validators.nfe_validator import compute_dv

                return dig + str(compute_dv(dig))
            except Exception:
                return None
        return None

    # 1) Preferência: trecho após “Chave de Acesso”
    m = re.search(r"(?is)chave\s*de\s*acesso[:\s\-]*([^\n\r]{0,200})", txt)
    candidates = []
    if m:
        candidates.append(norm(m.group(1)))

    # 2) Fallback: qualquer sequência longa de dígitos/separadores
    for m in re.finditer(r"((?:\d[\s\.\-\/]*){40,})", txt):
        candidates.append(norm(m.group(1)))

    for d in candidates:
        if not d:
            continue
        # se trouxe mais que 44, cortamos nos 44 primeiros
        if len(d) >= 44:
            return d[:44]
        # se vier 43, calcular DV
        out = with_dv(d)
        if out:
            return out
    return None


# -------------------- CNPJ: validação e autocorreção --------------------


def _cnpj_is_valid(cnpj: str) -> bool:
    d = re.sub(r"\D", "", cnpj or "")
    if len(d) != 14 or len(set(d)) == 1:
        return False
    nums = list(map(int, d))

    def dv_calc(digs, weights):
        s = sum(x * w for x, w in zip(digs, weights))
        r = s % 11
        dv = 11 - r
        return 0 if dv >= 10 else dv

    dv1 = dv_calc(nums[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    dv2 = dv_calc(nums[:13], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return nums[12] == dv1 and nums[13] == dv2


def _cnpj_autofix(raw: str) -> str | None:
    """
    Tenta corrigir CNPJ com erro típico de OCR.
    Se não conseguir validar, retorna mesmo assim os 14 dígitos (best-effort),
    em vez de None.
    """
    d = re.sub(r"\D", "", raw or "")
    if not d:
        return None

    # caso perfeito
    if len(d) == 14 and _cnpj_is_valid(d):
        return d

    # âncora em '0001' (muito comum)
    if "0001" in d and len(d) >= 10:
        i = d.find("0001")
        left = re.sub(r"\D", "", d[:i])
        right = re.sub(r"\D", "", d[i + 4 :])
        left8 = left[-8:] if len(left) >= 8 else ""
        right2 = right[:2] if len(right) >= 2 else ""
        cand = (
            (left8 + "0001" + right2)
            if (len(left8) == 8 and len(right2) == 2)
            else None
        )
        if cand and _cnpj_is_valid(cand):
            return cand

    # tentar deletar 1 dígito (quando veio com 15+)
    if len(d) >= 15:
        for idx in range(len(d)):
            cand = d[:idx] + d[idx + 1 :]
            if len(cand) == 14 and _cnpj_is_valid(cand):
                return cand

    # tentar inserir 1 dígito (quando veio com 13)
    if len(d) == 13:
        for idx in range(15):
            for ins in "0123456789":
                cand = d[:idx] + ins + d[idx:]
                if _cnpj_is_valid(cand):
                    return cand

    # varrer janelas de 14
    if len(d) > 14:
        for i in range(0, len(d) - 13):
            cand = d[i : i + 14]
            if _cnpj_is_valid(cand):
                return cand

    # --- BEST-EFFORT: se nada validar, ainda assim devolve 14 dígitos ---
    if len(d) >= 14:
        return d[:14]
    return None


# -------------------- CNPJ: captura robusta (emitente/destinatário) --------------------


def _find_first_two_cnpjs(text: str):
    """
    Captura emit_CNPJ e dest_CNPJ mesmo com ruídos do OCR:
      - aceita "CNPJ", "C N P J" e até "CNPu" (J lido como u)
      - aceita blocos com/sem pontuação e com espaços
      - reconstrói candidatos a partir de janelas de 14–16 dígitos
      - evita confundir com a CHAVE removendo sequências muito longas
    """

    def only_digits(s: str) -> str:
        return re.sub(r"\D", "", s or "")

    # 1) remove sequências muito longas de dígitos (típicas da CHAVE)
    cleaned = re.sub(r"(?:\d[\s\.\-]?){20,}", " ", text)

    # padrões tolerantes
    PAT_GROUPED = re.compile(
        r"\b\d{2}\D?\d{3}\D?\d{3}\D?\d{4}\D?\d{2}\b"
    )  # 11.222.333/0001-99
    PAT_COMPACT = re.compile(r"\b\d{14}\b")  # 11222333000199
    PAT_LOOSE = re.compile(r"(?:\d\D*){14,16}")  # 14–16 dígitos com qq separadores

    def find_near(label_regex: str) -> str | None:
        m = re.search(label_regex, cleaned, flags=re.I)
        if not m:
            return None
        seg = cleaned[m.end() : m.end() + 240]  # janela à direita do rótulo

        # tenta logo após "CNPJ"/"C N P J"/"CNPu"
        m2 = re.search(
            r"C\s*?N\s*?P\s*?[JjUu][^\d]{0,12}([^\n\r]{0,160})", seg, flags=re.I
        )
        if m2:
            cand = _cnpj_autofix(m2.group(1)) or _cnpj_autofix(only_digits(m2.group(1)))
            if cand:
                return cand

        # tenta padrões gerais
        for rx in (PAT_GROUPED, PAT_COMPACT, PAT_LOOSE):
            for mm in rx.finditer(seg):
                cand = _cnpj_autofix(mm.group(0)) or _cnpj_autofix(
                    only_digits(mm.group(0))
                )
                if cand:
                    return cand
        return None

    # 2) tenta localizar perto dos rótulos usuais
    emit = find_near(r"emitente")
    dest = find_near(r"destinat[áa]rio")

    # 3) se faltar algum, varre o documento todo na ordem de aparição
    if not (emit and dest):
        found = []
        for rx in (PAT_GROUPED, PAT_COMPACT, PAT_LOOSE):
            for mm in rx.finditer(cleaned):
                cand = _cnpj_autofix(mm.group(0)) or _cnpj_autofix(
                    only_digits(mm.group(0))
                )
                if cand and cand not in found:
                    found.append(cand)
        if emit is None and found:
            emit = found[0]
        if dest is None:
            for d in found:
                if d != emit:
                    dest = d
                    break

    return (emit, dest)


# -------------------- Outros campos (número, série, vNF) --------------------


def _find_nnf(text: str) -> Optional[str]:
    """Número da NF: aceita “Nº 12345”, “No 12345” ou “Número: 12345”."""
    m = re.search(r"(?i)\bN[ºo]\s*([0-9]{1,9})", text)
    if m:
        return m.group(1)
    m = re.search(r"(?i)\bN(ú|u)mero\s*[:\-]?\s*([0-9]{1,9})", text)
    if m:
        return m.group(2)
    return None


def _find_serie(text: str) -> Optional[str]:
    """
    Série: tolerante a acento e ruído (ex.: “Série”, “Série - 1”).
    Fallback: tenta pegar número pequeno à esquerda de “Nº/No” na mesma linha.
    """
    m = re.search(r"(?i)s(?:e|é)rie[^0-9A-Za-z]{0,10}([A-Za-z0-9\-]{1,6})", text)
    if m:
        return m.group(1)

    for line in text.splitlines():
        m = re.search(
            r"(?i)(.*)N[ºo]\s*\d{1,9}", line
        )  # parte à esquerda do 'Nº 12345'
        if m:
            left = m.group(1)
            nums = re.findall(r"(\d{1,4})", left)
            if nums:
                return nums[-1]
    return None


def _parse_money(s: str) -> Optional[str]:
    """
    Normaliza valores monetários no formato brasileiro:
      "59,83" -> "59.83"; "1.234,56" -> "1234.56"
    Retorna None se o texto não parecer um número válido.
    """
    s = (s or "").strip().replace(" ", "")
    s = s.replace(".", "").replace(",", ".")
    m = re.match(r"^\d+(\.\d+)?$", s)
    return m.group(0) if m else None


def _find_total_vnf(text: str) -> Optional[str]:
    """
    Pega “Valor Total da Nota: R$ 59,83”.
    Fallback: pega a última quantia com cara de valor monetário no documento.
    """
    m = re.search(
        r"(?is)valor\s+total(?:\s+da\s+nota)?\s*[:\-]?\s*(?:R\$\s*)?([\d\.\,]+)", text
    )
    if m:
        v = _parse_money(m.group(1))
        if v:
            return v

    # Fallback: última quantia do tipo moeda encontrada
    candidates = re.findall(r"R?\$?\s*([\d\.\,]{3,})", text)
    for s in reversed(candidates):
        v = _parse_money(s)
        if v:
            return v
    return None


# -------------------- APIs públicas --------------------


def parse_danfe_text(text: str) -> Dict[str, Optional[str]]:
    """
    Extrai campos principais de um DANFe a partir de **texto**.
    Campos retornados:
      - chave_acesso (44 dígitos)
      - emit_CNPJ, dest_CNPJ
      - nNF, serie
      - vNF
      - source="pdf_text"
    """
    chave = _find_chave(text)
    emit, dest = _find_first_two_cnpjs(text)
    nnf = _find_nnf(text)
    serie = _find_serie(text)
    vnf = _find_total_vnf(text)
    return {
        "chave_acesso": chave,
        "emit_CNPJ": emit,
        "dest_CNPJ": dest,
        "nNF": nnf,
        "serie": serie,
        "vNF": vnf,
        "source": "pdf_text",
    }


def parse_danfe_pdf(path: str) -> Dict[str, Optional[str]]:
    """
    Lê um PDF de DANFe com pdfplumber (import lazy), extrai texto
    das páginas e aplica o parser `parse_danfe_text`.
    """
    try:
        import pdfplumber  # import lazy para evitar exigir no ambiente de testes
    except Exception as e:
        raise RuntimeError("pdfplumber não está instalado ou falhou ao carregar") from e

    pages_txt = []
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            pages_txt.append(p.extract_text() or "")
    text = "\n".join(pages_txt)
    data = parse_danfe_text(text)
    data["source_pdf"] = path
    return data
