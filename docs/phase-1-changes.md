# Phase 1: honest model

Goal: remove data leakage, measure accuracy the way it would have worked in
real time, and keep a history of every model and projection. Builds on
`phase-0-stabilize`.

## Leaks closed

| Problem | Fix | File |
| --- | --- | --- |
| `TEAM_EST_POSSESSIONS` (possessions in the game being predicted) was a model feature | The model now uses an explicit `FEATURE_COLUMNS` list without it; `TEAM_PACE_10G` (team possessions over its previous 10 games) replaces it | `nba_pipeline/features.py` |
| Opponent 10-game sums were shifted across the whole table, so a team's first game could see another team's later games | Rolling sums are shifted within each defending team | `nba_pipeline/features.py` |
| Opponent shooting ratios were 0 when a team had no history | Left empty so the imputer fills them | `nba_pipeline/features.py` |

Tests now check that changing the stats of the last game day does not change
any earlier row's player, team or opponent features (this failed before the fix).

## Model

- Pipeline per stat: median imputation, standard scaling, then LassoCV
  (`nba_pipeline/model.py`). Lasso penalizes all coefficients equally, so
  unscaled features were kept or dropped partly because of their units.
- LassoCV picks its penalty with time-ordered folds (`TimeSeriesSplit`).
- Projections use each player's form after their latest game, and each
  defense's last 10 games including the latest (`current_player_form`,
  `current_team_form`). Before, projections were one game stale.

## Evaluation

`nba_pipeline/evaluate.py` and `evaluate_model.py`: walk-forward by week
over the most recent season (starting 30 days in). Each week's model is
trained only on earlier games. Reports MAE, RMSE and bias for the model,
the season average and the 10-game average on the same rows, plus splits by
recent minutes and home/away. Written to `evaluation_report.txt`.

No real accuracy numbers yet: stats.nba.com refuses connections from the
cloud environment these changes were made in. Run
`python model_training.py` on your own computer to get them.

## Versions and history

- Each run saves `models/<version>.joblib` and `.json` (features, training
  range, walk-forward results).
- New tables `model_runs` and `projection_history`;
  `matchup_projections.model_version` shows which model made the current rows.
  Upgrade existing databases with `database/migrate_002_model_runs.sql`.
- The Java dashboard's queries are unaffected.

## Not done yet (Phase 2)

- Real schedules: projections are still every player vs every other team
  with neutral home and rest values.
- Results backfill and hit rates need projections for actual games, which
  comes with the schedule.
- Minutes model, injuries, and gradient boosting comparison.
- Preseason and playoff cut-off dates are still hardcoded for 2024-25 and 2025-26.
