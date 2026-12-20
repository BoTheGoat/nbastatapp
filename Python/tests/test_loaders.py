import numpy as np
import pandas as pd

from nba_pipeline.db import to_db_rows
from nba_pipeline.loaders import (
    INSERT_GAME_LOGS_SQL, compute_aggregates, players_from_gamelogs,
    prepare_game_logs, prepare_projections,
)


def test_to_db_rows_converts_nan_and_numpy():
    df = pd.DataFrame({"a": [1, 2], "b": [np.nan, 1.5], "c": ["x", None]})
    rows = to_db_rows(df)
    assert rows == [(1, None, "x"), (2, 1.5, None)]
    assert type(rows[0][0]) is int


def test_players_use_latest_team():
    df = pd.DataFrame({
        "PLAYER_ID": [1, 1, 2],
        "PLAYER_NAME": ["A", "A", "B"],
        "TEAM_ABBREVIATION": ["BOS", "LAL", "NYK"],
        "GAME_DATE": ["2025-11-01", "2025-12-01", "2025-11-15"],
    })
    out = players_from_gamelogs(df)
    assert out.values.tolist() == [[1, "A", "LAL"], [2, "B", "NYK"]]


def test_game_log_upsert_updates_every_stat_column():
    for col in ("`min`", "`fga`", "`oreb`", "`pts`", "`plus_minus`"):
        assert f"{col} = VALUES({col})" in INSERT_GAME_LOGS_SQL


def test_prepare_game_logs_tags_season_when_missing(raw_gamelogs):
    out = prepare_game_logs(raw_gamelogs.head(3))
    assert list(out["SEASON_QUERIED"]) == list(raw_gamelogs.head(3)["SEASON_YEAR"])


def test_projection_csv_cleaning():
    csv = pd.DataFrame({
        " PLAYER_NAME ": [" A ", "B", "C"],
        "TEAM_ABBREVIATION": ["BOS", "LAL", "NYK"],
        "OPPONENT": ["PHI ", "OKC", "ATL"],
        "PROJ_PTS": [20.111, "bad", 10],
        "PROJ_REB": [5, 6, 7],
        "PROJ_AST": [3.004, 2, 1],
    })
    out = prepare_projections(csv)
    assert out["player_name"].tolist() == ["A", "C"]  # B dropped: bad number
    assert out.loc[0, "opponent"] == "PHI"
    assert out.loc[0, "pred_pra"] == 28.12
    assert out.loc[1, "pred_pra"] == 18


def test_aggregates_exclude_current_game_and_keep_latest_row():
    games = pd.DataFrame({
        "player_id": [7] * 6,
        "player_name": ["A"] * 6,
        "game_date": pd.date_range("2025-11-01", periods=6),
        "pts": [10, 20, 30, 40, 50, 60],
        "reb": [1] * 6, "ast": [1] * 6, "min": [30.0] * 6,
    })
    out = compute_aggregates(games)
    assert len(out) == 1
    row = out.iloc[0]
    assert str(row["slate_date"]) == "2025-11-06"
    assert row["last_5_points"] == 30.0  # games 1-5, not the 60
    assert pd.isna(row["last_10_points"])
