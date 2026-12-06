"""Compute last-5/last-10 averages from player_game_logs and store them in
player_aggregates (one current row per player)."""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import logging
import sys

from nba_pipeline.db import get_connection
from nba_pipeline.loaders import load_aggregates


def main():
    conn = get_connection()
    if conn is None:
        print("Database connection failed.")
        return False
    try:
        n = load_aggregates(conn)
        print(f"{n} rows written to player_aggregates")
        return True
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if main() else 1)
