from datetime import date

import pandas as pd
import pytest

from nba_pipeline.config import default_seasons, output_dir, season_for
from nba_pipeline.ingest import FetchError, fetch_gamelogs, fetch_season, fetch_seasons


def test_tags_season_and_passes_season_type(fake_nba_api):
    df = fetch_gamelogs(["2025-26"], season_type="Regular Season", tag_season=True)
    assert (df["SEASON_QUERIED"] == "2025-26").all()
    assert fake_nba_api[0] == ("2025-26", {"season_type_nullable": "Regular Season"})


def test_skips_failed_season_by_default(fake_nba_api):
    df = fetch_gamelogs(["1999-00", "2025-26"])
    assert set(df["SEASON_YEAR"]) == {"2025-26"}


def test_stop_on_error_raises(fake_nba_api):
    with pytest.raises(FetchError):
        fetch_gamelogs(["1999-00", "2025-26"], stop_on_error=True)


def test_returns_none_when_nothing_fetched(fake_nba_api):
    assert fetch_gamelogs(["1999-00"]) is None


def test_failed_requests_are_retried(fake_nba_api, monkeypatch):
    monkeypatch.setenv("NBA_API_RETRIES", "3")
    assert fetch_gamelogs(["1999-00"]) is None
    assert len(fake_nba_api) == 3


def test_fetch_season_asks_for_each_game_type(fake_nba_api):
    df = fetch_season("2025-26")
    assert [kw["season_type_nullable"] for _, kw in fake_nba_api] == ["Regular Season", "PlayIn", "Playoffs"]
    assert (df["SEASON_TYPE"] == "Regular Season").all()


def test_finished_seasons_come_from_cache(fake_nba_api, tmp_path):
    today = date(2026, 1, 15)  # 2025-26 is current, 2024-25 finished
    first = fetch_seasons(["2024-25", "2025-26"], str(tmp_path), today=today)
    calls = len(fake_nba_api)
    second = fetch_seasons(["2024-25", "2025-26"], str(tmp_path), today=today)
    assert len(fake_nba_api) - calls == 3  # only the current season again
    assert len(first) == len(second)
    assert second["GAME_ID"].str.startswith("00").all()  # leading zeros kept
    fetch_seasons(["2024-25", "2025-26"], str(tmp_path), use_cache=True, today=today)
    assert len(fake_nba_api) - calls == 3


def test_missing_season_raises(fake_nba_api, tmp_path):
    with pytest.raises(FetchError):
        fetch_seasons(["1999-00"], str(tmp_path))


@pytest.mark.parametrize("day,season", [
    (date(2026, 12, 20), "2026-27"), (date(2026, 10, 1), "2026-27"),
    (date(2026, 6, 10), "2025-26"), (date(2027, 1, 5), "2026-27"),
])
def test_season_for(day, season):
    assert season_for(day) == season


def test_default_seasons(monkeypatch):
    monkeypatch.delenv("NBA_SEASONS", raising=False)
    assert default_seasons(date(2026, 12, 20)) == ["2025-26", "2026-27"]
    monkeypatch.setenv("NBA_SEASONS", "2023-24, 2024-25")
    assert default_seasons() == ["2023-24", "2024-25"]


def test_relative_output_dir_is_inside_python_folder(monkeypatch, tmp_path):
    import os
    from nba_pipeline.config import PYTHON_DIR
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("NBA_OUTPUT_DIR", "output")
    assert output_dir() == os.path.join(PYTHON_DIR, "output")
