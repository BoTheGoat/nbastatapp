"""Train the projection models: one pipeline per stat.

Each pipeline is: median imputation -> standard scaling -> LassoCV.
Scaling matters for Lasso, because its penalty treats every coefficient
the same; without it, features measured in big units (points allowed) and
small ones (shooting percentages) were penalized unequally.

The regularization strength is chosen with time-ordered cross-validation
(TimeSeriesSplit), so it is never tuned on games that happen before the
games used to fit it. Honest accuracy numbers come from evaluate.py
(walk-forward), not from this module.
"""
import logging
from dataclasses import dataclass, field

import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LassoCV
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .features import FEATURE_COLUMNS

log = logging.getLogger(__name__)

TARGETS = ['PTS', 'REB', 'AST']


@dataclass
class TrainedModels:
    models: dict                      # target -> fitted Pipeline
    feature_columns: list
    train_rows: int = 0
    train_start: str = ''
    train_end: str = ''
    metrics: dict = field(default_factory=dict)

    def predict(self, X):
        X = X[self.feature_columns]
        return {t: m.predict(X) for t, m in self.models.items()}

    def coefficients(self, target):
        pipe = self.models[target]
        lasso = pipe.named_steps['lasso']
        return (pd.DataFrame({'Feature': self.feature_columns, 'Coefficient': lasso.coef_})
                  .sort_values(by='Coefficient', key=abs, ascending=False))


def make_pipeline(random_state=42, cv_splits=5):
    return Pipeline([
        ('impute', SimpleImputer(strategy='median', keep_empty_features=True)),
        ('scale', StandardScaler()),
        ('lasso', LassoCV(cv=TimeSeriesSplit(n_splits=cv_splits), random_state=random_state,
                          max_iter=10000)),
    ])


def train_models(df, targets=TARGETS, feature_columns=FEATURE_COLUMNS, verbose=True):
    """Fit one pipeline per target on all rows of df (sorted by date first)."""
    df = df.sort_values('GAME_DATE')
    X = df[feature_columns]
    models = {}
    for target in targets:
        pipe = make_pipeline()
        pipe.fit(X, df[target])
        models[target] = pipe
    trained = TrainedModels(
        models=models,
        feature_columns=list(feature_columns),
        train_rows=len(df),
        train_start=str(df['GAME_DATE'].min().date()),
        train_end=str(df['GAME_DATE'].max().date()),
    )
    if verbose:
        for target in targets:
            top = trained.coefficients(target)
            top = top[top['Coefficient'] != 0].head(3)
            print(f"Top 3 features for {target} (scaled coefficients):")
            print(top.to_string(index=False))
    return trained
