"""Fetch player game logs from stats.nba.com through nba_api.

fetch_seasons() is what the pipeline uses: for each season it asks for the
Regular Season, Play-In and Playoffs separately and tags every row with
SEASON_TYPE, so preseason and All-Star games never come in and no season's
dates need to be hardcoded. Each season's rows are saved in
<output>/raw/<season>.csv; finished seasons are read from there instead of
being downloaded again.
"""
import logging
import os
import time
from datetime import date

import pandas as pd

from .config import api_pause_seconds, api_retries, api_timeout_seconds, season_for

log = logging.getLogger(__name__)

# Game types the model uses, in the order they happen.
SEASON_TYPES = ('Regular Season', 'PlayIn', 'Playoffs')
PLAYOFF_TYPES = ('PlayIn', 'Playoffs')


class FetchError(RuntimeError):
    pass


def _request(season, season_type):
    """One PlayerGameLogs call, retried with a growing wait."""
    from nba_api.stats.endpoints import playergamelogs

    kwargs = {"season_nullable": season}
    if season_type:
        kwargs["season_type_nullable"] = season_type
    attempts = api_retries()
    for attempt in range(1, attempts + 1):
        try:
            return playergamelogs.PlayerGameLogs(
                timeout=api_timeout_seconds(), **kwargs).get_data_frames()[0]
        except Exception as e:  # nba_api raises many kinds of network errors
            if attempt == attempts:
                raise
            wait = api_pause_seconds() * 2 ** attempt
            log.warning("%s %s failed (%s); retrying in %.0fs", season, season_type or '', e, wait)
            time.sleep(wait)


def fetch_gamelogs(seasons, season_type=None, tag_season=False, stop_on_error=False):
    """Fetch PlayerGameLogs for each season and return one DataFrame.

    season_type: None returns every game type the API returns for the season;
        'Regular Season' (etc.) limits it.
    tag_season: add a SEASON_QUERIED column with the season requested.
    stop_on_error: raise FetchError on the first failed season instead of
        skipping it.

    Returns None when no season could be fetched.
    """
    frames = []
    for season in seasons:
        log.info("Fetching %s %s...", season, season_type or '')
        try:
            df = _request(season, season_type)
            if tag_season:
                df["SEASON_QUERIED"] = season
            frames.append(df)
            log.info("Fetched %d rows for %s", len(df), season)
        except Exception as e:
            if stop_on_error:
                raise FetchError(f"Error fetching {season}: {e}") from e
            log.error("Error fetching %s: %s", season, e)
        # Rate limit: stats.nba.com blocks clients that call it too quickly.
        time.sleep(api_pause_seconds())

    if not frames:
        return None
    return pd.concat(frames, ignore_index=True)


def fetch_season(season):
    """Regular Season, Play-In and Playoff rows of one season, tagged with
    SEASON_TYPE and SEASON_QUERIED. Raises FetchError if any request fails."""
    frames = []
    for season_type in SEASON_TYPES:
        try:
            df = _request(season, season_type)
        except Exception as e:
            raise FetchError(f"Error fetching {season} {season_type}: {e}") from e
        time.sleep(api_pause_seconds())
        if df is None or df.empty:
            continue
        df = df.copy()
        df["SEASON_TYPE"] = season_type
        df["SEASON_QUERIED"] = season
        frames.append(df)
        log.info("Fetched %d rows for %s %s", len(df), season, season_type)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True)


def _cache_path(cache_dir, season):
    return os.path.join(cache_dir, f"{season}.csv")


def fetch_seasons(seasons, cache_dir, use_cache=False, today=None):
    """Raw game logs for every season in one DataFrame.

    A season other than the current one is finished, so once it has been
    saved it is read from cache_dir. The current season is downloaded every
    time, unless use_cache is True (then any saved copy is used).
    Raises FetchError when a season can be neither downloaded nor read.
    """
    os.makedirs(cache_dir, exist_ok=True)
    current = season_for(today or date.today())
    frames = []
    for season in seasons:
        path = _cache_path(cache_dir, season)
        if os.path.exists(path) and (use_cache or season != current):
            log.info("Using saved %s game logs (%s)", season, path)
            df = pd.read_csv(path, dtype={"GAME_ID": str})
        else:
            df = fetch_season(season)
            if df.empty:
                log.warning("No games returned for %s", season)
                continue
            df.to_csv(path, index=False)
        frames.append(df)
    if not frames:
        raise FetchError(f"No game logs for {', '.join(seasons)}")
    return pd.concat(frames, ignore_index=True)
