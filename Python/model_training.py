"""Fetch game logs, build features, evaluate, train and write projections.
Does not touch the database; run_pipeline.py does everything in one go.

Outputs (in Python/output unless NBA_OUTPUT_DIR says otherwise):
  raw/<season>.csv               downloaded game logs (finished seasons are reused)
  nba_master_gamelogs.csv        features for every player-game
  evaluation_report.txt          walk-forward accuracy vs baselines
  evaluation_predictions.csv     every walk-forward prediction
  models/<version>.joblib/.json  the trained model and its metadata
  all_matchups_projections.csv   projections, tagged with the model version
  charts (PNG and HTML)          only with --charts

Usage: python model_training.py [--charts] [--no-eval] [--from-csv] [--from-cache]
  --from-csv    reuse nba_master_gamelogs.csv instead of fetching and rebuilding
  --from-cache  use saved raw game logs, even for the current season
"""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import logging
import sys

from nba_pipeline import pipeline
from nba_pipeline.ingest import FetchError


def run(seasons=None, charts=False, evaluation=True, from_csv=False, from_cache=False):
    try:
        df = pipeline.saved_features() if from_csv else pipeline.make_features(
            pipeline.fetch_raw(seasons, use_cache=from_cache))
    except FetchError as e:
        print(f"{e}\nstats.nba.com did not answer. Try again in a few minutes, or use --from-cache.")
        return False
    except FileNotFoundError as e:
        print(f"{e}\nRun once without --from-csv first.")
        return False
    pipeline.train_and_project(df, charts=charts, evaluation=evaluation)
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ok = run(charts="--charts" in sys.argv,
             evaluation="--no-eval" not in sys.argv,
             from_csv="--from-csv" in sys.argv,
             from_cache="--from-cache" in sys.argv)
    sys.exit(0 if ok else 1)
