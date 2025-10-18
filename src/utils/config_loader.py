from __future__ import annotations
import os
from dataclasses import dataclass
from typing import Any, Dict
import yaml
from dotenv import load_dotenv

# Load .env once
load_dotenv(override=True)

def _env(var: str, default: str | None = None) -> str | None:
    return os.getenv(var, default)

@dataclass
class AppConfig:
    name: str
    env: str

@dataclass
class GCPConfig:
    project_id: str
    location: str
    gcs_bucket: str
    bq_dataset: str

@dataclass
class LoggingConfig:
    level: str = "INFO"

@dataclass
class Settings:
    app: AppConfig
    gcp: GCPConfig
    logging: LoggingConfig

def load_settings() -> Settings:
    app_env = os.getenv("APP_ENV", "dev")
    cfg_path = os.path.join("config", f"{app_env}.yaml")
    with open(cfg_path, "r", encoding="utf-8") as f:
        raw = os.path.expandvars(f.read())
        data = yaml.safe_load(raw)

    app = AppConfig(**data["app"])
    gcp = GCPConfig(**data["gcp"])
    logging_cfg = LoggingConfig(**data.get("logging", {}))
    return Settings(app=app, gcp=gcp, logging=logging_cfg)
