from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Iterable, Any
from lxml import etree
from src.utils.xml_helpers import NS, findtext, first_child


@dataclass
class NFeItem:
    nItem: int
    cProd: Optional[str] = None
    xProd: Optional[str] = None
    CFOP: Optional[str] = None
    NCM: Optional[str] = None
    qCom: Optional[str] = None
    vUnCom: Optional[str] = None
    vProd: Optional[str] = None
    CST: Optional[str] = None
    orig: Optional[str] = None
    vBC: Optional[str] = None
    pICMS: Optional[str] = None
    vICMS: Optional[str] = None
    vBCST: Optional[str] = None
    vICMSST: Optional[str] = None
    pPIS: Optional[str] = None
    vPIS: Optional[str] = None
    pCOFINS: Optional[str] = None
    vCOFINS: Optional[str] = None


@dataclass
class NFeBasic:
    chave_acesso: Optional[str] = None
    versao: Optional[str] = None
    ide: Dict[str, Optional[str]] = field(default_factory=dict)
    emit: Dict[str, Optional[str]] = field(default_factory=dict)
    dest: Dict[str, Optional[str]] = field(default_factory=dict)
    total: Dict[str, Optional[str]] = field(default_factory=dict)
    itens: List[NFeItem] = field(default_factory=list)


def _get_infNFe(root):
    if root.tag.endswith("nfeProc"):
        nfe = root.find("nfe:NFe", NS)
        if nfe is None:
            raise ValueError("XML nfeProc sem nó NFe")
        inf = nfe.find("nfe:infNFe", NS)
    elif root.tag.endswith("NFe"):
        inf = root.find("nfe:infNFe", NS)
    else:
        inf = root.find(".//{http://www.portalfiscal.inf.br/nfe}infNFe")
        if inf is None:
            raise ValueError("Não foi possível localizar infNFe no XML.")
    return inf


def _parse_ide(inf) -> Dict[str, Optional[str]]:
    ide = inf.find("nfe:ide", NS)
    return {
        "cUF": findtext(ide, "nfe:cUF"),
        "natOp": findtext(ide, "nfe:natOp"),
        "mod": findtext(ide, "nfe:mod"),
        "serie": findtext(ide, "nfe:serie"),
        "nNF": findtext(ide, "nfe:nNF"),
        "dhEmi": findtext(ide, "nfe:dhEmi") or findtext(ide, "nfe:dEmi"),
        "tpNF": findtext(ide, "nfe:tpNF"),
        "idDest": findtext(ide, "nfe:idDest"),
    }


def _parse_emit(inf) -> Dict[str, Optional[str]]:
    emit = inf.find("nfe:emit", NS)
    end = emit.find("nfe:enderEmit", NS) if emit is not None else None
    return {
        "CNPJ": findtext(emit, "nfe:CNPJ"),
        "CPF": findtext(emit, "nfe:CPF"),
        "xNome": findtext(emit, "nfe:xNome"),
        "IE": findtext(emit, "nfe:IE"),
        "CRT": findtext(emit, "nfe:CRT"),
        "UF": findtext(end, "nfe:UF"),
        "xMun": findtext(end, "nfe:xMun"),
    }


def _parse_dest(inf) -> Dict[str, Optional[str]]:
    dest = inf.find("nfe:dest", NS)
    end = dest.find("nfe:enderDest", NS) if dest is not None else None
    return {
        "CNPJ": findtext(dest, "nfe:CNPJ"),
        "CPF": findtext(dest, "nfe:CPF"),
        "xNome": findtext(dest, "nfe:xNome"),
        "IE": findtext(dest, "nfe:IE"),
        "indIEDest": findtext(dest, "nfe:indIEDest"),
        "UF": findtext(end, "nfe:UF"),
        "xMun": findtext(end, "nfe:xMun"),
    }


def _parse_total(inf) -> Dict[str, Optional[str]]:
    tot = inf.find("nfe:total/nfe:ICMSTot", NS)
    if tot is None:
        return {}
    keys = [
        "vBC",
        "vICMS",
        "vICMSDeson",
        "vFCP",
        "vBCST",
        "vST",
        "vFCPST",
        "vProd",
        "vFrete",
        "vSeg",
        "vDesc",
        "vIPI",
        "vPIS",
        "vCOFINS",
        "vNF",
    ]
    return {k: (tot.findtext(f"nfe:{k}", namespaces=NS) or None) for k in keys}


def _parse_icms(icms_node) -> Dict[str, Optional[str]]:
    if icms_node is None:
        return {}
    spec = first_child(
        icms_node,
        [
            "nfe:ICMS00",
            "nfe:ICMS20",
            "nfe:ICMS40",
            "nfe:ICMS60",
            "nfe:ICMS70",
            "nfe:ICMS10",
            "nfe:ICMS30",
            "nfe:ICMS51",
            "nfe:ICMS90",
            "nfe:ICMSSN101",
            "nfe:ICMSSN102",
            "nfe:ICMSSN201",
            "nfe:ICMSSN202",
            "nfe:ICMSSN500",
            "nfe:ICMSSN900",
        ],
    )
    if spec is None:
        return {}
    cst = spec.findtext("nfe:CST", namespaces=NS) or spec.findtext(
        "nfe:CSOSN", namespaces=NS
    )

    def tx(x):
        v = spec.findtext(f"nfe:{x}", namespaces=NS)
        return v if v not in ("", None) else None

    return {
        "orig": tx("orig"),
        "CST": cst,
        "vBC": tx("vBC"),
        "pICMS": tx("pICMS"),
        "vICMS": tx("vICMS"),
        "vBCST": tx("vBCST"),
        "vICMSST": tx("vICMSST"),
    }


def _parse_pis(pis_node) -> Dict[str, Optional[str]]:
    if pis_node is None:
        return {}
    spec = first_child(
        pis_node, ["nfe:PISAliq", "nfe:PISQtde", "nfe:PISNT", "nfe:PISOutr"]
    )
    if spec is None:
        return {}
    return {
        "pPIS": spec.findtext("nfe:pPIS", namespaces=NS),
        "vPIS": spec.findtext("nfe:vPIS", namespaces=NS),
    }


def _parse_cofins(cofins_node) -> Dict[str, Optional[str]]:
    if cofins_node is None:
        return {}
    spec = first_child(
        cofins_node,
        ["nfe:COFINSAliq", "nfe:COFINSQtde", "nfe:COFINSNT", "nfe:COFINSOutr"],
    )
    if spec is None:
        return {}
    return {
        "pCOFINS": spec.findtext("nfe:pCOFINS", namespaces=NS),
        "vCOFINS": spec.findtext("nfe:vCOFINS", namespaces=NS),
    }


def _parse_itens(inf) -> List[NFeItem]:
    itens: List[NFeItem] = []
    for det in inf.findall("nfe:det", NS):
        try:
            n_item = int(det.get("nItem", "0"))
        except ValueError:
            n_item = 0
        prod = det.find("nfe:prod", NS)
        imp = det.find("nfe:imposto", NS)
        icms = _parse_icms(imp.find("nfe:ICMS", NS) if imp is not None else None)
        pis = _parse_pis(imp.find("nfe:PIS", NS) if imp is not None else None)
        cof = _parse_cofins(imp.find("nfe:COFINS", NS) if imp is not None else None)
        itens.append(
            NFeItem(
                nItem=n_item,
                cProd=findtext(prod, "nfe:cProd"),
                xProd=findtext(prod, "nfe:xProd"),
                CFOP=findtext(prod, "nfe:CFOP"),
                NCM=findtext(prod, "nfe:NCM"),
                qCom=findtext(prod, "nfe:qCom"),
                vUnCom=findtext(prod, "nfe:vUnCom"),
                vProd=findtext(prod, "nfe:vProd"),
                CST=icms.get("CST"),
                orig=icms.get("orig"),
                vBC=icms.get("vBC"),
                pICMS=icms.get("pICMS"),
                vICMS=icms.get("vICMS"),
                vBCST=icms.get("vBCST"),
                vICMSST=icms.get("vICMSST"),
                pPIS=pis.get("pPIS"),
                vPIS=pis.get("vPIS"),
                pCOFINS=cof.get("pCOFINS"),
                vCOFINS=cof.get("vCOFINS"),
            )
        )
    return itens


def parse_nfe_xml(path: str) -> NFeBasic:
    parser = etree.XMLParser(remove_comments=True, recover=True, encoding="utf-8")
    tree = etree.parse(path, parser)
    root = tree.getroot()
    inf = _get_infNFe(root)
    chave = (inf.get("Id") or "").replace("NFe", "", 1)
    return NFeBasic(
        chave_acesso=chave or None,
        versao=inf.get("versao"),
        ide=_parse_ide(inf),
        emit=_parse_emit(inf),
        dest=_parse_dest(inf),
        total=_parse_total(inf),
        itens=_parse_itens(inf),
    )


def parse_to_dict(path: str) -> dict:
    d = parse_nfe_xml(path)
    return {
        "chave_acesso": d.chave_acesso,
        "versao": d.versao,
        "ide": d.ide,
        "emit": d.emit,
        "dest": d.dest,
        "total": d.total,
        "itens": [vars(i) for i in d.itens],
    }


def parse_many(paths: Iterable[str]) -> List[NFeBasic]:
    return [parse_nfe_xml(p) for p in paths]


def parse_dir(directory: str, pattern: str = "*.xml") -> List[NFeBasic]:
    import glob, os

    files = glob.glob(os.path.join(directory, pattern))
    return parse_many(files)


def _map_operacao(tpNF: Optional[str]) -> Optional[str]:
    if tpNF == "0":
        return "entrada"
    if tpNF == "1":
        return "saida"
    return None


def to_rows(nfe: NFeBasic) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    op = _map_operacao(nfe.ide.get("tpNF"))
    for it in nfe.itens:
        rows.append(
            {
                "chave_acesso": nfe.chave_acesso,
                "versao": nfe.versao,
                "dhEmi": nfe.ide.get("dhEmi"),
                "operacao": op,
                "emit_CNPJ": nfe.emit.get("CNPJ") or nfe.emit.get("CPF"),
                "emit_xNome": nfe.emit.get("xNome"),
                "dest_CNPJ": nfe.dest.get("CNPJ") or nfe.dest.get("CPF"),
                "dest_xNome": nfe.dest.get("xNome"),
                "ide_mod": nfe.ide.get("mod"),
                "ide_serie": nfe.ide.get("serie"),
                "ide_nNF": nfe.ide.get("nNF"),
                "nItem": it.nItem,
                "cProd": it.cProd,
                "xProd": it.xProd,
                "CFOP": it.CFOP,
                "NCM": it.NCM,
                "qCom": it.qCom,
                "vUnCom": it.vUnCom,
                "vProd": it.vProd,
                "orig": it.orig,
                "CST": it.CST,
                "vBC": it.vBC,
                "pICMS": it.pICMS,
                "vICMS": it.vICMS,
                "vBCST": it.vBCST,
                "vICMSST": it.vICMSST,
                "pPIS": it.pPIS,
                "vPIS": it.vPIS,
                "pCOFINS": it.pCOFINS,
                "vCOFINS": it.vCOFINS,
                "tot_vNF": nfe.total.get("vNF"),
                "tot_vProd": nfe.total.get("vProd"),
            }
        )
    return rows


def to_dataframe(nfes: List[NFeBasic]):
    import pandas as pd

    all_rows: List[Dict[str, Any]] = []
    for nfe in nfes:
        all_rows.extend(to_rows(nfe))
    df = pd.DataFrame(all_rows)
    if df.empty:
        return df
    first = [
        "chave_acesso",
        "versao",
        "dhEmi",
        "operacao",
        "emit_CNPJ",
        "emit_xNome",
        "dest_CNPJ",
        "dest_xNome",
        "ide_mod",
        "ide_serie",
        "ide_nNF",
    ]
    item = [
        "nItem",
        "cProd",
        "xProd",
        "CFOP",
        "NCM",
        "qCom",
        "vUnCom",
        "vProd",
        "orig",
        "CST",
        "vBC",
        "pICMS",
        "vICMS",
        "vBCST",
        "vICMSST",
        "pPIS",
        "vPIS",
        "pCOFINS",
        "vCOFINS",
    ]
    totals = ["tot_vNF", "tot_vProd"]
    cols = [c for c in first + item + totals if c in df.columns] + [
        c for c in df.columns if c not in first + item + totals
    ]
    return df[cols]
