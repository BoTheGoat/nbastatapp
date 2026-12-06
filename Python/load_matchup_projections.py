"""Load the model's projection CSV into matchup_projections.

Usage: python load_matchup_projections.py [path/to/all_matchups_projections.csv]
Defaults to all_matchups_projections.csv in NBA_OUTPUT_DIR (or this folder).
"""
import logging
import sys

import pandas as pd

from nba_pipeline.config import output_path
from nba_pipeline.db import get_connection
from nba_pipeline.loaders import load_projections


def main(csv_path=None):
    csv_path = csv_path or output_path("all_matchups_projections.csv")
    df = pd.read_csv(csv_path)
    conn = get_connection()
    if conn is None:
        print("Database connection failed.")
        return False
    try:
        n = load_projections(conn, df)
        print(f"Matchup projections inserted successfully ({n} rows)")
        return True
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if main(sys.argv[1] if len(sys.argv) > 1 else None) else 1)
