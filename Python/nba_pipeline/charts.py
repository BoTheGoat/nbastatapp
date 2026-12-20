"""Exploratory charts (PNG and Plotly HTML), moved from model_training.py.

Phase 0 fix: each scatter now samples at most the rows it has, instead of
crashing when a filtered subset has fewer than 5,000 rows.
"""
import os

import matplotlib
matplotlib.use("Agg")  # write files without needing a display
import matplotlib.pyplot as plt
import numpy as np
import plotly.express as px
import seaborn as sns


def _sample(frame, n=5000):
    return frame.sample(min(n, len(frame)), random_state=42)


def make_charts(df, out_dir="."):
    """Write the exploratory charts into out_dir."""
    def out(name):
        return os.path.join(out_dir, name)


    # --- 1: Correlation Heatmap ---
    # Selecting key numeric columns to see how they interact
    numeric_cols = ['MIN', 'PTS', 'AST', 'REB', 'USG_PCT', 'TS_PCT', 'PLUS_MINUS', 'DAYS_REST', 'TEAM_EST_POSSESSIONS']

    plt.figure(figsize=(10, 8))
    sns.heatmap(df[numeric_cols].corr(), annot=True, cmap='coolwarm', fmt=".2f")
    plt.title('Correlation Heatmap of Key Metrics')
    plt.tight_layout()
    plt.savefig(out('correlation_heatmap.png'))
    plt.close()

    # --- 2: Usage vs Points (by Win/Loss) ---
    plot_df_prelim2 = _sample(df.dropna(subset=['USG_PCT', 'PTS', 'WL']))
    fig_prelim2 = px.scatter(
        plot_df_prelim2, 
        x='USG_PCT', 
        y='PTS', 
        color='WL',
        hover_name='PLAYER_NAME',
        hover_data=['GAME_DATE', 'MATCHUP', 'MIN'],
        title='Usage Percentage vs. Points Scored',
        labels={'USG_PCT': 'Usage Percentage', 'PTS': 'Points Scored'},
        color_discrete_map={'W':'#2ecc71', 'L':'#e74c3c'},
        opacity=0.6
    )
    fig_prelim2.write_html(out('usage_vs_pts.html'))

    # --- 3: True Shooting vs. Usage Rate ---
    plot_df1 = _sample(df[(df['MIN'] > 15) & df['USG_PCT'].notnull() & df['TS_PCT'].notnull()])
    fig1 = px.scatter(
        plot_df1, 
        x='USG_PCT', 
        y='TS_PCT', 
        size='MIN', 
        color='MIN',
        hover_name='PLAYER_NAME',
        hover_data=['GAME_DATE', 'MATCHUP', 'PTS', 'MIN'],
        title='Player Efficiency (TS% vs USG%)',
        labels={'USG_PCT': 'Usage Percentage', 'TS_PCT': 'True Shooting Percentage'},
        color_continuous_scale='viridis',
        opacity=0.7
    )
    fig1.write_html(out('ts_vs_usg.html'))

    # --- 4: Plus/Minus by Rest Diff ---
    plt.figure(figsize=(10, 6))
    sns.boxplot(data=df, x='REST_DIFF', y='PLUS_MINUS', hue='REST_DIFF', palette='coolwarm', legend=False)
    plt.title('Plus/Minus by Rest Differential')
    plt.xlabel('Rest Differential (Player Rest - Opponent Rest in Days)')
    plt.ylabel('Player Plus/Minus')
    plt.axhline(0, color='black', linestyle='--', alpha=0.5)
    plt.tight_layout()
    plt.savefig(out('rest_advantage.png'))
    plt.close()

    # --- 5: Opponent Defense vs Points Scored ---
    plot_df4 = _sample(df.dropna(subset=['OPP_PTS_ALLOWED_10G', 'PTS']))
    fig4 = px.scatter(
        plot_df4, 
        x='OPP_PTS_ALLOWED_10G', 
        y='PTS', 
        hover_name='PLAYER_NAME',
        hover_data=['GAME_DATE', 'MATCHUP', 'MIN'],
        trendline='ols', # Adds the ordinary least squares regression line
        trendline_color_override='black',
        title='Matchup Impact (Opponent Defense vs. Points Scored)',
        labels={'OPP_PTS_ALLOWED_10G': 'Opponent Average Pts Allowed (Last 10G)', 'PTS': 'Actual Points Scored'},
        color_discrete_sequence=['purple'],
        opacity=0.4
    )
    fig4.write_html(out('opp_defense_vs_pts.html'))

    # --- 6: Opponent Pace vs Player Stats ---
    plot_df5 = _sample(df.dropna(subset=['OPP_PACE_10G', 'PTS']))
    fig5 = px.scatter(
        plot_df5, 
        x='OPP_PACE_10G', 
        y='PTS', 
        hover_name='PLAYER_NAME',
        hover_data=['GAME_DATE', 'MATCHUP', 'MIN'],
        trendline='ols', # Adds the ordinary least squares regression line
        trendline_color_override='blue',
        title='Opponent Pace vs. Points Scored',
        labels={'OPP_PACE_10G': 'Opponent 10-Game Pace', 'PTS': 'Points Scored'},
        color_discrete_sequence=['gray'],
        opacity=0.4
    )
    fig5.write_html(out('pace_vs_pts.html'))

    # --- 7: Playoff Minutes Distribution ---
    plt.figure(figsize=(9, 6))
    df_playoff = df.copy()
    df_playoff['SEASON_TYPE'] = df_playoff['IS_PLAYOFF'].map({0: 'Regular Season', 1: 'Playoffs'})
    df_rotation = df_playoff[df_playoff['MIN'] > 10]

    sns.violinplot(data=df_rotation.dropna(subset=['SEASON_TYPE', 'MIN']), 
                   x='SEASON_TYPE', y='MIN', hue='SEASON_TYPE', palette={'Regular Season': '#3498db', 'Playoffs': '#e74c3c'},
                   inner='quartile', legend=False)
    plt.title('Minutes Distribution: Regular Season vs Playoffs (Rotation Players)')
    plt.ylabel('Minutes Played')
    plt.xlabel('')
    plt.tight_layout()
    plt.savefig(out('playoff_minutes.png'))
    plt.close()

    # --- 8: Diminishing Returns of Usage ---
    plt.figure(figsize=(10, 8))
    plot_df8 = df[(df['MIN'] > 10) & df['USG_PCT'].notnull() & df['TS_PCT'].notnull()]
    hb = plt.hexbin(plot_df8['USG_PCT'], plot_df8['TS_PCT'], gridsize=40, cmap='inferno', mincnt=1)
    cb = plt.colorbar(hb, label='Number of Games')
    plt.xlabel('Usage Percentage (USG_PCT)')
    plt.ylabel('True Shooting Percentage (TS_PCT)')
    plt.title('Density of Usage vs True Shooting')
    plt.tight_layout()
    plt.savefig(out('usage_hexbin.png'))
    plt.close()

    # --- 9: Tracking "Hot" and "Cold" Streaks ---
    top_player = df.groupby('PLAYER_NAME')['PTS'].sum().idxmax()
    player_df = df[df['PLAYER_NAME'] == top_player].sort_values('GAME_DATE').copy()
    player_df['PTS_DIFF'] = player_df['PTS_10G_AVG'] - player_df['PTS_SEASON_AVG']
    player_df = player_df.dropna(subset=['GAME_DATE', 'PTS_DIFF'])

    plt.figure(figsize=(12, 6))
    x = np.arange(len(player_df))
    y = player_df['PTS_DIFF'].values

    plt.fill_between(x, y, 0, where=(y >= 0), color='mediumseagreen', alpha=0.6, interpolate=True, label='Hot Streak (Above Avg)')
    plt.fill_between(x, y, 0, where=(y < 0), color='indianred', alpha=0.6, interpolate=True, label='Cold Streak (Below Avg)')
    plt.plot(x, y, color='black', linewidth=1.5, alpha=0.8)
    plt.axhline(0, color='black', linestyle='--', linewidth=1)

    plt.title(f'{top_player}: Form Tracker (10-Game Avg vs Season Avg)')
    plt.xlabel('Games Played (Chronological)')
    plt.ylabel('Points Differential (10G Avg - Season Avg)')
    plt.legend()
    plt.tight_layout()
    plt.savefig(out('hot_cold_streaks.png'))
    plt.close()

