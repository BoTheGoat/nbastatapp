"""Regenerate tests/golden/ from the current pipeline (synthetic data only).

Usage, from Python/:  python tests/make_golden.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]

import pandas as pd  # noqa: E402

from nba_pipeline.features import build_features  # noqa: E402
from nba_pipeline.model import train_models  # noqa: E402
from nba_pipeline.projections import build_matchup_projections  # noqa: E402
from synthetic_data import make_gamelogs  # noqa: E402

data = make_gamelogs()
raw = pd.concat([data["2024-25"], data["2025-26"]], ignore_index=True)
features = build_features(raw)
golden = os.path.join(HERE, "golden")
features.to_csv(os.path.join(golden, "nba_master_gamelogs.csv"), index=False)
features = pd.read_csv(os.path.join(golden, "nba_master_gamelogs.csv"), parse_dates=["GAME_DATE"])
proj = build_matchup_projections(features, train_models(features, verbose=False))
proj.to_csv(os.path.join(golden, "all_matchups_projections.csv"), index=False)
print("golden files written")
