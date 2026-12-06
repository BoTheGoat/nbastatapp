"""Settings read from environment variables.

Defaults match the original hardcoded values, so an existing local setup
keeps working without any changes. Set these variables to override them:

    NBA_DB_HOST      (default: localhost)
    NBA_DB_PORT      (default: 3306)
    NBA_DB_USER      (default: root)
    NBA_DB_PASSWORD  (default: empty)
    NBA_DB_NAME      (default: prediction_modeldb)
    NBA_OUTPUT_DIR   (default: current folder) where CSVs and charts are written
    NBA_API_PAUSE    (default: 2) seconds to wait between nba_api requests
"""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class DBConfig:
    host: str
    port: int
    user: str
    password: str
    database: str


def db_config() -> DBConfig:
    return DBConfig(
        host=os.environ.get("NBA_DB_HOST", "localhost"),
        port=int(os.environ.get("NBA_DB_PORT", "3306")),
        user=os.environ.get("NBA_DB_USER", "root"),
        password=os.environ.get("NBA_DB_PASSWORD", ""),
        database=os.environ.get("NBA_DB_NAME", "prediction_modeldb"),
    )


def output_dir() -> str:
    path = os.environ.get("NBA_OUTPUT_DIR", ".")
    os.makedirs(path, exist_ok=True)
    return path


def output_path(filename: str) -> str:
    return os.path.join(output_dir(), filename)


def api_pause_seconds() -> float:
    return float(os.environ.get("NBA_API_PAUSE", "2"))
