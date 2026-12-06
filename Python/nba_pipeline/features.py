"""Feature engineering for the projection model.

Moved unchanged from model_training.py (Phase 0). Every rolling average is
shifted one game so it only uses games before the one being predicted.
Known issues to fix in Phase 1 (they change results, so not fixed here):
TEAM_EST_POSSESSIONS uses same-game data, and the opponent 10-game sums
are shifted across teams instead of within each team.
"""
import numpy as np
import pandas as pd


def build_features(combined_gamelogs_df):
    """Clean raw PlayerGameLogs rows and add model features.

    Returns a new DataFrame sorted by GAME_DATE, newest first.
    """
    combined_gamelogs_df = combined_gamelogs_df.copy()

    # 1. Base Filters & Date Formatting
    combined_gamelogs_df = combined_gamelogs_df[combined_gamelogs_df['AVAILABLE_FLAG'] == 1]
    combined_gamelogs_df['GAME_DATE'] = pd.to_datetime(combined_gamelogs_df['GAME_DATE'])

    # Drop Preseason
    drop_24_25 = (combined_gamelogs_df['SEASON_YEAR'] == '2024-25') & (combined_gamelogs_df['GAME_DATE'] < '2024-10-22')
    drop_25_26 = (combined_gamelogs_df['SEASON_YEAR'] == '2025-26') & (combined_gamelogs_df['GAME_DATE'] < '2025-10-21')
    combined_gamelogs_df = combined_gamelogs_df[~(drop_24_25 | drop_25_26)]

    # Drop All-Star Games
    combined_gamelogs_df = combined_gamelogs_df[combined_gamelogs_df['TEAM_ABBREVIATION'].notna()]

    # 2. Simple Indicators
    playoff_24_25 = (combined_gamelogs_df['SEASON_YEAR'] == '2024-25') & (combined_gamelogs_df['GAME_DATE'] >= '2025-04-15')
    playoff_25_26 = (combined_gamelogs_df['SEASON_YEAR'] == '2025-26') & (combined_gamelogs_df['GAME_DATE'] >= '2026-04-14')
    combined_gamelogs_df['IS_PLAYOFF'] = (playoff_24_25 | playoff_25_26).astype(int)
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
        'MIN_SEC', 'TEAM_COUNT', 'AVAILABLE_FLAG'
    ]
    existing_cols = [col for col in columns_to_drop if col in combined_gamelogs_df.columns]
    combined_gamelogs_df = combined_gamelogs_df.drop(columns=existing_cols)

    # Player Historical Stats & Efficiency
    combined_gamelogs_df = combined_gamelogs_df.sort_values(by=['PLAYER_ID', 'GAME_DATE'])

    # Season YTD Averages
    combined_gamelogs_df['PTS_SEASON_AVG'] = combined_gamelogs_df.groupby(['SEASON_YEAR', 'PLAYER_ID', 'TEAM_ID'])['PTS'].transform(lambda x: x.expanding().mean().shift(1)).round(1)
    combined_gamelogs_df['AST_SEASON_AVG'] = combined_gamelogs_df.groupby(['SEASON_YEAR', 'PLAYER_ID', 'TEAM_ID'])['AST'].transform(lambda x: x.expanding().mean().shift(1)).round(1)
    combined_gamelogs_df['REB_SEASON_AVG'] = combined_gamelogs_df.groupby(['SEASON_YEAR', 'PLAYER_ID', 'TEAM_ID'])['REB'].transform(lambda x: x.expanding().mean().shift(1)).round(1)
    combined_gamelogs_df['MIN_SEASON_AVG'] = combined_gamelogs_df.groupby(['SEASON_YEAR', 'PLAYER_ID', 'TEAM_ID'])['MIN'].transform(lambda x: x.expanding().mean().shift(1)).round(1)
    combined_gamelogs_df['USG_SEASON_AVG'] = combined_gamelogs_df.groupby(['SEASON_YEAR', 'PLAYER_ID', 'TEAM_ID'])['USG_PCT'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)

    # 10-Game Baselines
    combined_gamelogs_df['PTS_10G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['PTS'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)
    combined_gamelogs_df['AST_10G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['AST'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)
    combined_gamelogs_df['REB_10G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['REB'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)
    combined_gamelogs_df['MIN_10G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['MIN'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)
    combined_gamelogs_df['USG_10G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['USG_PCT'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)

    # Opportunity & Hot Streak Trackers
    combined_gamelogs_df['PTS_3G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['PTS'].transform(lambda x: x.rolling(window=3, min_periods=1).mean().shift(1)).round(1)
    combined_gamelogs_df['AST_3G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['AST'].transform(lambda x: x.rolling(window=3, min_periods=1).mean().shift(1)).round(1)
    combined_gamelogs_df['REB_3G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['REB'].transform(lambda x: x.rolling(window=3, min_periods=1).mean().shift(1)).round(1)
    combined_gamelogs_df['MIN_3G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['MIN'].transform(lambda x: x.rolling(window=3, min_periods=1).mean().shift(1)).round(1)
    combined_gamelogs_df['USG_3G_AVG'] = combined_gamelogs_df.groupby(['PLAYER_ID', 'TEAM_ID'])['USG_PCT'].transform(lambda x: x.rolling(window=3, min_periods=1).mean().shift(1)).round(1)

    # Efficiency
    combined_gamelogs_df['TS_PCT'] = (combined_gamelogs_df['PTS'] / (2 * (combined_gamelogs_df['FGA'] + 0.44 * combined_gamelogs_df['FTA']))).fillna(0).round(3)
    combined_gamelogs_df['AST_TOV_RATIO'] = (combined_gamelogs_df['AST'] / (combined_gamelogs_df['TOV'] + 0.1)).round(2)

    # Opponent Rest Logic (FIXED SEASON CONTINUITY)
    # Ensure SEASON_YEAR is pulled so we can group by it
    team_dates = combined_gamelogs_df[['SEASON_YEAR', 'TEAM_ABBREVIATION', 'GAME_ID', 'GAME_DATE']].drop_duplicates()
    team_dates = team_dates.sort_values(['TEAM_ABBREVIATION', 'GAME_DATE'])

    # Group by Season AND Team
    team_dates['TEAM_PREV_GAME'] = team_dates.groupby(['SEASON_YEAR', 'TEAM_ABBREVIATION'])['GAME_DATE'].shift(1)

    # Calculate, fill with 4, and cap at 8 days
    team_dates['OPP_DAYS_REST'] = (team_dates['GAME_DATE'] - team_dates['TEAM_PREV_GAME']).dt.days
    team_dates['OPP_DAYS_REST'] = team_dates['OPP_DAYS_REST'].fillna(4).clip(upper=8).astype(int)

    team_rest_df = team_dates[['GAME_ID', 'TEAM_ABBREVIATION', 'OPP_DAYS_REST']].rename(columns={'TEAM_ABBREVIATION': 'OPPONENT'})
    combined_gamelogs_df = combined_gamelogs_df.merge(team_rest_df, on=['GAME_ID', 'OPPONENT'], how='left')

    # Opponent Defensive, Shooting & Pace Metrics Logic
    team_game_totals = combined_gamelogs_df.groupby(['GAME_ID', 'GAME_DATE', 'TEAM_ABBREVIATION', 'OPPONENT'])[['PTS', 'AST', 'REB', 'FGM', 'FGA', 'FG3M', 'FG3A', 'FTA', 'TOV', 'STL', 'BLK', 'OREB']].sum().reset_index()

    defensive_stats = team_game_totals.rename(columns={
        'OPPONENT': 'DEFENDING_TEAM',
        'PTS': 'PTS_ALLOWED', 'AST': 'AST_ALLOWED', 'REB': 'REB_ALLOWED',
        'FGM': 'FGM_ALLOWED', 'FGA': 'FGA_ALLOWED', 'FG3M': 'FG3M_ALLOWED', 
        'FG3A': 'FG3A_ALLOWED', 'FTA': 'FTA_ALLOWED', 'TOV': 'TOV_ALLOWED',
        'STL': 'STL_ALLOWED', 'BLK': 'BLK_ALLOWED', 'OREB': 'OREB_ALLOWED'
    })

    defensive_stats = defensive_stats.sort_values(by=['DEFENDING_TEAM', 'GAME_DATE'])

    defensive_stats['OPP_EST_POSSESSIONS'] = defensive_stats['FGA_ALLOWED'] - defensive_stats['OREB_ALLOWED'] + defensive_stats['TOV_ALLOWED'] + (0.44 * defensive_stats['FTA_ALLOWED'])

    rolling_opp = defensive_stats.groupby('DEFENDING_TEAM').rolling(window=10, min_periods=1)

    opp_pts_10g = rolling_opp['PTS_ALLOWED'].sum().shift(1).reset_index(0, drop=True)
    opp_fga_10g = rolling_opp['FGA_ALLOWED'].sum().shift(1).reset_index(0, drop=True)
    opp_fta_10g = rolling_opp['FTA_ALLOWED'].sum().shift(1).reset_index(0, drop=True)
    opp_ast_10g = rolling_opp['AST_ALLOWED'].sum().shift(1).reset_index(0, drop=True)
    opp_tov_10g = rolling_opp['TOV_ALLOWED'].sum().shift(1).reset_index(0, drop=True)
    opp_fgm_10g = rolling_opp['FGM_ALLOWED'].sum().shift(1).reset_index(0, drop=True)
    opp_fg3m_10g = rolling_opp['FG3M_ALLOWED'].sum().shift(1).reset_index(0, drop=True)
    opp_fg3a_10g = rolling_opp['FG3A_ALLOWED'].sum().shift(1).reset_index(0, drop=True)

    defensive_stats['OPP_TS_PCT_ALLOWED_10G'] = (opp_pts_10g / (2 * (opp_fga_10g + 0.44 * opp_fta_10g))).fillna(0).round(3)
    defensive_stats['OPP_AST_TOV_RATIO_ALLOWED_10G'] = (opp_ast_10g / (opp_tov_10g + 0.1)).fillna(0).round(2)
    defensive_stats['OPP_FG_PCT_ALLOWED_10G'] = (opp_fgm_10g / opp_fga_10g).fillna(0).round(3)
    defensive_stats['OPP_FG3_PCT_ALLOWED_10G'] = (opp_fg3m_10g / opp_fg3a_10g).fillna(0).round(3)

    defensive_stats['OPP_PTS_ALLOWED_10G'] = defensive_stats.groupby('DEFENDING_TEAM')['PTS_ALLOWED'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)
    defensive_stats['OPP_AST_ALLOWED_10G'] = defensive_stats.groupby('DEFENDING_TEAM')['AST_ALLOWED'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)
    defensive_stats['OPP_REB_ALLOWED_10G'] = defensive_stats.groupby('DEFENDING_TEAM')['REB_ALLOWED'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)
    defensive_stats['OPP_STL_ALLOWED_10G'] = defensive_stats.groupby('DEFENDING_TEAM')['STL_ALLOWED'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)
    defensive_stats['OPP_BLK_ALLOWED_10G'] = defensive_stats.groupby('DEFENDING_TEAM')['BLK_ALLOWED'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)

    defensive_stats['OPP_PACE_10G'] = defensive_stats.groupby('DEFENDING_TEAM')['OPP_EST_POSSESSIONS'].transform(lambda x: x.rolling(window=10, min_periods=1).mean().shift(1)).round(1)

    cols_to_keep = [
        'GAME_ID', 'DEFENDING_TEAM', 'OPP_PTS_ALLOWED_10G', 'OPP_AST_ALLOWED_10G', 
        'OPP_REB_ALLOWED_10G', 'OPP_FG_PCT_ALLOWED_10G', 'OPP_FG3_PCT_ALLOWED_10G',
        'OPP_TS_PCT_ALLOWED_10G', 'OPP_AST_TOV_RATIO_ALLOWED_10G',
        'OPP_STL_ALLOWED_10G', 'OPP_BLK_ALLOWED_10G', 'OPP_PACE_10G'
    ]

    combined_gamelogs_df = combined_gamelogs_df.merge(
        defensive_stats[cols_to_keep], 
        left_on=['GAME_ID', 'OPPONENT'], 
        right_on=['GAME_ID', 'DEFENDING_TEAM'], 
        how='left'
    ).drop(columns=['DEFENDING_TEAM'])

    # Rest advantage logic
    combined_gamelogs_df['REST_DIFF'] = combined_gamelogs_df['DAYS_REST'] - combined_gamelogs_df['OPP_DAYS_REST']

    # Final Sort and Export
    combined_gamelogs_df = combined_gamelogs_df.sort_values(by=['GAME_DATE'], ascending=False)

    return combined_gamelogs_df
