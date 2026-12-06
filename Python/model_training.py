"""Fetch game logs, build features, draw charts, evaluate, train and write
projections.

Outputs (in NBA_OUTPUT_DIR, default this folder):
  nba_master_gamelogs.csv        features for every player-game
  evaluation_report.txt          walk-forward accuracy vs baselines
  evaluation_predictions.csv     every walk-forward prediction
  models/<version>.joblib/.json  the trained model and its metadata
  all_matchups_projections.csv   projections, tagged with the model version
  charts (PNG and HTML)

Usage: python model_training.py [--no-charts] [--no-eval] [--from-csv]
  --from-csv  reuse nba_master_gamelogs.csv instead of downloading again
"""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import logging
import sys

import pandas as pd

from nba_pipeline import model_store
from nba_pipeline.config import output_dir, output_path
from nba_pipeline.evaluate import headline, report_text, summarize, walk_forward
from nba_pipeline.features import build_features
from nba_pipeline.ingest import FetchError, fetch_gamelogs
from nba_pipeline.model import train_models
from nba_pipeline.projections import build_matchup_projections

SEASONS = ['2024-25', '2025-26']


def get_multi_season_gamelogs(seasons_list):
    """All game types for each season; stops on the first failed season."""
    return fetch_gamelogs(seasons_list, stop_on_error=True)


def load_features(seasons, from_csv):
    if from_csv:
        return pd.read_csv(output_path('nba_master_gamelogs.csv'), parse_dates=['GAME_DATE'])
    raw = get_multi_season_gamelogs(seasons)
    if raw is None:
        return None
    df = build_features(raw)
    df.to_csv(output_path('nba_master_gamelogs.csv'), index=False)
    print(f"{len(df)} total records saved.")
    return df


def evaluate(df):
    try:
        preds = walk_forward(df)
    except ValueError as e:
        print(f"Skipping evaluation: {e}")
        return None
    preds.to_csv(output_path('evaluation_predictions.csv'), index=False)
    summary = summarize(preds)
    text = report_text(summary, summarize(preds, by='minutes'), summarize(preds, by='home'))
    with open(output_path('evaluation_report.txt'), 'w') as f:
        f.write(text + "\n")
    print(text)
    return headline(summary)


def run(seasons=SEASONS, charts=True, evaluation=True, from_csv=False):
    try:
        df = load_features(seasons, from_csv)
    except FetchError as e:
        print(e)
        return False
    if df is None:
        print("Process failed. No data was returned from the API.")
        return False

    if charts:
        from nba_pipeline.charts import make_charts
        make_charts(df, output_dir())

    results = evaluate(df) if evaluation else None

    version = model_store.new_version()
    trained = train_models(df)
    model_store.save(trained, version, output_dir(), evaluation=results)

    projections = build_matchup_projections(df, trained, model_version=version)
    print(f"\nProjections generated with model {version}. Sample:")
    print(projections.head())
    projections.to_csv(output_path('all_matchups_projections.csv'), index=False)
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ok = run(charts="--no-charts" not in sys.argv,
             evaluation="--no-eval" not in sys.argv,
             from_csv="--from-csv" in sys.argv)
    sys.exit(0 if ok else 1)
