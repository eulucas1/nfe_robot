from __future__ import annotations
import math
from decimal import Decimal, InvalidOperation
from typing import Dict, Iterable, List, Mapping, MutableMapping, Optional, Tuple, Union
import pandas as pd

from src.ingestion.csv_excel_loader import normalize_dataframe, CANON_COLS

Record = Mapping[str, object]
DFLike = Union[pd.DataFrame, List[Mapping[str, object]]]

MERGEABLE_COLS = [
    "chave_acesso",
    "emit_CNPJ",
    "dest_CNPJ",
    "nNF",
    "serie",
    "vNF",
    "dhEmi",
]


def _to_dataframe(obj: DFLike) -> pd.DataFrame:
    if isinstance(obj, pd.DataFrame):
        return obj.copy()
    return pd.DataFrame(list(obj))


def _floatish(s: Optional[str]) -> Optional[Decimal]:
    if s is None or (isinstance(s, float) and math.isnan(s)):
        return None
    try:
        return Decimal(str(s))
    except (InvalidOperation, ValueError):
        return None


def _vnf_close(
    a: Optional[str], b: Optional[str], tol: Decimal = Decimal("0.05")
) -> bool:
    da, db = _floatish(a), _floatish(b)
    if da is None or db is None:
        return True  # sem valor => não bloqueia o match por valor
    return abs(da - db) <= tol


def _sec_key(row: Mapping[str, object]) -> Optional[Tuple[str, str, str, str]]:
    # chave natural (emit, dest, nnf, serie)
    e = (row.get("emit_CNPJ") or "") and str(row.get("emit_CNPJ"))
    d = (row.get("dest_CNPJ") or "") and str(row.get("dest_CNPJ"))
    n = (row.get("nNF") or "") and str(row.get("nNF"))
    s = (row.get("serie") or "") and str(row.get("serie"))
    if e and n and s:  # dest pode faltar em alguns casos de serviço
        return (e, d or "-", n, s)
    return None


def _merge_rows(base: MutableMapping[str, object], new: Mapping[str, object]):
    # preenche campos vazios do base com o que vier do new
    for c in MERGEABLE_COLS:
        if base.get(c) in (None, "", float("nan")) and new.get(c) not in (
            None,
            "",
            float("nan"),
        ):
            base[c] = new[c]


def merge_sources(sources: Mapping[str, DFLike], priority: List[str]) -> pd.DataFrame:
    """
    Junta múltiplas fontes (csv/excel/xml/pdf/ocr) priorizando colunas
    conforme a ordem de 'priority'. A chave principal é 'chave_acesso'.
    Fallback de matching: (emit_CNPJ, dest_CNPJ, nNF, serie) e vNF ~ (±0.05).
    """
    # 0) normaliza cada origem
    normed: Dict[str, pd.DataFrame] = {}
    for name, df_like in sources.items():
        df = _to_dataframe(df_like)
        df = normalize_dataframe(df)
        keep_cols = [c for c in MERGEABLE_COLS if c in df.columns]
        df = df[keep_cols].copy()
        normed[name] = df

    # 1) índices mestre
    master_rows: Dict[str, Dict[str, object]] = {}  # chave -> row
    secindex: Dict[Tuple[str, str, str, str], str] = (
        {}
    )  # (emit,dest,nnf,serie) -> chave

    # 2) varre fontes na ordem de prioridade
    for name in priority:
        df = normed.get(name)
        if df is None or df.empty:
            continue

        for _, row in df.iterrows():
            # normaliza NaN -> None
            r = {
                c: (
                    None
                    if (isinstance(row.get(c), float) and math.isnan(row.get(c)))
                    else row.get(c)
                )
                for c in MERGEABLE_COLS
                if c in df.columns
            }

            chave = r.get("chave_acesso")
            sk = _sec_key(r)  # (emit,dest,nnf,serie) ou None
            assigned_key = None

            # ---------- 1) tenta por chave_acesso ----------
            if isinstance(chave, str) and len(chave) == 44 and chave in master_rows:
                # já existe: preenche apenas campos vazios
                _merge_rows(master_rows[chave], r)
                assigned_key = chave
                # >>> NOVO: também indexa pela chave secundária
                if sk is not None:
                    secindex.setdefault(sk, chave)

            elif isinstance(chave, str) and len(chave) == 44:
                # novo registro por chave
                master_rows[chave] = {c: r.get(c) for c in MERGEABLE_COLS}
                assigned_key = chave
                # >>> NOVO: também indexa pela chave secundária
                if sk is not None:
                    secindex.setdefault(sk, chave)

            # ---------- 2) fallback por chave secundária ----------
            if assigned_key is None and sk is not None:
                ex_key = secindex.get(sk)
                if ex_key:
                    # valida vNF aproximado para evitar colagens indevidas
                    if _vnf_close(master_rows[ex_key].get("vNF"), r.get("vNF")):
                        _merge_rows(master_rows[ex_key], r)
                        assigned_key = ex_key
                else:
                    # cria/atualiza registro temporário sem chave
                    tmp_key = f"SEC::{sk[0]}|{sk[1]}|{sk[2]}|{sk[3]}"
                    if tmp_key not in master_rows:
                        master_rows[tmp_key] = {c: r.get(c) for c in MERGEABLE_COLS}
                    else:
                        _merge_rows(master_rows[tmp_key], r)
                    assigned_key = tmp_key
                    secindex[sk] = tmp_key

            # ---------- 3) unifica SEC::... quando aparecer a chave ----------
            if isinstance(chave, str) and len(chave) == 44 and sk is not None:
                ex_key = secindex.get(sk)
                if ex_key and ex_key != chave and ex_key in master_rows:
                    # migra dados do SEC::... para o registro com chave
                    _merge_rows(master_rows[chave], master_rows[ex_key])
                    del master_rows[ex_key]
                    secindex[sk] = chave

    # 3) DataFrame final (colunas na ordem canônica)
    out = pd.DataFrame.from_records(list(master_rows.values()))
    cols = [c for c in MERGEABLE_COLS if c in out.columns]
    return out[cols].reset_index(drop=True)
