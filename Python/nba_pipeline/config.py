"""Settings read from environment variables or a .env file.

A .env file in the repository root or in Python/ is read automatically
(variables already set in the environment win). Copy .env.example to .env
and edit it; nothing needs to be exported by hand, on Windows or elsewhere.

    NBA_DB_HOST      (default: localhost)
    NBA_DB_PORT      (default: 3306)
    NBA_DB_USER      (default: root)
    NBA_DB_PASSWORD  (default: empty)
    NBA_DB_NAME      (default: prediction_modeldb)
    NBA_OUTPUT_DIR   (default: Python/output) where CSVs, models and charts
                     are written. A relative path is relative to Python/,
                     not to the folder the script is started from.
    NBA_SEASONS      (default: last season and the current one, worked out
                     from today's date) comma-separated, e.g. 2025-26,2026-27
    NBA_ACTIVE_DAYS  (default: 30) only project players who played within
                     this many days of the latest game in the data
    NBA_API_PAUSE    (default: 2) seconds to wait between nba_api requests
    NBA_API_TIMEOUT  (default: 60) seconds before an nba_api request gives up
    NBA_API_RETRIES  (default: 3) attempts per nba_api request
"""
import os
from dataclasses import dataclass
from datetime import date

PYTHON_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_DIR = os.path.dirname(PYTHON_DIR)


def _load_dotenv():
    try:
        from dotenv import load_dotenv
    except ImportError:  # python-dotenv not installed: environment only
        return
    for folder in (PYTHON_DIR, REPO_DIR):
        path = os.path.join(folder, ".env")
        if os.path.exists(path):
            load_dotenv(path, override=False)


_load_dotenv()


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
    path = os.environ.get("NBA_OUTPUT_DIR") or "output"
    if not os.path.isabs(path):
        path = os.path.join(PYTHON_DIR, path)
    os.makedirs(path, exist_ok=True)
    return path


def output_path(filename: str) -> str:
    return os.path.join(output_dir(), filename)


def season_for(day: date) -> str:
    """NBA season id for a date, e.g. 2026-12-20 -> '2026-27'.

    A season is counted from October (opening night is in late October);
    July to September belong to the season that just ended."""
    start = day.year if day.month >= 10 else day.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


def previous_season(season: str) -> str:
    start = int(season[:4]) - 1
    return f"{start}-{(start + 1) % 100:02d}"


def default_seasons(today: date = None) -> list:
    """NBA_SEASONS if set, otherwise last season and the current one."""
    env = os.environ.get("NBA_SEASONS", "").strip()
    if env:
        return [s.strip() for s in env.split(",") if s.strip()]
    current = season_for(today or date.today())
    return [previous_season(current), current]


def active_days() -> int:
    return int(os.environ.get("NBA_ACTIVE_DAYS", "30"))


def api_pause_seconds() -> float:
    return float(os.environ.get("NBA_API_PAUSE", "2"))


def api_timeout_seconds() -> float:
    return float(os.environ.get("NBA_API_TIMEOUT", "60"))


def api_retries() -> int:
    return max(1, int(os.environ.get("NBA_API_RETRIES", "3")))
