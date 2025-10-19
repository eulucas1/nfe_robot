from __future__ import annotations
import os, re, unicodedata
from typing import Dict, List, Optional
import pandas as pd


# ---------- helpers: normalize text ----------
def _strip_accents(s: str) -> str:
    if s is None:
        return ""
    return "".join(
        c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)
    )


def _canon_header(name: str) -> str:
    n = _strip_accents((name or "").strip().lower())
    # substitui separadores por underscore
    n = re.sub(r"[^a-z0-9]+", "_", n)
    n = re.sub(r"_+", "_", n).strip("_")
    return n


# canonical target columns
CANON_COLS = ["chave_acesso", "emit_CNPJ", "dest_CNPJ", "nNF", "serie", "vNF", "dhEmi"]
# synonyms mapping (canonical -> list of canonicalized header candidates)
SYNONYMS: Dict[str, List[str]] = {
    "chave_acesso": [
        "chave",
        "chave_de_acesso",
        "chave_acesso",
        "chave_da_nf",
        "chave_nfe",
        "chave_nf",
        "acesso",
    ],
    "emit_CNPJ": [
        "cnpj_emitente",
        "emitente_cnpj",
        "cnpj_emissor",
        "cnpj_emit",
        "cnpj_em",
        "emit_cnpj",
    ],
    "dest_CNPJ": [
        "cnpj_destinatario",
        "destinatario_cnpj",
        "cnpj_dest",
        "cnpj_ds",
        "dest_cnpj",
    ],
    "nNF": ["n_nf", "nnf", "numero_nf", "numero", "nro", "num_nf", "no", "n"],
    "serie": ["serie", "srie", "srIe", "serie_nf"],
    "vNF": [
        "valor_total",
        "valor_total_da_nota",
        "valor_total_nota",
        "valor_da_nota",
        "valor_nf",
        "vnf",
        "v_nf",
        "total_nf",
    ],
    "dhEmi": [
        "data_emissao",
        "dt_emissao",
        "emissao",
        "data",
        "dhemi",
        "datahora_emissao",
    ],
}


def guess_column_map(df: pd.DataFrame) -> Dict[str, str]:
    """
    Retorna um mapeamento {coluna_original -> nome_canônico} para renomear o DF.
    """
    # cabeçalhos original -> canonicalizado (minúsculo, sem acentos, com _)
    canon_by_orig = {col: _canon_header(col) for col in df.columns}

    mapping: Dict[str, str] = {}

    # 1) match exato com nossos nomes canônicos
    for orig, canon in canon_by_orig.items():
        if canon in CANON_COLS:
            mapping[orig] = canon

    # 2) sinônimos (se ainda não foi mapeado)
    for orig, canon in canon_by_orig.items():
        if orig in mapping:
            continue
        for target, cands in SYNONYMS.items():
            if canon in cands:
                mapping[orig] = target
                break

    return mapping


# ---------- value cleaning ----------
def _only_digits(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    d = re.sub(r"\D", "", str(s))
    return d or None


def clean_cnpj(s: Optional[str]) -> Optional[str]:
    d = _only_digits(s)
    if not d:
        return None
    if len(d) >= 14:
        return d[:14]
    return None


def clean_nnf(s: Optional[str]) -> Optional[str]:
    d = _only_digits(s)
    if not d:
        return None
    return d[:9]


def clean_serie(s: Optional[str]) -> Optional[str]:
    d = _only_digits(s)
    if not d:
        return None
    return d[:6]


def clean_money(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    txt = str(s).strip()
    txt = txt.replace(" ", "")
    # remove símbolos monetários
    txt = txt.replace("R$", "").replace("$", "")

    has_comma = "," in txt
    has_dot = "." in txt

    if has_comma and has_dot:
        # Formato BR clássico: milhar "." e decimal ","
        txt = txt.replace(".", "").replace(",", ".")
    elif has_comma:
        # Só vírgula -> trata como decimal
        txt = txt.replace(",", ".")
    else:
        # Já está no padrão com ponto ou só dígitos -> mantém
        pass

    m = re.match(r"^\d+(\.\d+)?$", txt)
    return m.group(0) if m else None


def clean_chave(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    d = re.sub(r"\D", "", str(s))
    if not d:
        return None
    if len(d) >= 44:
        return d[:44]
    if len(d) == 43:
        try:
            from src.validators.nfe_validator import compute_dv

            return d + str(compute_dv(d))
        except Exception:
            return None
    return None


# ---------- main normalize ----------
def normalize_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return df
    # build rename map
    colmap = guess_column_map(df)
    df2 = df.rename(columns=colmap)

    # ensure canonical columns exist
    for c in CANON_COLS:
        if c not in df2.columns:
            df2[c] = None

    # apply cleaners
    df2["chave_acesso"] = df2["chave_acesso"].apply(clean_chave)
    df2["emit_CNPJ"] = df2["emit_CNPJ"].apply(clean_cnpj)
    df2["dest_CNPJ"] = df2["dest_CNPJ"].apply(clean_cnpj)
    df2["nNF"] = df2["nNF"].apply(clean_nnf)
    df2["serie"] = df2["serie"].apply(clean_serie)
    df2["vNF"] = df2["vNF"].apply(clean_money)

    return df2


# ---------- load utils ----------
# ---------- load utils ----------
def _read_csv_smart(path: str):
    """
    Tenta ler CSV/TXT/TSV tentando vários separadores até ter >1 coluna.
    Evita o caso em que o Sniffer não detecta ';' e tudo vira uma coluna só.
    """
    import pandas as pd

    seps = [None, ";", ",", "\t", "|"]  # None = auto-sniff
    last_exc = None
    for sep in seps:
        try:
            if sep is None:
                df = pd.read_csv(path, engine="python", sep=None)
            else:
                df = pd.read_csv(path, engine="python", sep=sep)
            if df.shape[1] > 1:
                return df
        except Exception as e:
            last_exc = e
            continue
    # se chegou aqui, retorna o último resultado mesmo que 1 coluna
    if last_exc:
        raise last_exc
    return df  # type: ignore[name-defined]


def load_table(path: str) -> pd.DataFrame:
    """
    Load .csv/.txt/.tsv/.xlsx and return a normalized DataFrame.
    - CSV/TXT/TSV: tenta vários separadores (auto, ';', ',', tab, '|')
    - XLSX: requires openpyxl; error message if missing
    """
    ext = os.path.splitext(path)[1].lower()
    if ext in (".csv", ".txt", ".tsv"):
        df = _read_csv_smart(path)
        return normalize_dataframe(df)
    elif ext in (".xlsx", ".xlsm"):
        try:
            df = pd.read_excel(path, engine="openpyxl")
        except ImportError as e:
            raise RuntimeError("Para ler .xlsx instale: pip install openpyxl") from e
        return normalize_dataframe(df)
    else:
        raise ValueError(f"Extensão não suportada: {ext}")
