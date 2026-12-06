"""Train one LassoCV model per stat, moved from model_training.py.

Behavior is unchanged in Phase 0 (same random 80/20 split, same features,
same settings), so results match the original script. Phase 1 replaces the
random split with walk-forward validation and adds scaling and baselines.
"""
import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LassoCV
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import train_test_split

log = logging.getLogger(__name__)

TARGETS = ['PTS', 'REB', 'AST']

# Same-game stats that would leak the answer into the features.
LEAKY_NUMERIC_COLS = [
    'PLAYER_ID', 'TEAM_ID', 'GAME_ID', 'GAME_DATE',
    'MIN', 'FGM', 'FGA', 'FG_PCT', 'FG3M', 'FG3A', 'FG3_PCT', 'FTM', 'FTA',
    'FT_PCT', 'OREB', 'DREB', 'REB', 'AST', 'TOV', 'STL', 'BLK', 'BLKA',
    'PF', 'PFD', 'PTS', 'PLUS_MINUS', 'USG_PCT', 'TS_PCT', 'AST_TOV_RATIO',
]


@dataclass
class TrainedModels:
    models: dict
    imputer: SimpleImputer
    feature_columns: list
    drop_cols: list
    metrics: dict = field(default_factory=dict)


def columns_to_drop(train_df):
    non_numeric = train_df.select_dtypes(exclude=['number']).columns.tolist()
    return list(set(LEAKY_NUMERIC_COLS + non_numeric))


def train_models(df, targets=TARGETS, test_size=0.2, random_state=42):
    train_df, test_df = train_test_split(df, test_size=test_size, random_state=random_state)
    drop_cols = columns_to_drop(train_df)

    models, metrics = {}, {}
    imputer = None
    X_train = None
    for target in targets:
        y_train = train_df[target]
        y_test = test_df[target]

        X_train = train_df.drop(columns=drop_cols, errors='ignore')
        X_test = test_df.drop(columns=drop_cols, errors='ignore')

        imputer = SimpleImputer(strategy='median')
        X_train_imputed = pd.DataFrame(imputer.fit_transform(X_train), columns=X_train.columns)
        X_test_imputed = pd.DataFrame(imputer.transform(X_test), columns=X_test.columns)

        model = LassoCV(cv=5, random_state=random_state)
        model.fit(X_train_imputed, y_train)

        test_preds = model.predict(X_test_imputed)
        rmse = float(np.sqrt(mean_squared_error(y_test, test_preds)))
        mae = float(mean_absolute_error(y_test, test_preds))

        importance = pd.DataFrame({
            'Feature': X_train_imputed.columns,
            'Coefficient': model.coef_,
        }).sort_values(by='Coefficient', key=abs, ascending=False)
        top = importance[importance['Coefficient'] != 0].head(3)

        metrics[target] = {'rmse': rmse, 'mae': mae, 'top_features': top.to_dict('records')}
        print(f"Test RMSE: {rmse:.2f} {target} | Test MAE: {mae:.2f} {target}")
        print(f"Top 3 Features for {target}:")
        print(top.to_string(index=False))

        models[target] = model

    return TrainedModels(
        models=models,
        imputer=imputer,
        feature_columns=list(X_train.columns),
        drop_cols=drop_cols,
        metrics=metrics,
    )
