from src.validators.nfe_validator import compute_dv, validate_chave, validate_xml_basic
from pathlib import Path

def test_compute_dv_example():
    base43 = "3525101234567800012355001000000001100000000"
    assert compute_dv(base43) == 0

def test_validate_chave_ok():
    k = "35251012345678000123550010000000011000000000"
    ok, errs = validate_chave(k)
    assert ok and not errs

def test_validate_xml_basic_flags_invalid_chave():
    xml = Path(__file__).parent / "fixtures" / "sample_saida_invalid.xml"
    res = validate_xml_basic(str(xml))
    assert res.chave is not None
    assert not res.ok
    assert any(("DV inválido" in e) or ("44 dígitos" in e) for e in res.erros)
