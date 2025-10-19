from __future__ import annotations
from typing import Optional, Iterable

NS = {"nfe": "http://www.portalfiscal.inf.br/nfe"}


def findtext(el, xpath: str) -> Optional[str]:
    if el is None:
        return None
    r = el.findtext(xpath, namespaces=NS)
    return r.strip() if isinstance(r, str) else r


def first_child(el, tag_candidates: Iterable[str]):
    if el is None:
        return None
    for t in tag_candidates:
        node = el.find(t, NS)
        if node is not None:
            return node
    return None
