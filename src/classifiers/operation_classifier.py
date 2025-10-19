from __future__ import annotations
from typing import Optional, Union
from src.extractors.xml_extractor import NFeBasic


def classify_operation(nfe: Union[NFeBasic, dict]) -> Optional[str]:
    """Retorna 'entrada' | 'saida' com base em ide.tpNF, se disponível."""
    if isinstance(nfe, dict):
        tp = nfe.get("ide", {}).get("tpNF")
    else:
        tp = nfe.ide.get("tpNF") if nfe and nfe.ide else None
    return "entrada" if tp == "0" else ("saida" if tp == "1" else None)
