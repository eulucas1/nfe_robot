from __future__ import annotations
from google.cloud import storage, bigquery
from typing import List
from src.utils.config_loader import load_settings
from src.utils.logger import get_logger

logger = get_logger(__name__)

def get_storage_client() -> storage.Client:
    return storage.Client()

def get_bigquery_client() -> bigquery.Client:
    return bigquery.Client()

def list_buckets(project_id: str | None = None) -> List[str]:
    client = get_storage_client()
    buckets = client.list_buckets(project=project_id)
    return [b.name for b in buckets]

def sanity_check() -> None:
    """Quick sanity check: reads config and tries to instantiate clients."""
    cfg = load_settings()
    logger.info("Loaded config for env=%s, project=%s", cfg.app.env, cfg.gcp.project_id)
    _ = get_storage_client()
    _ = get_bigquery_client()
    logger.info("GCP clients instantiated successfully.")
