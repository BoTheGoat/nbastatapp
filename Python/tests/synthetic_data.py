"""Synthetic PlayerGameLogs-shaped data for tests.

This is NOT real NBA data. It only mimics the columns and structure that
nba_api's PlayerGameLogs endpoint returns, so the pipeline can be tested
without network access.
"""
import numpy as np
import pandas as pd

TEAMS = [
    (1610612738, "BOS"), (1610612755, "PHI"), (1610612752, "NYK"),
    (1610612737, "ATL"), (1610612747, "LAL"), (1610612760, "OKC"),
]

RANK_COLS = [
    'GP_RANK', 'W_RANK', 'L_RANK', 'W_PCT_RANK', 'MIN_RANK', 'FGM_RANK', 'FGA_RANK', 'FG_PCT_RANK',
    'FG3M_RANK', 'FG3A_RANK', 'FG3_PCT_RANK', 'FTM_RANK', 'FTA_RANK', 'FT_PCT_RANK', 'OREB_RANK',
    'DREB_RANK', 'REB_RANK', 'AST_RANK', 'TOV_RANK', 'STL_RANK', 'BLK_RANK', 'BLKA_RANK', 'PF_RANK',
    'PFD_RANK', 'PTS_RANK', 'PLUS_MINUS_RANK', 'NBA_FANTASY_PTS_RANK', 'DD2_RANK', 'TD3_RANK',
    'WNBA_FANTASY_PTS_RANK',
]


def make_season(season, start, n_rounds=30, players_per_team=5, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    date = pd.Timestamp(start)
    game_no = 0
    for rnd in range(n_rounds):
        order = rng.permutation(len(TEAMS))
        for k in range(0, len(order), 2):
            home, away = TEAMS[order[k]], TEAMS[order[k + 1]]
            game_no += 1
            game_id = f"00{season[2:4]}{game_no:05d}"
            home_win = rng.random() < 0.5
            for (team_id, abbr), opp, is_home in ((home, away, True), (away, home, False)):
                won = home_win if is_home else not home_win
                for p in range(players_per_team):
                    pid = 1630000 + (team_id % 1000) * 10 + p
                    mins = float(np.clip(rng.normal(30 - 3 * p, 4), 5, 44))
                    fga = int(rng.poisson(mins / 2.5))
                    fgm = int(rng.binomial(fga, 0.46))
                    fg3a = int(rng.poisson(fga * 0.35))
                    fg3m = int(rng.binomial(fg3a, 0.36))
                    fg3m = min(fg3m, fgm)
                    fta = int(rng.poisson(mins / 10))
                    ftm = int(rng.binomial(fta, 0.78))
                    oreb = int(rng.poisson(mins / 25))
                    dreb = int(rng.poisson(mins / 8))
                    rows.append({
                        'SEASON_YEAR': season, 'PLAYER_ID': pid,
                        'PLAYER_NAME': f"Test Player {abbr}{p}", 'NICKNAME': f"P{p}",
                        'TEAM_ID': team_id, 'TEAM_ABBREVIATION': abbr, 'TEAM_NAME': f"Team {abbr}",
                        'GAME_ID': game_id, 'GAME_DATE': date.strftime('%Y-%m-%dT00:00:00'),
                        'MATCHUP': f"{abbr} vs. {opp[1]}" if is_home else f"{abbr} @ {opp[1]}",
                        'WL': 'W' if won else 'L', 'MIN': round(mins, 2),
                        'FGM': fgm, 'FGA': fga, 'FG_PCT': round(fgm / fga, 3) if fga else 0.0,
                        'FG3M': fg3m, 'FG3A': fg3a, 'FG3_PCT': round(fg3m / fg3a, 3) if fg3a else 0.0,
                        'FTM': ftm, 'FTA': fta, 'FT_PCT': round(ftm / fta, 3) if fta else 0.0,
                        'OREB': oreb, 'DREB': dreb, 'REB': oreb + dreb,
                        'AST': int(rng.poisson(mins / 7)), 'TOV': int(rng.poisson(mins / 15)),
                        'STL': int(rng.poisson(1)), 'BLK': int(rng.poisson(0.6)), 'BLKA': int(rng.poisson(0.6)),
                        'PF': int(rng.poisson(2)), 'PFD': int(rng.poisson(2)),
                        'PTS': 2 * (fgm - fg3m) + 3 * fg3m + ftm,
                        'PLUS_MINUS': int(rng.integers(-20, 21)),
                        'NBA_FANTASY_PTS': 0.0, 'DD2': 0, 'TD3': 0, 'WNBA_FANTASY_PTS': 0.0,
                        'AVAILABLE_FLAG': 1 if rng.random() > 0.03 else 0,
                        'MIN_SEC': f"{int(mins)}:00", 'TEAM_COUNT': 1,
                    })
        date += pd.Timedelta(days=int(rng.integers(1, 4)))
    df = pd.DataFrame(rows)
    for c in RANK_COLS:
        df[c] = 1
    return df


def make_gamelogs(seasons=('2024-25', '2025-26')):
    starts = {'2024-25': '2024-10-25', '2025-26': '2025-10-24'}
    return {s: make_season(s, starts[s], seed=i) for i, s in enumerate(seasons)}
