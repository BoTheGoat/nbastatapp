"""Build player-vs-opponent projections from each player's current form.

Phase 1: features describe form *after* the latest game (it used to be
one game behind), each team's defense is its last 10 games including the
latest, and each prediction comes from that team's own pipeline.
Still every player vs every other team with neutral home/rest values;
Phase 2 switches to the real schedule.
"""
import numpy as np
import pandas as pd

from .features import DEFENSE_COLUMNS, current_player_form, current_team_form

NEUTRAL = {'IS_HOME': 0.5, 'IS_PLAYOFF': 0, 'DAYS_REST': 2.0, 'OPP_DAYS_REST': 2.0, 'REST_DIFF': 0.0}


def matchup_grid(features_df):
    players = current_player_form(features_df)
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


def build_matchup_projections(features_df, trained, model_version=None):
    grid = matchup_grid(features_df)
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
