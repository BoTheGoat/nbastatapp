"""Feature engineering for the projection model.

Every feature for a game is built only from games before it. The same
rolling helpers can also be run without the one-game shift to describe a
player's or defense's form *after* their latest game, which is what
projections for the next game need (see current_player_form and
current_defense_form).

Phase 1 changes (from the original model_training.py logic):
- TEAM_EST_POSSESSIONS (same-game possessions) is kept for charts but is
  no longer a model feature; TEAM_PACE_10G (the team's possessions over its
  previous 10 games) replaces it.
- Opponent 10-game sums are shifted within each defending team. Before,
  they were shifted across the whole table, so a team's first game could
  see another team's later games.
- Opponent shooting ratios stay empty (NaN) when there is no history,
  instead of 0, so the model's imputer fills them.

Cleanup: preseason and playoff games are told apart by SEASON_TYPE (set
when fetching) instead of dates hardcoded for two seasons.
"""
import numpy as np
import pandas as pd

from .ingest import PLAYOFF_TYPES, SEASON_TYPES

WINDOW_10 = 10
WINDOW_3 = 3

# Columns the model is allowed to use. Anything else is ignored, so a new
# same-game column can never leak into training by accident.
FEATURE_COLUMNS = [
    'IS_PLAYOFF', 'IS_HOME', 'DAYS_REST', 'OPP_DAYS_REST', 'REST_DIFF',
    'PTS_SEASON_AVG', 'AST_SEASON_AVG', 'REB_SEASON_AVG', 'MIN_SEASON_AVG', 'USG_SEASON_AVG',
    'PTS_10G_AVG', 'AST_10G_AVG', 'REB_10G_AVG', 'MIN_10G_AVG', 'USG_10G_AVG',
    'PTS_3G_AVG', 'AST_3G_AVG', 'REB_3G_AVG', 'MIN_3G_AVG', 'USG_3G_AVG',
    'TEAM_PACE_10G',
    'OPP_PTS_ALLOWED_10G', 'OPP_AST_ALLOWED_10G', 'OPP_REB_ALLOWED_10G',
    'OPP_FG_PCT_ALLOWED_10G', 'OPP_FG3_PCT_ALLOWED_10G', 'OPP_TS_PCT_ALLOWED_10G',
    'OPP_AST_TOV_RATIO_ALLOWED_10G', 'OPP_STL_ALLOWED_10G', 'OPP_BLK_ALLOWED_10G',
    'OPP_PACE_10G',
]
PLAYER_FORM_COLUMNS = [c for c in FEATURE_COLUMNS
                       if c.split('_')[0] in ('PTS', 'AST', 'REB', 'MIN', 'USG')]
DEFENSE_COLUMNS = [c for c in FEATURE_COLUMNS if c.startswith('OPP_') and c != 'OPP_DAYS_REST']

_ALLOWED = {
    'PTS': 'PTS_ALLOWED', 'AST': 'AST_ALLOWED', 'REB': 'REB_ALLOWED',
    'FGM': 'FGM_ALLOWED', 'FGA': 'FGA_ALLOWED', 'FG3M': 'FG3M_ALLOWED',
    'FG3A': 'FG3A_ALLOWED', 'FTA': 'FTA_ALLOWED', 'TOV': 'TOV_ALLOWED',
    'STL': 'STL_ALLOWED', 'BLK': 'BLK_ALLOWED', 'OREB': 'OREB_ALLOWED',
}


def _rolling(group, col, window, how, shift):
    """Rolling mean/sum within each group, optionally shifted within the group."""
    def f(x):
        r = x.rolling(window=window, min_periods=1)
        r = r.mean() if how == 'mean' else r.sum()
        return r.shift(shift) if shift else r
    return group[col].transform(f)


def _expanding_mean(group, col, shift):
    def f(x):
        m = x.expanding().mean()
        return m.shift(shift) if shift else m
    return group[col].transform(f)


def add_player_form(df, shift=1):
    """Season, 10-game and 3-game averages per player.

    shift=1: averages of games before each row (for training).
    shift=0: averages including each row (for the form after that game).
    df must be sorted by PLAYER_ID, GAME_DATE.
    """
    out = df.copy()
    season = out.groupby(['SEASON_YEAR', 'PLAYER_ID', 'TEAM_ID'])
    stint = out.groupby(['PLAYER_ID', 'TEAM_ID'])
    for stat in ('PTS', 'AST', 'REB', 'MIN'):
        out[f'{stat}_SEASON_AVG'] = _expanding_mean(season, stat, shift).round(1)
    # Kept from the original: the "season" usage average is a 10-game average.
    out['USG_SEASON_AVG'] = _rolling(season, 'USG_PCT', WINDOW_10, 'mean', shift).round(1)
    for stat, col in (('PTS', 'PTS'), ('AST', 'AST'), ('REB', 'REB'), ('MIN', 'MIN'), ('USG', 'USG_PCT')):
        out[f'{stat}_10G_AVG'] = _rolling(stint, col, WINDOW_10, 'mean', shift).round(1)
        out[f'{stat}_3G_AVG'] = _rolling(stint, col, WINDOW_3, 'mean', shift).round(1)
    return out


def team_games(df):
    """One row per team per game: its totals and the defending team."""
    totals = (df.groupby(['GAME_ID', 'GAME_DATE', 'TEAM_ABBREVIATION', 'OPPONENT'])
                [list(_ALLOWED)].sum().reset_index())
    totals['EST_POSSESSIONS'] = (totals['FGA'] - totals['OREB'] + totals['TOV']
                                 + 0.44 * totals['FTA'])
    return totals


def defense_form(team_game_totals, shift=1):
    """10-game defensive profile for each defending team at each game.

    shift=1: games before each row (training); shift=0: including it.
    """
    ds = team_game_totals.rename(columns={**_ALLOWED, 'OPPONENT': 'DEFENDING_TEAM'})
    ds = ds.rename(columns={'EST_POSSESSIONS': 'OPP_EST_POSSESSIONS'})
    ds = ds.sort_values(by=['DEFENDING_TEAM', 'GAME_DATE']).copy()
    g = ds.groupby('DEFENDING_TEAM')

    def s(col):
        return _rolling(g, col, WINDOW_10, 'sum', shift)

    pts, fga, fta = s('PTS_ALLOWED'), s('FGA_ALLOWED'), s('FTA_ALLOWED')
    ast, tov = s('AST_ALLOWED'), s('TOV_ALLOWED')
    fgm, fg3m, fg3a = s('FGM_ALLOWED'), s('FG3M_ALLOWED'), s('FG3A_ALLOWED')
    with np.errstate(divide='ignore', invalid='ignore'):
        ds['OPP_TS_PCT_ALLOWED_10G'] = (pts / (2 * (fga + 0.44 * fta))).round(3)
        ds['OPP_AST_TOV_RATIO_ALLOWED_10G'] = (ast / (tov + 0.1)).round(2)
        ds['OPP_FG_PCT_ALLOWED_10G'] = (fgm / fga).round(3)
        ds['OPP_FG3_PCT_ALLOWED_10G'] = (fg3m / fg3a.where(fg3a > 0)).round(3)

    for stat in ('PTS', 'AST', 'REB', 'STL', 'BLK'):
        ds[f'OPP_{stat}_ALLOWED_10G'] = _rolling(g, f'{stat}_ALLOWED', WINDOW_10, 'mean', shift).round(1)
    ds['OPP_PACE_10G'] = _rolling(g, 'OPP_EST_POSSESSIONS', WINDOW_10, 'mean', shift).round(1)
    return ds[['GAME_ID', 'GAME_DATE', 'DEFENDING_TEAM'] + DEFENSE_COLUMNS]


def team_pace(team_game_totals, shift=1):
    """Each team's own possessions per game over its last 10 games."""
    tp = team_game_totals.sort_values(['TEAM_ABBREVIATION', 'GAME_DATE']).copy()
    g = tp.groupby('TEAM_ABBREVIATION')
    tp['TEAM_PACE_10G'] = _rolling(g, 'EST_POSSESSIONS', WINDOW_10, 'mean', shift).round(1)
    return tp[['GAME_ID', 'GAME_DATE', 'TEAM_ABBREVIATION', 'TEAM_PACE_10G']]


def build_features(combined_gamelogs_df):
    """Clean raw PlayerGameLogs rows and add model features.

    Returns a new DataFrame sorted by GAME_DATE, newest first.
    """
    combined_gamelogs_df = combined_gamelogs_df.copy()

    # 1. Base Filters & Date Formatting
    combined_gamelogs_df = combined_gamelogs_df[combined_gamelogs_df['AVAILABLE_FLAG'] == 1]
    combined_gamelogs_df['GAME_DATE'] = pd.to_datetime(combined_gamelogs_df['GAME_DATE'])

    if 'SEASON_TYPE' in combined_gamelogs_df.columns:
        # Fetched by ingest.fetch_season: every row says what kind of game it is.
        kept = combined_gamelogs_df['SEASON_TYPE'].isin(SEASON_TYPES)
        combined_gamelogs_df = combined_gamelogs_df[kept].copy()
        combined_gamelogs_df['IS_PLAYOFF'] = combined_gamelogs_df['SEASON_TYPE'].isin(PLAYOFF_TYPES).astype(int)
        combined_gamelogs_df = combined_gamelogs_df.drop(columns=['SEASON_TYPE'])
    else:
        # Older raw files without SEASON_TYPE: fall back to the original
        # date cut-offs, which only know 2024-25 and 2025-26.
        drop_24_25 = (combined_gamelogs_df['SEASON_YEAR'] == '2024-25') & (combined_gamelogs_df['GAME_DATE'] < '2024-10-22')
        drop_25_26 = (combined_gamelogs_df['SEASON_YEAR'] == '2025-26') & (combined_gamelogs_df['GAME_DATE'] < '2025-10-21')
        combined_gamelogs_df = combined_gamelogs_df[~(drop_24_25 | drop_25_26)]
        playoff_24_25 = (combined_gamelogs_df['SEASON_YEAR'] == '2024-25') & (combined_gamelogs_df['GAME_DATE'] >= '2025-04-15')
        playoff_25_26 = (combined_gamelogs_df['SEASON_YEAR'] == '2025-26') & (combined_gamelogs_df['GAME_DATE'] >= '2026-04-14')
        combined_gamelogs_df = combined_gamelogs_df.copy()
        combined_gamelogs_df['IS_PLAYOFF'] = (playoff_24_25 | playoff_25_26).astype(int)

    # Drop All-Star Games
    combined_gamelogs_df = combined_gamelogs_df[combined_gamelogs_df['TEAM_ABBREVIATION'].notna()]

    # 2. Simple Indicators
    combined_gamelogs_df['IS_HOME'] = combined_gamelogs_df['MATCHUP'].str.contains('vs.').astype(int)
    combined_gamelogs_df['OPPONENT'] = combined_gamelogs_df['MATCHUP'].str[-3:]

    # Player Days of Rest (FIXED SEASON CONTINUITY)
    combined_gamelogs_df = combined_gamelogs_df.sort_values(by=['PLAYER_ID', 'GAME_DATE'])
    # Added SEASON_YEAR to the groupby
    combined_gamelogs_df['PREV_GAME_DATE'] = combined_gamelogs_df.groupby(['SEASON_YEAR', 'PLAYER_ID'])['GAME_DATE'].shift(1)

    # Calculate days, fill first game of season with 4, and cap at 8 to prevent injury outlier skew
    combined_gamelogs_df['DAYS_REST'] = (combined_gamelogs_df['GAME_DATE'] - combined_gamelogs_df['PREV_GAME_DATE']).dt.days
    combined_gamelogs_df['DAYS_REST'] = combined_gamelogs_df['DAYS_REST'].fillna(4).clip(upper=8).astype(int)
    combined_gamelogs_df = combined_gamelogs_df.drop(columns=['PREV_GAME_DATE'])

    # Usage Rate (USG%) & Team Pace Logic
    team_stats = combined_gamelogs_df.groupby(['GAME_ID', 'TEAM_ID'])[['FGA', 'FTA', 'TOV', 'MIN', 'OREB']].sum().reset_index()
    team_stats = team_stats.rename(columns={'FGA': 'TEAM_FGA', 'FTA': 'TEAM_FTA', 'TOV': 'TEAM_TOV', 'MIN': 'TEAM_MIN', 'OREB': 'TEAM_OREB'})

    team_stats['TEAM_EST_POSSESSIONS'] = team_stats['TEAM_FGA'] - team_stats['TEAM_OREB'] + team_stats['TEAM_TOV'] + (0.44 * team_stats['TEAM_FTA'])

    combined_gamelogs_df = combined_gamelogs_df.merge(team_stats, on=['GAME_ID', 'TEAM_ID'], how='left')

    numerator = (combined_gamelogs_df['FGA'] + 0.44 * combined_gamelogs_df['FTA'] + combined_gamelogs_df['TOV']) * (combined_gamelogs_df['TEAM_MIN'] / 5)
    denominator = combined_gamelogs_df['MIN'] * (combined_gamelogs_df['TEAM_FGA'] + 0.44 * combined_gamelogs_df['TEAM_FTA'] + combined_gamelogs_df['TEAM_TOV'])
    combined_gamelogs_df['USG_PCT'] = np.where(denominator > 0, (numerator / denominator) * 100, 0.0)
    combined_gamelogs_df['USG_PCT'] = combined_gamelogs_df['USG_PCT'].round(1)

    combined_gamelogs_df = combined_gamelogs_df.drop(columns=['TEAM_FGA', 'TEAM_FTA', 'TEAM_TOV', 'TEAM_MIN', 'TEAM_OREB'])

    # Drop unnecessary base columns
    columns_to_drop = [
        'NBA_FANTASY_PTS', 'DD2', 'TD3', 'WNBA_FANTASY_PTS', 'GP_RANK', 'W_RANK', 'L_RANK',
        'W_PCT_RANK', 'MIN_RANK', 'FGM_RANK', 'FGA_RANK', 'FG_PCT_RANK', 'FG3M_RANK', 'FG3A_RANK',
        'FG3_PCT_RANK', 'FTM_RANK', 'FTA_RANK', 'FT_PCT_RANK', 'OREB_RANK', 'DREB_RANK', 'REB_RANK',
        'AST_RANK', 'TOV_RANK', 'STL_RANK', 'BLK_RANK', 'BLKA_RANK', 'PF_RANK', 'PFD_RANK', 'PTS_RANK',
        'PLUS_MINUS_RANK', 'NBA_FANTASY_PTS_RANK', 'DD2_RANK', 'TD3_RANK', 'WNBA_FANTASY_PTS_RANK',
        'MIN_SEC', 'TEAM_COUNT', 'AVAILABLE_FLAG', 'SEASON_QUERIED'
    ]
    existing_cols = [col for col in columns_to_drop if col in combined_gamelogs_df.columns]
    combined_gamelogs_df = combined_gamelogs_df.drop(columns=existing_cols)

    # Player form (games before each row only)
    combined_gamelogs_df = combined_gamelogs_df.sort_values(by=['PLAYER_ID', 'GAME_DATE'])
    combined_gamelogs_df = add_player_form(combined_gamelogs_df, shift=1)

    # Efficiency (same-game; used for charts only, never as model features)
    combined_gamelogs_df['TS_PCT'] = (combined_gamelogs_df['PTS'] / (2 * (combined_gamelogs_df['FGA'] + 0.44 * combined_gamelogs_df['FTA']))).fillna(0).round(3)
    combined_gamelogs_df['AST_TOV_RATIO'] = (combined_gamelogs_df['AST'] / (combined_gamelogs_df['TOV'] + 0.1)).round(2)

    # Opponent rest (within each season)
    team_dates = combined_gamelogs_df[['SEASON_YEAR', 'TEAM_ABBREVIATION', 'GAME_ID', 'GAME_DATE']].drop_duplicates()
    team_dates = team_dates.sort_values(['TEAM_ABBREVIATION', 'GAME_DATE'])
    team_dates['TEAM_PREV_GAME'] = team_dates.groupby(['SEASON_YEAR', 'TEAM_ABBREVIATION'])['GAME_DATE'].shift(1)
    team_dates['OPP_DAYS_REST'] = (team_dates['GAME_DATE'] - team_dates['TEAM_PREV_GAME']).dt.days
    team_dates['OPP_DAYS_REST'] = team_dates['OPP_DAYS_REST'].fillna(4).clip(upper=8).astype(int)
    team_rest_df = team_dates[['GAME_ID', 'TEAM_ABBREVIATION', 'OPP_DAYS_REST']].rename(columns={'TEAM_ABBREVIATION': 'OPPONENT'})
    combined_gamelogs_df = combined_gamelogs_df.merge(team_rest_df, on=['GAME_ID', 'OPPONENT'], how='left')

    # Team pace and opponent defense (games before each row only)
    totals = team_games(combined_gamelogs_df)
    combined_gamelogs_df = combined_gamelogs_df.merge(
        team_pace(totals, shift=1).drop(columns=['GAME_DATE']),
        on=['GAME_ID', 'TEAM_ABBREVIATION'], how='left')
    combined_gamelogs_df = combined_gamelogs_df.merge(
        defense_form(totals, shift=1).drop(columns=['GAME_DATE']),
        left_on=['GAME_ID', 'OPPONENT'], right_on=['GAME_ID', 'DEFENDING_TEAM'], how='left',
    ).drop(columns=['DEFENDING_TEAM'])

    combined_gamelogs_df['REST_DIFF'] = combined_gamelogs_df['DAYS_REST'] - combined_gamelogs_df['OPP_DAYS_REST']

    combined_gamelogs_df = combined_gamelogs_df.sort_values(by=['GAME_DATE'], ascending=False)
    return combined_gamelogs_df


def current_player_form(features_df):
    """Each player's form after their most recent game (one row per player).

    Includes that game, unlike the training features, so projections are
    not one game behind. Returns PLAYER_ID, PLAYER_NAME, TEAM_ABBREVIATION,
    LAST_GAME_DATE and the player form columns.
    """
    df = features_df.sort_values(['PLAYER_ID', 'GAME_DATE'])
    form = add_player_form(df, shift=0)
    latest = form.groupby('PLAYER_ID').tail(1)
    out = latest[['PLAYER_ID', 'PLAYER_NAME', 'TEAM_ID', 'TEAM_ABBREVIATION', 'GAME_DATE'] + PLAYER_FORM_COLUMNS]
    return out.rename(columns={'GAME_DATE': 'LAST_GAME_DATE'}).reset_index(drop=True)


def current_team_form(features_df):
    """Each team's pace and defensive profile after its most recent game.

    Returns TEAM_ABBREVIATION, TEAM_PACE_10G and the OPP_* defense columns
    (describing that team as a defender)."""
    totals = team_games(features_df)
    pace = team_pace(totals, shift=0).sort_values('GAME_DATE').groupby('TEAM_ABBREVIATION').tail(1)
    defense = defense_form(totals, shift=0).sort_values('GAME_DATE').groupby('DEFENDING_TEAM').tail(1)
    defense = defense.rename(columns={'DEFENDING_TEAM': 'TEAM_ABBREVIATION'})
    return (pace[['TEAM_ABBREVIATION', 'TEAM_PACE_10G']]
            .merge(defense[['TEAM_ABBREVIATION'] + DEFENSE_COLUMNS], on='TEAM_ABBREVIATION', how='outer')
            .reset_index(drop=True))
