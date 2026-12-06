"""Build player-vs-opponent projections, moved from model_training.py.

Unchanged in Phase 0: every player is projected against every other team
with neutral home/rest values. Phase 2 replaces this with real schedules.
"""
import numpy as np
import pandas as pd


def build_matchup_projections(df, trained):
    df_sorted = df.sort_values('GAME_DATE')
    latest_players = df_sorted.groupby('PLAYER_NAME').tail(1).copy()
    opp_cols = [c for c in df.columns if c.startswith('OPP_') or c == 'OPPONENT']
    latest_players = latest_players.drop(columns=opp_cols, errors='ignore')
    latest_defense = df_sorted.groupby('OPPONENT').tail(1)[opp_cols].copy()

    latest_players['cross_key'] = 1
    latest_defense['cross_key'] = 1
    future = pd.merge(latest_players, latest_defense, on='cross_key').drop('cross_key', axis=1)

    # A player never plays against their own team.
    if 'TEAM_ABBREVIATION' in future.columns:
        future = future[future['TEAM_ABBREVIATION'] != future['OPPONENT']]

    # Neutral assumptions until real schedules are used.
    if 'IS_HOME' in future.columns:
        future['IS_HOME'] = 0.5
    if 'DAYS_REST' in future.columns:
        future['DAYS_REST'] = 2.0
    if 'OPP_DAYS_REST' in future.columns:
        future['OPP_DAYS_REST'] = 2.0
    if 'REST_DIFF' in future.columns:
        future['REST_DIFF'] = 0.0

    X_future = future.drop(columns=trained.drop_cols, errors='ignore')
    X_future = X_future[trained.feature_columns]
    X_future_imputed = pd.DataFrame(trained.imputer.transform(X_future), columns=X_future.columns)

    for target, model in trained.models.items():
        future[f'PROJ_{target}'] = np.round(model.predict(X_future_imputed), 1)

    final_cols = ['PLAYER_NAME', 'TEAM_ABBREVIATION', 'OPPONENT'] + [f'PROJ_{t}' for t in trained.models]
    final_cols = [c for c in final_cols if c in future.columns]
    return future[final_cols].sort_values(by=['PLAYER_NAME', 'OPPONENT'])
