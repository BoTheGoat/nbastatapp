"""The steps of a pipeline run, shared by run_pipeline.py and model_training.py.

fetch -> features -> (charts) -> (evaluation) -> train -> projections CSV
-> (database: players, game logs, aggregates, projections)

Game logs are downloaded once per run and reused by every step, including
the database load. Everything is written under config.output_dir().
"""
import logging

import pandas as pd

from . import model_store
from .config import default_seasons, output_dir, output_path
from .evaluate import headline, report_text, summarize, walk_forward
from .features import build_features
from .ingest import fetch_seasons
from .model import train_models
from .projections import build_matchup_projections

log = logging.getLogger(__name__)

FEATURES_CSV = 'nba_master_gamelogs.csv'
PROJECTIONS_CSV = 'all_matchups_projections.csv'


def fetch_raw(seasons=None, use_cache=False):
    """Raw game logs for the seasons (default: last season and this one).
    Raises ingest.FetchError if a season cannot be downloaded or read."""
    seasons = seasons or default_seasons()
    print(f"Seasons: {', '.join(seasons)}")
    return fetch_seasons(seasons, output_path('raw'), use_cache=use_cache)


def make_features(raw):
    df = build_features(raw)
    df.to_csv(output_path(FEATURES_CSV), index=False)
    print(f"{len(df)} player-games with features saved to {output_path(FEATURES_CSV)}")
    return df


def saved_features():
    return pd.read_csv(output_path(FEATURES_CSV), parse_dates=['GAME_DATE'])


def evaluate(df):
    """Walk-forward evaluation; writes the report and returns the headline."""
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


def train_and_project(df, charts=False, evaluation=True):
    """Train, save the model and write the projections CSV.
    Returns (projections DataFrame, model metadata)."""
    if charts:
        from .charts import make_charts
        make_charts(df, output_dir())
    results = evaluate(df) if evaluation else None
    version = model_store.new_version()
    trained = train_models(df)
    meta = model_store.save(trained, version, output_dir(), evaluation=results)
    projections = build_matchup_projections(df, trained, model_version=version)
    projections.to_csv(output_path(PROJECTIONS_CSV), index=False)
    print(f"\n{len(projections)} projections from model {version} saved to {output_path(PROJECTIONS_CSV)}")
    return projections, meta


def load_database(raw, projections, meta):
    """Write players, game logs, aggregates and projections to MySQL.
    Returns False (after printing why) if the database is unreachable or
    needs a migration."""
    from .db import SchemaError, check_schema, get_connection
    from .loaders import load_aggregates, load_game_logs, load_projections

    conn = get_connection()
    if conn is None:
        print("Database connection failed. Check the NBA_DB_* settings in your .env file.")
        return False
    try:
        check_schema(conn)
        n_logs = load_game_logs(conn, raw)
        n_agg = load_aggregates(conn)
        n_proj = load_projections(conn, projections, model_meta=meta)
        print(f"Database updated: {n_logs} game logs, {n_agg} player aggregates, "
              f"{n_proj} projections (model {meta['model_version']})")
        return True
    except SchemaError as e:
        print(e)
        return False
    finally:
        conn.close()
