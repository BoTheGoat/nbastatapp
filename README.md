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
  run_pipeline.py      THE ONE TO RUN: fetch -> features -> evaluate -> train -> CSV -> MySQL
  model_training.py    same, but stops at the CSVs (no database)
  load_matchup_projections.py   load an existing projections CSV into MySQL
  evaluate_model.py    re-run the walk-forward evaluation on saved features
  nba_pipeline/        shared code
    config.py          settings from .env / environment variables, current season
    ingest.py          nba_api fetching with retries; saves raw game logs
    features.py        feature engineering
    charts.py          exploratory charts (optional)
    model.py           scaled LassoCV pipelines, one per stat
    evaluate.py        walk-forward evaluation vs season and 10-game baselines
    model_store.py     saves each trained model with a version
    projections.py     player vs opponent projections from current form
    loaders.py         loads players, game logs, aggregates, projections
    db.py              MySQL connection, batched writes, schema check
    pipeline.py        the steps above, shared by the scripts
  output/              everything the scripts write (not in git)
  tests/               pytest suite (offline, synthetic data)
database/
  schema.sql           creates prediction_modeldb (drops it first!)
  migrate_001_unique_projections.sql  upgrade for databases made with the original schema
  migrate_002_model_runs.sql          Phase 1 upgrade: model_runs, projection_history
java/                  Tomcat/JSP dashboard (NetBeans project; frozen, see docs/cleanup-changes.md)
```

## Setup

1. **Python 3.12 or newer** (3.14 works) and MySQL 8 (or MariaDB 10.6+).
2. `cd Python` then `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` in the repository folder and fill in your
   database user and password. The scripts read it themselves, on Windows too.
   Without it they use `root` with an empty password on `localhost:3306`.
4. Create the database: `mysql -u root -p < database/schema.sql`
   (this deletes an existing `prediction_modeldb`). If you already have data,
   run the `database/migrate_*.sql` files you have not run yet, in order, instead.
   The pipeline checks this before loading and tells you which file is missing.

## Running the pipeline

```
python Python/run_pipeline.py
```

It works from any folder, including an IDE's Run button. Options:
`--no-eval` (much faster), `--no-db` (stop at the CSVs), `--from-cache`
(don't download again), `--charts`, `--seasons 2025-26,2026-27`.

- Seasons default to last season and the current one, worked out from
  today's date. Regular Season, Play-In and Playoff games are fetched
  separately, so preseason games never get in.
- Raw game logs are saved in `Python/output/raw/`. Finished seasons are read
  from there; only the current season is downloaded again. Requests are
  retried 3 times with a 60-second timeout.
- Only players who played in the last 30 days of the data are projected
  (`NBA_ACTIVE_DAYS`).
- Each run writes `evaluation_report.txt` (walk-forward accuracy against the
  season and 10-game averages), saves the model in `output/models/` with a
  version, and records it in `model_runs` and `projection_history`.

`nba_api` calls stats.nba.com, which often refuses requests from cloud
servers, so run it from your own computer.

The `java/` dashboard still reads `matchup_projections` from the same
database: run it in NetBeans on Tomcat and open
`http://localhost:8080/senior_project/nba_dfs_dashboard`.

## Tests

```
cd Python
python -m pytest                      # offline, uses synthetic data
NBA_RUN_DB_TESTS=1 python -m pytest   # also runs the MySQL tests (uses prediction_modeldb_test)
```

The tests use made-up data shaped like nba_api output. It is not real NBA data.
