"""End-to-end pipeline tests on synthetic data.

tests/golden/ holds the outputs of this pipeline for the synthetic data.
They change only when the model changes on purpose; regenerate them with
`python tests/make_golden.py` and explain why in the commit.
History: Phase 0 golden files were the ORIGINAL script's outputs and the
refactor matched them exactly. Phase 1 regenerated them after the leak fixes,
scaling and current-form projections.
"""
import json
import os

import pandas as pd

import model_training

GOLDEN = os.path.join(os.path.dirname(__file__), "golden")


def _run(tmp_path, monkeypatch, **kw):
    monkeypatch.setenv("NBA_OUTPUT_DIR", str(tmp_path))
    assert model_training.run(charts=False, **kw)
    return pd.read_csv(tmp_path / "all_matchups_projections.csv")


def test_outputs_match_golden(fake_nba_api, tmp_path, monkeypatch):
    proj = _run(tmp_path, monkeypatch, evaluation=False)
    features = pd.read_csv(tmp_path / "nba_master_gamelogs.csv")
    pd.testing.assert_frame_equal(features, pd.read_csv(os.path.join(GOLDEN, "nba_master_gamelogs.csv")))
    expected = pd.read_csv(os.path.join(GOLDEN, "all_matchups_projections.csv"))
    pd.testing.assert_frame_equal(proj.drop(columns=["MODEL_VERSION"]), expected)


def test_projections_cover_every_player_vs_every_other_team(fake_nba_api, tmp_path, monkeypatch):
    proj = _run(tmp_path, monkeypatch, evaluation=False)
    assert not proj.isna().any().any()
    assert (proj["TEAM_ABBREVIATION"] != proj["OPPONENT"]).all()
    assert (proj.groupby("PLAYER_ID")["OPPONENT"].nunique() == 5).all()  # 6 synthetic teams
    assert proj["MODEL_VERSION"].nunique() == 1


def test_run_saves_model_with_evaluation(fake_nba_api, tmp_path, monkeypatch):
    proj = _run(tmp_path, monkeypatch, evaluation=True)
    version = proj["MODEL_VERSION"].iloc[0]
    meta = json.loads((tmp_path / "models" / f"{version}.json").read_text())
    assert set(meta["evaluation"]) == {"PTS", "REB", "AST"}
    assert (tmp_path / "models" / f"{version}.joblib").exists()
    assert "Walk-forward evaluation" in (tmp_path / "evaluation_report.txt").read_text()


def test_from_csv_skips_download(fake_nba_api, tmp_path, monkeypatch):
    _run(tmp_path, monkeypatch, evaluation=False)
    calls = len(fake_nba_api)
    _run(tmp_path, monkeypatch, evaluation=False, from_csv=True)
    assert len(fake_nba_api) == calls


def test_fetch_error_stops_cleanly(fake_nba_api, tmp_path, monkeypatch):
    monkeypatch.setenv("NBA_OUTPUT_DIR", str(tmp_path))
    assert model_training.run(seasons=["1999-00"], charts=False) is False
    assert not (tmp_path / "all_matchups_projections.csv").exists()


def test_charts_written_for_small_data(features, tmp_path):
    from nba_pipeline.charts import make_charts
    make_charts(features, str(tmp_path))  # crashed before when < 5,000 rows
    assert len(list(tmp_path.iterdir())) == 9
