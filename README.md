# NBA Player Prediction Model

## Overview
This project predicts NBA player performance (points, rebounds, assists) using real game data.

It is built as a simple data pipeline:
- Python collects and processes data
- MySQL stores the data
- Java (JDBC) retrieves and displays predictions

## Tech Stack
- Python
- MySQL
- Java (JDBC)
- Pandas
- nba_api

## How It Works
1. Pull NBA game logs using nba_api
2. Clean and store data in MySQL
3. Calculate recent performance (last 5 games)
4. Java backend queries the database
5. Output player projections

## Features
- Stores multi-season NBA player data
- Handles missing data (NaN to NULL)
- Calculates averages for points, rebounds, assists
- Supports filtering by team, matchup, and date

## Example Query
```sql
SELECT player_id,
       AVG(pts) AS avg_pts,
       AVG(reb) AS avg_reb,
       AVG(ast) AS avg_ast
FROM (
    SELECT *
    FROM player_game_logs
    WHERE player_id = ?
    ORDER BY game_date DESC
    LIMIT 5
) AS last5;

```

## Project layout

```
Python/
  nba_pipeline/        shared code
    config.py          settings from environment variables
    db.py              MySQL connection and batched writes
    ingest.py          nba_api game log fetching (one copy, used by all scripts)
    features.py        feature engineering
    charts.py          exploratory charts
    model.py           scaled LassoCV pipelines, one per stat
    evaluate.py        walk-forward evaluation vs season and 10-game baselines
    model_store.py     saves each trained model with a version
    projections.py     player vs opponent projections from current form
    loaders.py         loads players, game logs, aggregates, projections
  model_training.py    fetch -> features -> charts -> evaluate -> train -> projections CSV
  evaluate_model.py    re-run the walk-forward evaluation on saved features
  load_matchup_projections.py   projections CSV -> matchup_projections
  load_game_logs.py    fetch -> players + player_game_logs
  player_aggregrates.py  player_game_logs -> player_aggregates
  nba_daily_stats.py   preview regular-season game logs
  tests/               pytest suite (offline, synthetic data)
database/
  schema.sql           creates prediction_modeldb (drops it first!)
  migrate_001_unique_projections.sql  upgrade for databases made with the original schema
  migrate_002_model_runs.sql          Phase 1 upgrade: model_runs, projection_history
java/                  Tomcat/JSP dashboard (NetBeans project)
```

## Setup

1. Python 3.11+ and MySQL 8 (or MariaDB 10.6+).
2. `cd Python && pip install -r requirements.txt`
3. Database settings come from environment variables (see `.env.example`).
   Without them the scripts use the old defaults: `root`, empty password,
   `localhost:3306`, database `prediction_modeldb`.
4. Create the database: `mysql -u root -p < database/schema.sql`
   (this deletes an existing `prediction_modeldb`). If you already have data,
   run the `database/migrate_*.sql` files you have not run yet, in order, instead.

## Running the pipeline

From the `Python/` folder, in order:

```
python model_training.py            # --no-charts, --no-eval, --from-csv (reuse downloaded data)
python load_matchup_projections.py
python load_game_logs.py            # optional: fills Last 5 columns
python player_aggregrates.py        # optional: needs load_game_logs first
```

`model_training.py` writes `evaluation_report.txt`: walk-forward accuracy
(train only on games before each week, predict that week) for the model and
for two baselines, the season average and the 10-game average. Each run's
model is saved in `models/` with a version, and `load_matchup_projections.py`
records it in `model_runs` and `projection_history`.

`nba_api` calls stats.nba.com, which often refuses requests from cloud
servers, so run the fetch steps from your own computer.

Then run the `java/` project in NetBeans on Tomcat and open
`http://localhost:8080/senior_project/nba_dfs_dashboard`.

## Tests

```
cd Python
python -m pytest                      # offline, uses synthetic data
NBA_RUN_DB_TESTS=1 python -m pytest   # also runs the MySQL test (uses prediction_modeldb_test)
```

The tests use made-up data shaped like nba_api output. It is not real NBA data.
