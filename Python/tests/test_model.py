import numpy as np
import pandas as pd
import pytest

from nba_pipeline import evaluate, model_store
from nba_pipeline.features import FEATURE_COLUMNS
from nba_pipeline.model import train_models


@pytest.fixture(scope="module")
def trained(features):
    return train_models(features, verbose=False)


def test_pipeline_scales_features(trained):
    assert list(trained.models["PTS"].named_steps) == ["impute", "scale", "lasso"]
    assert trained.feature_columns == FEATURE_COLUMNS


def test_predict_ignores_extra_columns(trained, features):
    X = features.copy()
    X["PTS_LEAK"] = X["PTS"]
    a = trained.predict(X)["PTS"]
    b = trained.predict(features)["PTS"]
    assert np.allclose(a, b)


def test_model_store_round_trip(trained, features, tmp_path):
    meta = model_store.save(trained, "20260101-000000", str(tmp_path), evaluation={"x": 1})
    loaded = model_store.load("20260101-000000", str(tmp_path))
    assert np.allclose(loaded.predict(features)["REB"], trained.predict(features)["REB"])
    assert model_store.load_metadata("20260101-000000", str(tmp_path)) == meta


def test_walk_forward_never_trains_on_future(features, monkeypatch):
    seen = []
    real = evaluate.train_models

    def spy(train, **kw):
        seen.append(train["GAME_DATE"].max())
        return real(train, **kw)

    monkeypatch.setattr(evaluate, "train_models", spy)
    preds = evaluate.walk_forward(features, step_days=7, min_train_rows=200)
    windows = sorted(preds["WINDOW_START"].unique())
    assert len(seen) == len(windows) > 1
    for train_max, start in zip(seen, windows):
        assert train_max < start
    assert (preds["GAME_DATE"] >= preds["WINDOW_START"]).all()


def test_summary_compares_methods_on_same_rows(features):
    preds = evaluate.walk_forward(features, min_train_rows=200)
    summary = evaluate.summarize(preds)
    for _, g in summary.groupby("target"):
        assert set(g["method"]) == {"model", "season_avg", "avg_10g"}
        assert g["n"].nunique() == 1
    head = evaluate.headline(summary)
    assert set(head) == {"PTS", "REB", "AST"}
    assert "beats" in evaluate.report_text(summary)
