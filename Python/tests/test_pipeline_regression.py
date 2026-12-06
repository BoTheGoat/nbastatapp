"""The refactored pipeline must reproduce the original script's outputs.

tests/golden/ holds the CSVs the ORIGINAL model_training.py wrote for the
synthetic data. A deliberate model change (Phase 1) should regenerate them
and explain why in the commit.
"""
import os

import pandas as pd

import model_training

GOLDEN = os.path.join(os.path.dirname(__file__), "golden")


def test_outputs_match_original(fake_nba_api, tmp_path, monkeypatch):
    monkeypatch.setenv("NBA_OUTPUT_DIR", str(tmp_path))
    assert model_training.run(charts=False)
    for name in ("nba_master_gamelogs.csv", "all_matchups_projections.csv"):
        expected = pd.read_csv(os.path.join(GOLDEN, name))
        actual = pd.read_csv(tmp_path / name)
        pd.testing.assert_frame_equal(actual, expected)


def test_projections_cover_every_player_vs_every_other_team(fake_nba_api, tmp_path, monkeypatch):
    monkeypatch.setenv("NBA_OUTPUT_DIR", str(tmp_path))
    model_training.run(charts=False)
    proj = pd.read_csv(tmp_path / "all_matchups_projections.csv")
    assert not proj.isna().any().any()
    assert (proj["TEAM_ABBREVIATION"] != proj["OPPONENT"]).all()
    per_player = proj.groupby("PLAYER_NAME")["OPPONENT"].nunique()
    assert (per_player == 5).all()  # 6 synthetic teams


def test_fetch_error_stops_cleanly(fake_nba_api, tmp_path, monkeypatch):
    monkeypatch.setenv("NBA_OUTPUT_DIR", str(tmp_path))
    assert model_training.run(seasons=["1999-00"], charts=False) is False
    assert not (tmp_path / "all_matchups_projections.csv").exists()


def test_charts_written_for_small_data(features, tmp_path):
    from nba_pipeline.charts import make_charts
    make_charts(features, str(tmp_path))  # crashed before when < 5,000 rows
    assert len(list(tmp_path.iterdir())) == 9
