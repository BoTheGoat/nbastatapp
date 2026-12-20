"""Build player-vs-opponent projections from each player's current form.

Phase 1: features describe form *after* the latest game (it used to be
one game behind), each team's defense is its last 10 games including the
latest, and each prediction comes from that team's own pipeline.
Still every player vs every other team with neutral home/rest values;
Phase 2 switches to the real schedule. Players who have not played in the
last NBA_ACTIVE_DAYS days (default 30) are left out.
"""
import numpy as np
import pandas as pd

from .config import active_days
from .features import DEFENSE_COLUMNS, current_player_form, current_team_form

NEUTRAL = {'IS_HOME': 0.5, 'IS_PLAYOFF': 0, 'DAYS_REST': 2.0, 'OPP_DAYS_REST': 2.0, 'REST_DIFF': 0.0}


def active_players(players, latest_date, days=None):
    """Players whose last game is within `days` of the latest game in the
    data. Leaves out players who retired, were waived or are out injured,
    instead of projecting them from months-old form."""
    days = active_days() if days is None else days
    cutoff = pd.Timestamp(latest_date) - pd.Timedelta(days=days)
    return players[pd.to_datetime(players['LAST_GAME_DATE']) >= cutoff]


def matchup_grid(features_df, days=None):
    players = active_players(current_player_form(features_df),
                             pd.to_datetime(features_df['GAME_DATE']).max(), days)
    teams = current_team_form(features_df)
    players = players.merge(teams[['TEAM_ABBREVIATION', 'TEAM_PACE_10G']],
                            on='TEAM_ABBREVIATION', how='left')
    defenses = teams[['TEAM_ABBREVIATION'] + DEFENSE_COLUMNS].rename(
        columns={'TEAM_ABBREVIATION': 'OPPONENT'})
    grid = players.merge(defenses, how='cross')
    grid = grid[grid['TEAM_ABBREVIATION'] != grid['OPPONENT']].copy()
    for col, value in NEUTRAL.items():
        grid[col] = value
    return grid


def build_matchup_projections(features_df, trained, model_version=None, days=None):
    grid = matchup_grid(features_df, days)
    preds = trained.predict(grid)
    for target, values in preds.items():
        grid[f'PROJ_{target}'] = np.round(values, 1)
    cols = (['PLAYER_NAME', 'TEAM_ABBREVIATION', 'OPPONENT']
            + [f'PROJ_{t}' for t in trained.models] + ['PLAYER_ID', 'LAST_GAME_DATE'])
    out = grid[cols].copy()
    out['LAST_GAME_DATE'] = pd.to_datetime(out['LAST_GAME_DATE']).dt.date
    if model_version:
        out['MODEL_VERSION'] = model_version
    return out.sort_values(by=['PLAYER_NAME', 'OPPONENT']).reset_index(drop=True)
