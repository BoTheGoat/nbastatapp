"""Walk-forward evaluation: how the model would have done in real time.

For each test window (default: one week), the model is trained only on
games before the window starts and then predicts every game in the window.
Windows move forward through the test period. Errors are compared with two
simple baselines a bettor could compute by hand:

- season average (PTS_SEASON_AVG, etc.)
- 10-game average (PTS_10G_AVG, etc.)

Both baselines use only games before the one being predicted, like the
model's features. A model that does not beat them is not adding value.
"""
import logging

import numpy as np
import pandas as pd

from .model import TARGETS, train_models

log = logging.getLogger(__name__)

BASELINES = {'season_avg': '{t}_SEASON_AVG', 'avg_10g': '{t}_10G_AVG'}
MINUTE_BANDS = [0, 15, 25, 32, 60]


def walk_forward(df, targets=TARGETS, test_start=None, step_days=7, min_train_rows=500):
    """Return one row per (player-game, target) with actual and predicted values.

    test_start: first date to predict. Default: 30 days into the most
    recent season in df.
    """
    df = df.sort_values('GAME_DATE').reset_index(drop=True)
    if test_start is None:
        latest = df['SEASON_YEAR'].max()
        test_start = df.loc[df['SEASON_YEAR'] == latest, 'GAME_DATE'].min() + pd.Timedelta(days=30)
    test_start = pd.Timestamp(test_start)
    end = df['GAME_DATE'].max()

    out = []
    cutoff = test_start
    while cutoff <= end:
        window_end = cutoff + pd.Timedelta(days=step_days)
        train = df[df['GAME_DATE'] < cutoff]
        test = df[(df['GAME_DATE'] >= cutoff) & (df['GAME_DATE'] < window_end)]
        if len(test) and len(train) >= min_train_rows:
            trained = train_models(train, targets=targets, verbose=False)
            preds = trained.predict(test)
            for t in targets:
                block = pd.DataFrame({
                    'WINDOW_START': cutoff,
                    'GAME_DATE': test['GAME_DATE'].values,
                    'PLAYER_ID': test['PLAYER_ID'].values,
                    'PLAYER_NAME': test['PLAYER_NAME'].values,
                    'IS_HOME': test['IS_HOME'].values,
                    'MIN_10G_AVG': test['MIN_10G_AVG'].values,
                    'target': t,
                    'actual': test[t].values,
                    'model': preds[t],
                })
                for name, pattern in BASELINES.items():
                    block[name] = test[pattern.format(t=t)].values
                out.append(block)
        cutoff = window_end
    if not out:
        raise ValueError("No test windows had enough training data; lower min_train_rows or move test_start.")
    return pd.concat(out, ignore_index=True)


def _errors(frame, col):
    err = frame[col] - frame['actual']
    return pd.Series({'mae': err.abs().mean(), 'rmse': np.sqrt((err ** 2).mean()),
                      'bias': err.mean()})


def summarize(preds, by=None):
    """MAE / RMSE / bias for the model and each baseline, on the rows where
    every method has a prediction (so they are compared on the same games)."""
    methods = ['model'] + list(BASELINES)
    common = preds.dropna(subset=methods + ['actual']).copy()
    if by == 'minutes':
        common['minutes_band'] = pd.cut(common['MIN_10G_AVG'], MINUTE_BANDS, right=False)
        keys = ['target', 'minutes_band']
    elif by == 'home':
        common['venue'] = common['IS_HOME'].map({1: 'home', 0: 'away'})
        keys = ['target', 'venue']
    else:
        keys = ['target']
    rows = []
    for key, g in common.groupby(keys, observed=True):
        key = key if isinstance(key, tuple) else (key,)
        for m in methods:
            rows.append({**dict(zip(keys, key)), 'method': m, 'n': len(g), **_errors(g, m)})
    table = pd.DataFrame(rows)
    return table.round({'mae': 3, 'rmse': 3, 'bias': 3})


def headline(summary):
    """{target: {method: mae}} plus whether the model beats both baselines."""
    result = {}
    for t, g in summary.groupby('target'):
        maes = dict(zip(g['method'], g['mae']))
        result[t] = {
            'n': int(g['n'].iloc[0]),
            'mae': maes,
            'rmse': dict(zip(g['method'], g['rmse'])),
            'beats_baselines': all(maes['model'] < maes[b] for b in BASELINES),
        }
    return result


def report_text(summary, by_minutes=None, by_home=None):
    lines = ["Walk-forward evaluation (lower is better)", ""]
    lines.append(summary.to_string(index=False))
    for t, h in headline(summary).items():
        verdict = "beats" if h['beats_baselines'] else "does NOT beat"
        lines.append(f"{t}: model MAE {h['mae']['model']:.2f} {verdict} both baselines "
                     f"(season avg {h['mae']['season_avg']:.2f}, 10-game avg {h['mae']['avg_10g']:.2f}), n={h['n']}")
    if by_minutes is not None:
        lines += ["", "By recent minutes (MIN_10G_AVG):", by_minutes.to_string(index=False)]
    if by_home is not None:
        lines += ["", "Home vs away:", by_home.to_string(index=False)]
    return "\n".join(lines)
