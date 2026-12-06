import pandas as pd
import pytest

from nba_pipeline.features import build_features

PLAYER_FORM_COLS = [
    f"{s}_{w}" for s in ("PTS", "AST", "REB", "MIN", "USG")
    for w in ("SEASON_AVG", "10G_AVG", "3G_AVG")
]
OPP_COLS = [
    "OPP_PTS_ALLOWED_10G", "OPP_AST_ALLOWED_10G", "OPP_REB_ALLOWED_10G",
    "OPP_FG_PCT_ALLOWED_10G", "OPP_FG3_PCT_ALLOWED_10G", "OPP_TS_PCT_ALLOWED_10G",
    "OPP_AST_TOV_RATIO_ALLOWED_10G", "OPP_STL_ALLOWED_10G", "OPP_BLK_ALLOWED_10G",
    "OPP_PACE_10G",
]


def test_filters_unavailable_rows(raw_gamelogs, features):
    assert len(features) == (raw_gamelogs["AVAILABLE_FLAG"] == 1).sum()
    assert "AVAILABLE_FLAG" not in features.columns


def test_home_and_opponent_parsed_from_matchup(features):
    home = features[features["MATCHUP"].str.contains("vs.")]
    away = features[features["MATCHUP"].str.contains("@")]
    assert (home["IS_HOME"] == 1).all() and (away["IS_HOME"] == 0).all()
    assert (features["OPPONENT"] == features["MATCHUP"].str[-3:]).all()


def test_rest_days_capped_and_filled(features):
    assert features["DAYS_REST"].between(0, 8).all()
    assert features["OPP_DAYS_REST"].between(0, 8).all()


def test_sorted_newest_first(features):
    assert features["GAME_DATE"].is_monotonic_decreasing


def _first_game_of_player(features):
    return features.sort_values("GAME_DATE").groupby("PLAYER_ID").head(1)


def test_first_game_has_no_player_history(features):
    first = _first_game_of_player(features)
    assert first["PTS_10G_AVG"].isna().all()
    assert first["PTS_3G_AVG"].isna().all()


def _changed_rows(raw, cols):
    """Inflate every player's stats in the LAST game date, rebuild features,
    and return the earlier rows whose `cols` changed."""
    before = build_features(raw)
    last_date = pd.to_datetime(raw["GAME_DATE"]).max()
    mutated = raw.copy()
    mask = pd.to_datetime(mutated["GAME_DATE"]) == last_date
    for c in ("PTS", "REB", "AST", "MIN", "FGA", "FTA", "TOV", "FGM", "FG3M", "FG3A", "STL", "BLK", "OREB"):
        mutated.loc[mask, c] = mutated.loc[mask, c] * 5 + 7
    after = build_features(mutated)

    key = ["PLAYER_ID", "GAME_ID"]
    b = before[before["GAME_DATE"] < last_date].set_index(key).sort_index()[cols]
    a = after[after["GAME_DATE"] < last_date].set_index(key).sort_index()[cols]
    diff = ~((a == b) | (a.isna() & b.isna()))
    return diff.any(axis=1).sum()


def test_player_form_features_use_only_past_games(raw_gamelogs):
    assert _changed_rows(raw_gamelogs, PLAYER_FORM_COLS) == 0


@pytest.mark.xfail(strict=True, reason=(
    "Known leak, fixed in Phase 1: opponent 10-game sums are shifted across "
    "teams, so a team's first row can see another team's later games."))
def test_opponent_features_use_only_past_games(raw_gamelogs):
    assert _changed_rows(raw_gamelogs, OPP_COLS) == 0
