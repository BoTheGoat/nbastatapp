# Cleanup: fix the errors that stop a run

Builds on `phase-1-honest-model`. Model math is unchanged: the golden test
outputs still match exactly.

## Errors fixed

| Problem | What you saw | Fix |
| --- | --- | --- |
| Output files went to whatever folder a script was started from | `FileNotFoundError: all_matchups_projections.csv` when an IDE ran the scripts from different folders | Everything goes to `Python/output/` (a relative `NBA_OUTPUT_DIR` is inside `Python/`). A missing CSV gives a message that says what to run first |
| Seasons hardcoded to 2024-25 and 2025-26 | Projections built from last April's games. 2026-27 preseason games would have counted as real games | Seasons are worked out from today's date (`NBA_SEASONS` or `--seasons` to override). Regular Season, Play-In and Playoffs are fetched separately and tagged, so preseason never gets in and `IS_PLAYOFF` needs no dates. Old raw files without the tag still use the original date rules |
| `.env` was never read | "Access denied for user 'root'" even with a password in `.env` | `.env` in the repo folder or `Python/` is loaded automatically (python-dotenv) |
| Requirements need Python 3.12, README said 3.11 | `pip install` failure on 3.11 | README and requirements say 3.12+. On an older Python, importing the pipeline says so clearly |
| Older database without the Phase 0/1 migrations | "Unknown column 'model_version'" halfway through a load | Loads check the schema first and name the `migrate_*.sql` file to run |
| One slow stats.nba.com response failed the run | Timeout or connection errors | 60-second timeout and 3 attempts with a growing wait (`NBA_API_TIMEOUT`, `NBA_API_RETRIES`) |
| seaborn palette warnings in the charts | FutureWarning (to become an error) | `hue` set explicitly |

## Data pulling

- Game logs are downloaded **once per run** and reused for the model and the
  database. Before, `load_game_logs.py` downloaded them a second time.
- Raw logs are saved per season in `Python/output/raw/<season>.csv`.
  Finished seasons are read from there. Only the current season is
  downloaded again, or nothing with `--from-cache`.
- Projections skip players who haven't played within 30 days of the latest
  game (`NBA_ACTIVE_DAYS`), such as players who retired, were waived or are
  out injured.

## Scripts

| Before | Now |
| --- | --- |
| `model_training.py` → `load_matchup_projections.py` → `load_game_logs.py` → `player_aggregrates.py`, in order | `python Python/run_pipeline.py` does all of it |
| `nba_daily_stats.py` (preview only) | Removed |
| `db_connection.py` (leftover shim) | Removed |
| `load_game_logs.py`, `player_aggregrates.py` | Removed. Their steps are in `run_pipeline.py` |

`model_training.py` (CSV only, no database), `load_matchup_projections.py`
and `evaluate_model.py` remain. Charts are now off unless you pass `--charts`.

## Not changed

- Java dashboard: frozen, because the app is moving to Base44. It still
  reads `matchup_projections`. It ignores `.env` and always connects as
  `root` with an empty password, uses slates hardcoded for April 2026, joins
  last-5 stats by player name, and shows an empty page on SQL errors.
- Every-player-vs-every-team projections with neutral home/rest (Phase 2:
  real schedule).

## Tests

45 offline tests and 4 MySQL tests pass (`NBA_RUN_DB_TESTS=1`, run on
MariaDB). New tests cover season detection, game-type tagging, caching,
retries, the output folder, inactive players, the schema check and a full
`run_pipeline.py` run into the database.
