from __future__ import annotations

import argparse
import os
from typing import Dict, List, Mapping, Union
import pandas as pd

from src.ingestion.csv_excel_loader import load_table, normalize_dataframe
from src.ingestion.merger import merge_sources, MERGEABLE_COLS

DFLike = Union[pd.DataFrame, List[Mapping[str, object]]]

SUPPORTED_EXT = {
    ".csv",
    ".txt",
    ".tsv",
    ".xlsx",
    ".xlsm",
    ".xml",
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
}


def _is_supported(path: str) -> bool:
    return os.path.splitext(path.lower())[1] in SUPPORTED_EXT


def _load_xml(path: str) -> pd.DataFrame | None:
    try:
        from src.extractors.xml_extractor import parse_nfe_xml, parse_to_dict
    except Exception:
        return None
    try:
        data = parse_to_dict(parse_nfe_xml(path))
        # adapta chaves ao nosso canônico
        df = pd.DataFrame(
            [
                {
                    "chave_acesso": data.get("chave_acesso"),
                    "emit_CNPJ": data.get("emit_CNPJ"),
                    "dest_CNPJ": data.get("dest_CNPJ"),
                    "nNF": data.get("nNF"),
                    "serie": data.get("serie"),
                    "vNF": data.get("vNF"),
                    "dhEmi": data.get("dhEmi"),
                }
            ]
        )
        return normalize_dataframe(df)
    except Exception:
        return None


def _load_pdf(path: str) -> pd.DataFrame | None:
    try:
        from src.extractors.pdf_extractor import parse_danfe_pdf
    except Exception:
        return None
    try:
        data = parse_danfe_pdf(path)
        df = pd.DataFrame([data])
        return normalize_dataframe(df)
    except Exception:
        return None


def _load_image(path: str) -> pd.DataFrame | None:
    try:
        from src.extractors.image_extractor import parse_danfe_image
    except Exception:
        return None
    try:
        data = parse_danfe_image(path)
        df = pd.DataFrame([data])
        return normalize_dataframe(df)
    except Exception:
        return None


def collect_sources(paths: List[str]) -> Dict[str, DFLike]:
    """
    Carrega e normaliza todas as fontes encontradas nos caminhos fornecidos.
    Retorna dict {label: DataFrame/records}.
    """
    sources: Dict[str, DFLike] = {}
    csv_i, xlsx_i, xml_i, pdf_i, img_i = 0, 0, 0, 0, 0

    files: List[str] = []
    for p in paths:
        if not os.path.exists(p):
            print(f"[WARN] Caminho não encontrado e será ignorado: {p}")
            continue
        if os.path.isdir(p):
            for root, _, names in os.walk(p):
                for n in names:
                    full = os.path.join(root, n)
                    if _is_supported(full):
                        files.append(full)
        else:
            if _is_supported(p):
                files.append(p)

    for f in files:
        ext = os.path.splitext(f.lower())[1]
        if ext in {".csv", ".txt", ".tsv", ".xlsx", ".xlsm"}:
            df = load_table(f)
            if df is not None and not df.empty:
                label = "csv" if ext in {".csv", ".txt", ".tsv"} else "xlsx"
                idx = csv_i if label == "csv" else xlsx_i
                sources[f"{label}{idx}"] = df
                if label == "csv":
                    csv_i += 1
                else:
                    xlsx_i += 1
        elif ext == ".xml":
            df = _load_xml(f)
            if df is not None and not df.empty:
                sources[f"xml{xml_i}"] = df
                xml_i += 1
        elif ext == ".pdf":
            df = _load_pdf(f)
            if df is not None and not df.empty:
                sources[f"pdf{pdf_i}"] = df
                pdf_i += 1
        elif ext in {".png", ".jpg", ".jpeg"}:
            df = _load_image(f)
            if df is not None and not df.empty:
                sources[f"ocr{img_i}"] = df
                img_i += 1

    return sources


def run_local_batch(
    inputs: List[str], out_csv: str, priority: List[str] | None = None
) -> str:
    """
    Executa a fusão local e grava um CSV consolidado com colunas canônicas.
    Retorna o caminho do CSV gerado.
    """
    sources = collect_sources(inputs)
    if not sources:
        # cria CSV vazio com header
        pd.DataFrame(columns=MERGEABLE_COLS).to_csv(out_csv, index=False)
        return out_csv

    # prioridade padrão: XML > CSV > XLSX > PDF > OCR (mais confiável -> menos)
    present = list(sources.keys())
    if priority is None:
        order = []
        order += [k for k in present if k.startswith("xml")]
        order += [k for k in present if k.startswith("csv")]
        order += [k for k in present if k.startswith("xlsx")]
        order += [k for k in present if k.startswith("pdf")]
        order += [k for k in present if k.startswith("ocr")]
        priority = order
    else:
        # mantém apenas labels existentes
        priority = [p for p in priority if p in present]

    merged = merge_sources(sources, priority=priority)
    # garante ordem das colunas
    cols = [c for c in MERGEABLE_COLS if c in merged.columns]
    merged = merged[cols]
    os.makedirs(os.path.dirname(out_csv) or ".", exist_ok=True)
    merged.to_csv(out_csv, index=False)
    return out_csv


def _build_argparser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        description="NFe Robot - Lote local -> CSV consolidado"
    )
    ap.add_argument("--out", required=True, help="Caminho do CSV de saída")
    ap.add_argument(
        "inputs",
        nargs="+",
        help="Arquivos ou diretórios a varrer (csv,xlsx,xml,pdf,imagens)",
    )
    return ap


def main():
    ap = _build_argparser()
    args = ap.parse_args()
    out = run_local_batch(args.inputs, args.out)
    print(out)


if __name__ == "__main__":
    main()
