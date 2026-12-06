"""Fetch regular-season game logs and store them in player_game_logs.

Also fills the players table first, because player_game_logs has a
foreign key to it.
"""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import logging
import sys

from nba_daily_stats import get_multi_season_gamelogs
from nba_pipeline.db import get_connection
from nba_pipeline.loaders import load_game_logs

SEASONS = ['2025-26']


def load_data(seasons=SEASONS):
    df = get_multi_season_gamelogs(seasons)
    if df is None:
        print("No data fetched.")
        return False
    conn = get_connection()
    if conn is None:
        print("Database connection failed.")
        return False
    try:
        n = load_game_logs(conn, df)
        print(f"Data inserted successfully! ({n} rows)")
        return True
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if load_data() else 1)
