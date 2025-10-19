from pathlib import Path
from src.extractors.xml_extractor import parse_nfe_xml, to_dataframe, parse_dir
from src.classifiers.operation_classifier import classify_operation
from src.classifiers.cfop_classifier import cfop_tipo, cfop_consistente_com_operacao
from src.classifiers.tax_classifier import detect_taxes, enrich_dataframe


def test_operation_and_cfop_consistency():
    fixtures = Path(__file__).parent / "fixtures"
    saida = parse_nfe_xml(str(fixtures / "sample_saida.xml"))
    entrada = parse_nfe_xml(str(fixtures / "sample_entrada.xml"))
    # operação
    assert classify_operation(saida) == "saida"
    assert classify_operation(entrada) == "entrada"
    # CFOP macro
    assert cfop_tipo(saida.itens[0].CFOP) == "saida"
    assert cfop_tipo(entrada.itens[0].CFOP) == "entrada"
    # consistência
    assert cfop_consistente_com_operacao(saida.itens[0].CFOP, classify_operation(saida))
    assert cfop_consistente_com_operacao(
        entrada.itens[0].CFOP, classify_operation(entrada)
    )


def test_tax_detection_and_enrich_df():
    fixtures = Path(__file__).parent / "fixtures"
    nfes = [
        parse_nfe_xml(str(fixtures / "sample_saida.xml")),
        parse_nfe_xml(str(fixtures / "sample_entrada.xml")),
    ]
    df = to_dataframe(nfes)
    df2 = enrich_dataframe(df.copy())
    # Saída tem PIS/COFINS e ICMS, entrada tem ICMS-ST
    taxes_saida = detect_taxes(nfes[0])
    taxes_entrada = detect_taxes(nfes[1])
    assert {"ICMS", "PIS", "COFINS"}.issubset(taxes_saida)
    assert "ICMS-ST" in taxes_entrada
    # Enriquecimento cria colunas booleanas
    for col in ["has_ICMS", "has_ICMS_ST", "has_PIS", "has_COFINS"]:
        assert col in df2.columns
