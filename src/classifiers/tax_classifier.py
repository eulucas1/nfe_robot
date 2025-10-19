from __future__ import annotations
from typing import Dict, List, Union, Set
from src.extractors.xml_extractor import NFeBasic

TAXES = ("ICMS", "ICMS-ST", "IPI", "PIS", "COFINS")


def detect_taxes(nfe: Union[NFeBasic, dict]) -> Set[str]:
    """Retorna um conjunto com os impostos presentes em qualquer item/total."""
    data: dict
    if isinstance(nfe, NFeBasic):
        data = {
            "total": nfe.total,
            "itens": [vars(i) for i in nfe.itens],
        }
    else:
        data = nfe
    found: Set[str] = set()
    tot = data.get("total") or {}
    itens = data.get("itens") or []
    # ICMS e ST por campos de item
    for it in itens:
        if it.get("vICMS") or it.get("pICMS") or it.get("vBC"):
            found.add("ICMS")
        if it.get("vICMSST") or it.get("vBCST"):
            found.add("ICMS-ST")
        if it.get("pPIS") or it.get("vPIS"):
            found.add("PIS")
        if it.get("pCOFINS") or it.get("vCOFINS"):
            found.add("COFINS")
    # IPI via total (nos fixtures não há por item)
    if tot.get("vIPI"):
        found.add("IPI")
    return found


def enrich_dataframe(df):
    """Adiciona colunas has_* para impostos detectados a um DataFrame de itens."""
    import pandas as pd

    if df is None or df.empty:
        return df
    # Inicializa
    for t in TAXES:
        df[f"has_{t.replace('-','_')}"] = False
    # Marca baseado nas colunas por-item
    df.loc[
        df["vICMS"].notna() | df["pICMS"].notna() | df["vBC"].notna(), "has_ICMS"
    ] = True
    df.loc[df["vICMSST"].notna() | df["vBCST"].notna(), "has_ICMS_ST"] = True
    df.loc[df["pPIS"].notna() | df["vPIS"].notna(), "has_PIS"] = True
    df.loc[df["pCOFINS"].notna() | df["vCOFINS"].notna(), "has_COFINS"] = True
    # IPI (usando tot_vNF/vProd não dá, então, se desejar, o chamador pode mesclar com totais)
    return df
