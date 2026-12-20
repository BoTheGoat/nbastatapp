# Phase 0: stabilize the existing code

Goal: make the current pipeline run end to end and be testable, without
changing what the model predicts. Verified by running the original
`model_training.py` and the new one on the same synthetic data: both CSV
outputs are identical (`tests/test_pipeline_regression.py` keeps checking this).

## Bugs fixed

| Finding | File | Fix |
| --- | --- | --- |
| Syntax error stopped the whole script | `Python/load_matchup_projections.py` | Rewritten as a small entry point; the print is valid |
| `players` never filled, so game log and aggregate inserts failed the foreign key (confirmed: MySQL error 1452) | `nba_pipeline/loaders.py` | `load_game_logs` upserts players (latest team) first |
| Re-loading projections duplicated rows | `database/schema.sql`, new `migrate_001_unique_projections.sql` | Unique key on player, team, opponent so the existing upsert works |
| Game log re-load only updated 7 of 26 columns | `nba_pipeline/loaders.py` | Upsert updates every stat column |
| Aggregates inserted every row twice, row by row in batches of 10 | `nba_pipeline/loaders.py` | Computes one current row per player and writes it once |
| `player_aggregates.slate_date` stayed at the player's first game forever (not in the UPDATE list) | `nba_pipeline/loaders.py` | `slate_date` now updates; all stat values unchanged |
| Charts crashed when a filtered subset had under 5,000 rows | `nba_pipeline/charts.py` | Sample at most the rows available |
| Importing `nba_daily_stats.py` downloaded two seasons | `Python/nba_daily_stats.py` | Download only runs under `if __name__ == "__main__"` |

## Structure and duplication

- `model_training.py` (one 450-line script) is now `nba_pipeline/` modules:
  `ingest`, `features`, `charts`, `model`, `projections`. Code moved, not rewritten.
- The two copies of `get_multi_season_gamelogs` are one function,
  `ingest.fetch_gamelogs`, with options for the two behaviors.
- Four hardcoded database connections are one, `db.get_connection`, using
  environment variables (`.env.example`). Defaults match the old values, so
  nothing breaks for an existing setup.
- Row-by-row inserts replaced by batched `executemany`; errors roll back the batch and are reported.
- Scripts exit with a non-zero code on failure, so a scheduler can detect it.

## Added

- `Python/requirements.txt` (pinned versions tested here)
- `Python/tests/`: 23 tests (offline, synthetic data) + 1 MySQL integration test
- `.gitignore`, `.env.example`, setup and run instructions in `README.md`

## Deliberately NOT changed (Phase 1+)

- Model results: the same-game `TEAM_EST_POSSESSIONS` feature, the
  cross-team shift in opponent features (a test marks this as a known
  failure), the random train/test split, and no feature scaling.
- Every-player-vs-every-team projections with neutral home/rest.
- Preseason and playoff cut-off dates are hardcoded for 2024-25 and 2025-26 only.
- Java dashboard: unchanged. The schema change does not affect its queries.
