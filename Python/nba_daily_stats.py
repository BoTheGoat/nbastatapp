"""Fetch regular-season game logs and print a sample.

Run directly to preview data:  python nba_daily_stats.py
Importing this module no longer triggers a download.
"""
import os as _os
import sys as _sys
# Let `nba_pipeline` (the folder next to this file) be found from any
# working directory or IDE.
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))

import logging

import pandas as pd

from nba_pipeline.ingest import fetch_gamelogs

SEASONS = ['2024-25', '2025-26']


def get_multi_season_gamelogs(seasons_list):
    """Regular-season PlayerGameLogs for each season, tagged with SEASON_QUERIED."""
    return fetch_gamelogs(seasons_list, season_type='Regular Season', tag_season=True)


def main():
    df = get_multi_season_gamelogs(SEASONS)
    if df is None:
        print("No data was fetched.")
        return
    pd.set_option('display.max_columns', None)
    print(f"\nFinal Combined Dataset Size: {len(df)} total player-games")
    cols = ['SEASON_QUERIED', 'PLAYER_NAME', 'TEAM_ABBREVIATION', 'GAME_DATE', 'MATCHUP', 'PTS']
    print("\nRandom sample of the combined data:")
    print(df[cols].sample(min(10, len(df))))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
