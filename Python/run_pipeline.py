"""The whole pipeline in one command:

  fetch game logs once -> features -> evaluate -> train -> projections CSV
  -> MySQL (players, game logs, last-5/10 aggregates, projections)

Usage: python run_pipeline.py [--seasons 2025-26,2026-27] [--from-cache]
                              [--no-db] [--no-eval] [--charts]
  --seasons     default: last season and the current one (or NBA_SEASONS)
  --from-cache  use saved raw game logs, even for the current season
  --no-db       stop after writing the CSVs
  --no-eval     skip the walk-forward evaluation (much faster)
  --charts      also draw the exploratory charts

Settings come from a .env file (copy .env.example). Files go to Python/output.
Exits with code 1 on failure, so a scheduler can tell.
"""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import argparse
import logging
import sys

from nba_pipeline import pipeline
from nba_pipeline.ingest import FetchError


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--seasons', help='comma-separated, e.g. 2025-26,2026-27')
    p.add_argument('--from-cache', action='store_true')
    p.add_argument('--no-db', action='store_true')
    p.add_argument('--no-eval', action='store_true')
    p.add_argument('--charts', action='store_true')
    args = p.parse_args(argv)
    seasons = [s.strip() for s in args.seasons.split(',')] if args.seasons else None

    try:
        raw = pipeline.fetch_raw(seasons, use_cache=args.from_cache)
    except FetchError as e:
        print(f"{e}\nstats.nba.com did not answer. Try again in a few minutes, or use --from-cache.")
        return False
    df = pipeline.make_features(raw)
    projections, meta = pipeline.train_and_project(df, charts=args.charts, evaluation=not args.no_eval)
    if args.no_db:
        return True
    return pipeline.load_database(raw, projections, meta)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    sys.exit(0 if main() else 1)
