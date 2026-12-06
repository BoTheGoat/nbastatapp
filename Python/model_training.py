"""Fetch game logs, build features, draw charts, train the models and write
projections. Same steps and outputs as before; the code now lives in
nba_pipeline/.

Outputs (in NBA_OUTPUT_DIR, default this folder):
  nba_master_gamelogs.csv, all_matchups_projections.csv, and the charts.

Usage: python model_training.py [--no-charts]
"""
import logging
import sys

from nba_pipeline.config import output_dir, output_path
from nba_pipeline.features import build_features
from nba_pipeline.ingest import FetchError, fetch_gamelogs
from nba_pipeline.model import train_models
from nba_pipeline.projections import build_matchup_projections

SEASONS = ['2024-25', '2025-26']


def get_multi_season_gamelogs(seasons_list):
    """All game types for each season; stops on the first failed season."""
    return fetch_gamelogs(seasons_list, stop_on_error=True)


def run(seasons=SEASONS, charts=True):
    try:
        raw = get_multi_season_gamelogs(seasons)
    except FetchError as e:
        print(e)
        return False
    if raw is None:
        print("Process failed. No data was returned from the API.")
        return False

    df = build_features(raw)
    df.to_csv(output_path('nba_master_gamelogs.csv'), index=False)
    print(f"{len(df)} total records saved.")

    if charts:
        from nba_pipeline.charts import make_charts
        make_charts(df, output_dir())

    trained = train_models(df)
    projections = build_matchup_projections(df, trained)
    print("\nProjections generated! Here is a sample for the first player:")
    print(projections.head())
    projections.to_csv(output_path('all_matchups_projections.csv'), index=False)
    return True


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if run(charts="--no-charts" not in sys.argv) else 1)
