"""Load the model's projection CSV into matchup_projections, and record the
model run and every projection in model_runs / projection_history.

Usage: python load_matchup_projections.py [path/to/all_matchups_projections.csv]
Defaults to Python/output/all_matchups_projections.csv (or NBA_OUTPUT_DIR),
the file model_training.py writes. run_pipeline.py does this step for you.
"""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import logging
import os
import sys

import pandas as pd

from nba_pipeline import model_store
from nba_pipeline.config import output_path
from nba_pipeline.db import SchemaError, check_schema, get_connection
from nba_pipeline.loaders import load_projections


def _model_meta(df, csv_path):
    if 'MODEL_VERSION' not in df.columns:
        return None
    versions = df['MODEL_VERSION'].dropna().unique()
    if len(versions) != 1:
        raise ValueError(f"Expected one model version in {csv_path}, found {list(versions)}")
    try:
        return model_store.load_metadata(versions[0], os.path.dirname(os.path.abspath(csv_path)))
    except FileNotFoundError:
        print(f"Model metadata for {versions[0]} not found; projection history will be skipped.")
        df.drop(columns=['MODEL_VERSION'], inplace=True)
        return None


def main(csv_path=None):
    csv_path = csv_path or output_path("all_matchups_projections.csv")
    if not os.path.exists(csv_path):
        print(f"{csv_path} does not exist yet. Run model_training.py (or run_pipeline.py) first.")
        return False
    df = pd.read_csv(csv_path)
    meta = _model_meta(df, csv_path)
    conn = get_connection()
    if conn is None:
        print("Database connection failed. Check the NBA_DB_* settings in your .env file.")
        return False
    try:
        check_schema(conn)
        n = load_projections(conn, df, model_meta=meta)
        version = meta['model_version'] if meta else 'unversioned'
        print(f"Matchup projections inserted successfully ({n} rows, model {version})")
        return True
    except SchemaError as e:
        print(e)
        return False
    finally:
        conn.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if main(sys.argv[1] if len(sys.argv) > 1 else None) else 1)
