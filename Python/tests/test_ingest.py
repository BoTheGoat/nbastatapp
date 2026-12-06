import pytest

from nba_pipeline.ingest import FetchError, fetch_gamelogs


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


def test_importing_nba_daily_stats_does_not_fetch(fake_nba_api):
    import importlib
    import nba_daily_stats
    importlib.reload(nba_daily_stats)
    assert fake_nba_api == []
