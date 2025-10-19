from __future__ import annotations
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from decimal import Decimal, InvalidOperation
from src.extractors.xml_extractor import parse_nfe_xml

IBGE_UF = {
    "11",
    "12",
    "13",
    "14",
    "15",
    "16",
    "17",
    "21",
    "22",
    "23",
    "24",
    "25",
    "26",
    "27",
    "28",
    "29",
    "31",
    "32",
    "33",
    "35",
    "41",
    "42",
    "43",
    "50",
    "51",
    "52",
    "53",
}


def only_digits(s: str) -> str:
    return "".join(ch for ch in (s or "") if ch.isdigit())


def compute_dv(chave43: str) -> int:
    """Calcula DV da NFe/NFC-e (43 dígitos) usando pesos 2..9 da direita para a esquerda."""
    if len(chave43) != 43 or not chave43.isdigit():
        raise ValueError("A chave base deve ter 43 dígitos.")
    weights = [2, 3, 4, 5, 6, 7, 8, 9]
    total = 0
    for i, ch in enumerate(reversed(chave43)):
        total += int(ch) * weights[i % len(weights)]
    mod = total % 11
    dv = 11 - mod
    return 0 if dv >= 10 else dv


def validate_chave(chave: str) -> Tuple[bool, List[str]]:
    """Valida estrutura básica e DV. Retorna (ok, erros)."""
    errs: List[str] = []
    dig = only_digits(chave)
    if len(dig) != 44:
        errs.append("Chave deve ter 44 dígitos.")
        return False, errs
    cUF, AAMM, CNPJ, mod, serie, nNF, tpEmis, cNF, dv = (
        dig[0:2],
        dig[2:6],
        dig[6:20],
        dig[20:22],
        dig[22:25],
        dig[25:34],
        dig[34:35],
        dig[35:43],
        dig[43:44],
    )
    if cUF not in IBGE_UF:
        errs.append(f"cUF inválido: {cUF}")
    if mod not in {"55", "65"}:
        errs.append(f"mod inválido (esperado 55 ou 65): {mod}")
    try:
        dv_calc = compute_dv(dig[:43])
        if int(dv) != dv_calc:
            errs.append(f"DV inválido: esperado {dv_calc}, obtido {dv}")
    except ValueError as e:
        errs.append(str(e))
    return (len(errs) == 0), errs


def _to_decimal(x: Optional[str]) -> Optional[Decimal]:
    if x in (None, ""):
        return None
    try:
        return Decimal(x)
    except (InvalidOperation, TypeError):
        return None


@dataclass
class XMLValidationResult:
    chave: Optional[str]
    ok: bool
    erros: List[str]
    avisos: List[str]


def validate_xml_basic(xml_path: str) -> XMLValidationResult:
    """Validações básicas: estrutura da chave, DV, totais simples."""
    data = parse_nfe_xml(xml_path)
    errs: List[str] = []
    warns: List[str] = []
    # chave
    if not data.chave_acesso:
        errs.append("Chave de acesso não encontrada no XML (atributo Id do infNFe).")
    else:
        ok, e = validate_chave(data.chave_acesso)
        if not ok:
            errs.extend(e)
    # totais x itens
    try:
        vprod_items = sum((_to_decimal(it.vProd) or Decimal("0")) for it in data.itens)
        vprod_tot = _to_decimal(data.total.get("vProd"))
        if vprod_tot is not None and abs(vprod_items - vprod_tot) > Decimal("0.01"):
            errs.append(
                f"Inconsistência vProd: itens={{vprod_items}} total={{vprod_tot}}"
            )
    except Exception as ex:
        warns.append(f"Não foi possível somar vProd dos itens: {ex}")
    # verificação simples de vNF >= vProd
    vnf = _to_decimal(data.total.get("vNF"))
    vprod_tot = _to_decimal(data.total.get("vProd"))
    if vnf is not None and vprod_tot is not None:
        if vnf < vprod_tot:
            warns.append(
                f"vNF ({{vnf}}) menor que vProd ({{vprod_tot}}) — verifique frete/desc/IPI/etc."
            )
    return XMLValidationResult(
        chave=data.chave_acesso, ok=(len(errs) == 0), erros=errs, avisos=warns
    )
