from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Dict, List, Optional, Tuple

Number = Optional[str]

def _D(x: Number) -> Optional[Decimal]:
    if x is None:
        return None
    try:
        return Decimal(str(x))
    except (InvalidOperation, ValueError):
        return None

def _q2(d: Decimal) -> Decimal:
    # quantiza com 2 casas, half up (regra fiscal brasileira)
    return d.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

def _near(a: Number, b: Number, tol: Decimal = Decimal("0.02")) -> bool:
    da, db = _D(a), _D(b)
    if da is None or db is None:
        return False
    return abs(da - db) <= tol

def calc_tax(base: Number, aliquota_percent: Number) -> Optional[Decimal]:
    b = _D(base)
    a = _D(aliquota_percent)
    if b is None or a is None:
        return None
    return _q2(b * a / Decimal("100"))

def validate_tax_value(nome: str, base: Number, aliquota_percent: Number, informado: Number, tol: Decimal = Decimal("0.02")) -> Tuple[bool, Optional[str]]:
    """Valida um imposto simples: valor = base * aliquota% (com 2 casas)."""
    esperado = calc_tax(base, aliquota_percent)
    v_inf = _D(informado)
    if esperado is None or v_inf is None:
        return False, f"{nome}: base/aliquota/valor ausente"
    if abs(esperado - v_inf) <= tol:
        return True, None
    return False, f"{nome}: esperado {esperado} a partir de base {base} e alíquota {aliquota_percent}%, mas informado {informado}"

def validate_icms(base: Number, aliquota_percent: Number, valor_informado: Number, tol: Decimal = Decimal("0.02")) -> Tuple[bool, Optional[str]]:
    return validate_tax_value("ICMS", base, aliquota_percent, valor_informado, tol)

def sum_items(items: List[Dict], key: str) -> Optional[Decimal]:
    total = Decimal("0.00")
    has_any = False
    for it in items or []:
        v = _D(it.get(key))
        if v is not None:
            total += v
            has_any = True
    return _q2(total) if has_any else None

def validate_pis_cofins_items(items: List[Dict], totals: Dict, tol: Decimal = Decimal("0.02")) -> Tuple[bool, List[str]]:
    """
    Confere se a soma dos itens (PIS/COFINS) bate com os totais informados.
    Itens devem conter 'vPIS' e 'vCOFINS'. Totais com 'vPIS' e 'vCOFINS'.
    """
    issues: List[str] = []
    ok_all = True

    sum_pis = sum_items(items, "vPIS")
    sum_cof = sum_items(items, "vCOFINS")

    tot_pis = _D(totals.get("vPIS"))
    tot_cof = _D(totals.get("vCOFINS"))

    if sum_pis is not None and tot_pis is not None and abs(sum_pis - tot_pis) > tol:
        ok_all = False
        issues.append(f"PIS: soma itens {sum_pis} difere do total {tot_pis}")
    if sum_cof is not None and tot_cof is not None and abs(sum_cof - tot_cof) > tol:
        ok_all = False
        issues.append(f"COFINS: soma itens {sum_cof} difere do total {tot_cof}")

    return ok_all, issues

def validate_totals_consistency(totals: Dict, tol: Decimal = Decimal("0.02")) -> Tuple[bool, Optional[str]]:
    """
    vNF ≈ vProd + vFrete + vSeg + vOutro + vST + vIPI - vDesc
    Campos ausentes são tratados como zero.
    """
    def g(key: str) -> Decimal:
        v = _D(totals.get(key)) or Decimal("0.00")
        return v

    vNF = _D(totals.get("vNF"))
    if vNF is None:
        return False, "vNF ausente"

    expected = g("vProd") + g("vFrete") + g("vSeg") + g("vOutro") + g("vST") + g("vIPI") - g("vDesc")
    expected = _q2(expected)

    if abs(expected - vNF) <= tol:
        return True, None
    return False, f"Total vNF inconsistente: esperado {expected}, informado {vNF}"

def validate_document(nfe: Dict) -> Tuple[bool, List[str]]:
    """
    Validações básicas de um documento NFe.
    Espera um dict com:
      - 'totals': dict (vNF, vProd, vFrete, vSeg, vDesc, vOutro, vST, vIPI, vPIS, vCOFINS)
      - 'items': list de dicts com vPIS e vCOFINS (opcional)
      - 'icms': dict opcional com 'vBC', 'pICMS', 'vICMS' (ICMS de exemplo)

    Retorna (ok, issues).
    """
    issues: List[str] = []
    ok = True

    totals = nfe.get("totals", {}) or {}
    items = nfe.get("items", []) or []
    icms = nfe.get("icms", {}) or {}

    # 1) Consistência de totais
    ok_tot, err = validate_totals_consistency(totals)
    if not ok_tot:
        ok = False
        issues.append(err)

    # 2) PIS/COFINS itens vs totais
    ok_pc, errs_pc = validate_pis_cofins_items(items, totals)
    if not ok_pc:
        ok = False
        issues.extend(errs_pc)

    # 3) ICMS simples (se vier base/aliquota/valor)
    if icms:
        ok_icms, err_icms = validate_icms(icms.get("vBC"), icms.get("pICMS"), icms.get("vICMS"))
        if not ok_icms:
            ok = False
            issues.append(err_icms)

    return ok, issues
