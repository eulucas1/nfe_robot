from decimal import Decimal
from src.validators.tax_validator import (
    calc_tax, validate_tax_value, validate_icms,
    validate_totals_consistency, validate_pis_cofins_items, validate_document
)
from src.validators.nfe_validator import compute_dv, validate_chave

def test_validate_chave_ok_from_43_digits():
    base43 = "3519071234567800012355001000000001199999999"
    dv = compute_dv(base43)
    chave = base43 + str(dv)
    ok, _ = validate_chave(chave)
    assert ok

def test_icms_ok_and_fail():
    ok, err = validate_icms("1000.00", "18", "180.00")
    assert ok and err is None
    ok2, err2 = validate_icms("1000.00", "18", "175.00")
    assert not ok2 and "esperado" in err2.lower()

def test_pis_cofins_sum_vs_totals():
    items = [
        {"vPIS":"1.65","vCOFINS":"7.60"},
        {"vPIS":"3.30","vCOFINS":"15.20"},
    ]
    totals = {"vPIS":"4.95","vCOFINS":"22.80"}
    ok, issues = validate_pis_cofins_items(items, totals)
    assert ok and not issues

    totals_bad = {"vPIS":"5.10","vCOFINS":"22.80"}
    ok2, issues2 = validate_pis_cofins_items(items, totals_bad)
    assert not ok2 and any("PIS" in s for s in issues2)

def test_totals_consistency_ok():
    totals = {
        "vProd":"100.00",
        "vFrete":"10.00",
        "vSeg":"0.00",
        "vDesc":"5.00",
        "vOutro":"2.00",
        "vST":"0.00",
        "vIPI":"0.00",
        "vNF":"107.00"
    }
    ok, err = validate_totals_consistency(totals)
    assert ok and err is None

def test_validate_document_aggregate():
    nfe = {
        "totals": {
            "vProd":"200.00","vFrete":"0.00","vSeg":"0.00","vDesc":"0.00","vOutro":"0.00",
            "vST":"0.00","vIPI":"0.00","vPIS":"3.30","vCOFINS":"15.20","vNF":"200.00"
        },
        "items":[{"vPIS":"1.65","vCOFINS":"7.60"},{"vPIS":"1.65","vCOFINS":"7.60"}],
        "icms":{"vBC":"200.00","pICMS":"18","vICMS":"36.00"}
    }
    ok, issues = validate_document(nfe)
    assert ok and not issues
