"""Fetch player game logs from stats.nba.com through nba_api.

Replaces the two separate copies of get_multi_season_gamelogs() that were
in nba_daily_stats.py and model_training.py.
"""
import logging
import time

import pandas as pd

from .config import api_pause_seconds

log = logging.getLogger(__name__)


class FetchError(RuntimeError):
    pass


def fetch_gamelogs(seasons, season_type=None, tag_season=False, stop_on_error=False):
    """Fetch PlayerGameLogs for each season and return one DataFrame.

    season_type: None returns every game type the API returns for the season
        (what model_training.py used); 'Regular Season' limits it (what
        nba_daily_stats.py used).
    tag_season: add a SEASON_QUERIED column with the season requested.
    stop_on_error: raise FetchError on the first failed season instead of
        skipping it.

    Returns None when no season could be fetched.
    """
    from nba_api.stats.endpoints import playergamelogs

    frames = []
    for season in seasons:
        log.info("Fetching %s...", season)
        try:
            kwargs = {"season_nullable": season}
            if season_type:
                kwargs["season_type_nullable"] = season_type
            df = playergamelogs.PlayerGameLogs(**kwargs).get_data_frames()[0]
            if tag_season:
                df["SEASON_QUERIED"] = season
            frames.append(df)
            log.info("Fetched %d rows for %s", len(df), season)
        except Exception as e:  # nba_api raises many kinds of network errors
            if stop_on_error:
                raise FetchError(f"Error fetching {season}: {e}") from e
            log.error("Error fetching %s: %s", season, e)
        # Rate limit: stats.nba.com blocks clients that call it too quickly.
        time.sleep(api_pause_seconds())

    if not frames:
        return None
    return pd.concat(frames, ignore_index=True)
