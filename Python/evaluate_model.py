"""Re-run the walk-forward evaluation on an existing nba_master_gamelogs.csv
without downloading anything or training a new production model.

Usage: python evaluate_model.py [--step-days 7] [--test-start 2025-11-20]
"""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import argparse
import logging

import pandas as pd

from nba_pipeline.config import output_path
from nba_pipeline.evaluate import report_text, summarize, walk_forward


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--step-days', type=int, default=7)
    p.add_argument('--test-start', default=None)
    args = p.parse_args()
    df = pd.read_csv(output_path('nba_master_gamelogs.csv'), parse_dates=['GAME_DATE'])
    preds = walk_forward(df, test_start=args.test_start, step_days=args.step_days)
    preds.to_csv(output_path('evaluation_predictions.csv'), index=False)
    text = report_text(summarize(preds), summarize(preds, by='minutes'), summarize(preds, by='home'))
    with open(output_path('evaluation_report.txt'), 'w') as f:
        f.write(text + "\n")
    print(text)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
