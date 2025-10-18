"""Checks if GOOGLE_APPLICATION_CREDENTIALS (or user auth) allows listing GCS buckets."""
import os
from src.integrations.gcp_integration import list_buckets
from src.utils.config_loader import load_settings
from src.utils.logger import get_logger

logger = get_logger("check_gcp_conn")

def main():
    print("=== nfe_robot | Checagem GCP ===")
    creds = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if creds and os.path.isfile(creds):
        logger.info("Usando credenciais do arquivo apontado em GOOGLE_APPLICATION_CREDENTIALS.")
    else:
        logger.info("Nenhum arquivo de credencial definido. Tentando autenticação padrão do gcloud...")

    cfg = load_settings()
    try:
        buckets = list_buckets(project_id=cfg.gcp.project_id)
        print("Buckets no projeto:", buckets)
        print("✅ Conexão GCP OK!")
    except Exception as e:
        print("❌ Falha ao listar buckets:", e)
        print("Dicas:")
        print(" - Execute: gcloud auth application-default login")
        print(" - Ou defina GOOGLE_APPLICATION_CREDENTIALS apontando para um Service Account JSON válido.")
        print(" - Verifique se o projeto e as permissões estão corretos.")

if __name__ == "__main__":
    main()
