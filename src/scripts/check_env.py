"""Basic environment check: ensures key libraries can be imported and prints versions."""
import importlib

LIBS = [
    "pandas",
    "numpy",
    "pdfplumber",
    "PyPDF2",
    "fitz",  # pymupdf
    "lxml",
    "pytesseract",
    "PIL",
    "selenium",
    "bs4",
    "google.cloud.storage",
    "google.cloud.bigquery",
    "googleapiclient.discovery",
    "yaml",
    "dotenv",
    "requests",
]

def main():
    print("=== nfe_robot | Etapa 1 — Check de Ambiente ===")
    ok = True
    for lib in LIBS:
        try:
            importlib.import_module(lib)
            print(f"✔ {lib}")
        except Exception as e:
            ok = False
            print(f"❌ {lib} -> {e}")
    if ok:
        print("✅ Ambiente OK!")
    else:
        print("⚠ Existem problemas. Revise as instalações acima.")

if __name__ == "__main__":
    main()
