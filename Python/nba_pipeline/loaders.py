"""Load data into MySQL: players, game logs, aggregates and projections."""
import json
import logging

import pandas as pd

from .db import executemany_in_batches, to_db_rows

log = logging.getLogger(__name__)

# ---------------------------------------------------------------- players

UPSERT_PLAYERS_SQL = """
INSERT INTO players (player_id, player_name, team_abbreviation)
VALUES (%s, %s, %s)
ON DUPLICATE KEY UPDATE
    player_name = VALUES(player_name),
    team_abbreviation = VALUES(team_abbreviation)
"""


def players_from_gamelogs(df):
    """One row per player with their name and most recent team.

    Expects nba_api column names (PLAYER_ID, PLAYER_NAME, TEAM_ABBREVIATION,
    GAME_DATE)."""
    latest = (
        df.assign(_date=pd.to_datetime(df["GAME_DATE"]))
          .sort_values("_date")
          .groupby("PLAYER_ID", as_index=False)
          .tail(1)
    )
    return latest[["PLAYER_ID", "PLAYER_NAME", "TEAM_ABBREVIATION"]].sort_values("PLAYER_ID")


def upsert_players(conn, df):
    """Fill the players table, which game logs and aggregates depend on."""
    return executemany_in_batches(conn, UPSERT_PLAYERS_SQL, to_db_rows(players_from_gamelogs(df)))

# ---------------------------------------------------------------- game logs

GAME_LOG_COLUMNS = [
    "PLAYER_ID", "PLAYER_NAME", "TEAM_ID", "TEAM_ABBREVIATION", "GAME_ID",
    "GAME_DATE", "MATCHUP", "WL", "MIN", "PTS", "REB", "AST", "STL", "BLK", "TOV",
    "FGM", "FGA", "FG3M", "FG3A", "FTM", "FTA", "OREB", "DREB", "PF", "PLUS_MINUS",
    "SEASON_QUERIED",
]
_DB_COLS = [c.lower() for c in GAME_LOG_COLUMNS]
_UPDATABLE = [c for c in _DB_COLS if c not in ("player_id", "game_id")]

INSERT_GAME_LOGS_SQL = (
    "INSERT INTO player_game_logs (" + ", ".join(f"`{c}`" for c in _DB_COLS) + ") "
    "VALUES (" + ", ".join(["%s"] * len(_DB_COLS)) + ") "
    "ON DUPLICATE KEY UPDATE " + ", ".join(f"`{c}` = VALUES(`{c}`)" for c in _UPDATABLE)
)


def prepare_game_logs(df):
    out = df.copy()
    if "SEASON_QUERIED" not in out.columns:
        out["SEASON_QUERIED"] = out.get("SEASON_YEAR")
    out["GAME_DATE"] = pd.to_datetime(out["GAME_DATE"]).dt.date
    return out[GAME_LOG_COLUMNS]


def load_game_logs(conn, df):
    """Upsert players, then game logs. Returns the number of log rows sent."""
    upsert_players(conn, df)
    return executemany_in_batches(conn, INSERT_GAME_LOGS_SQL, to_db_rows(prepare_game_logs(df)))

# ---------------------------------------------------------------- aggregates

AGGREGATE_COLUMNS = [
    "player_id", "player_name", "slate_date", "last_5_fp", "season_fp",
    "last_5_minutes", "last_10_minutes", "last_5_points", "last_10_points",
    "last_5_rebounds", "last_10_rebounds", "last_5_assists", "last_10_assists",
]

UPSERT_AGGREGATES_SQL = (
    "INSERT INTO player_aggregates (" + ", ".join(AGGREGATE_COLUMNS) + ", updated_at) "
    "VALUES (" + ", ".join(["%s"] * (len(AGGREGATE_COLUMNS) + 1)) + ") "
    "ON DUPLICATE KEY UPDATE "
    + ", ".join(f"{c} = VALUES({c})" for c in AGGREGATE_COLUMNS if c != "player_id")
    + ", updated_at = VALUES(updated_at)"
)


def compute_aggregates(df):
    """Rolling recent-form averages from player_game_logs rows (lowercase
    DB column names). Returns one row per player: their most recent game.

    Same math as the original player_aggregrates.py. The original computed a
    row for every game and let UNIQUE(player_id) keep the last one written;
    this keeps that same last row on purpose and writes it once.
    """
    df = df.copy()
    df["game_date"] = pd.to_datetime(df["game_date"])
    df = df.sort_values(by=["player_id", "game_date"])
    g = df.groupby("player_id")

    def roll(col, n):
        return g[col].transform(lambda x: x.shift(1).rolling(n).mean())

    df["last_5_points"] = roll("pts", 5)
    df["last_10_points"] = roll("pts", 10)
    df["last_5_rebounds"] = roll("reb", 5)
    df["last_10_rebounds"] = roll("reb", 10)
    df["last_5_assists"] = roll("ast", 5)
    df["last_10_assists"] = roll("ast", 10)
    df["last_5_minutes"] = roll("min", 5)
    df["last_10_minutes"] = roll("min", 10)

    df["fp"] = df["pts"] * 1 + df["reb"] * 1.2 + df["ast"] * 1.5
    g = df.groupby("player_id")
    df["last_5_fp"] = g["fp"].transform(lambda x: x.shift(1).rolling(5).mean())
    df["season_fp"] = g["fp"].transform(lambda x: x.shift(1).expanding().mean())

    df["slate_date"] = df["game_date"].dt.date
    df = df.dropna(subset=["slate_date"])
    latest = df.groupby("player_id").tail(1)
    return latest[AGGREGATE_COLUMNS].reset_index(drop=True)


def load_aggregates(conn):
    df = pd.read_sql("SELECT * FROM player_game_logs", conn)
    if df.empty:
        log.warning("player_game_logs is empty; nothing to aggregate")
        return 0
    agg = compute_aggregates(df)
    agg["updated_at"] = pd.Timestamp.now().to_pydatetime()
    return executemany_in_batches(conn, UPSERT_AGGREGATES_SQL, to_db_rows(agg))

# ---------------------------------------------------------------- projections



PROJECTION_RENAMES = {
    "player_n": "player_name",
    "team_ab": "team_abbreviation",
    "opponen": "opponent",
    "proj_pts": "pred_points",
    "proj_reb": "pred_rebounds",
    "proj_ast": "pred_assists",
}
PROJECTION_COLUMNS = [
    "player_name", "team_abbreviation", "opponent",
    "pred_points", "pred_rebounds", "pred_assists", "pred_pra",
]
OPTIONAL_COLUMNS = ["model_version", "player_id", "last_game_date"]

_CURRENT_COLS = PROJECTION_COLUMNS + ["model_version"]
UPSERT_PROJECTIONS_SQL = (
    "INSERT INTO matchup_projections (" + ", ".join(_CURRENT_COLS) + ") "
    "VALUES (" + ", ".join(["%s"] * len(_CURRENT_COLS)) + ") "
    "ON DUPLICATE KEY UPDATE "
    "pred_points = VALUES(pred_points), pred_rebounds = VALUES(pred_rebounds), "
    "pred_assists = VALUES(pred_assists), pred_pra = VALUES(pred_pra), "
    "model_version = VALUES(model_version)"
)

_HISTORY_COLS = ["model_version", "player_id", "player_name", "team_abbreviation", "opponent",
                 "last_game_date", "pred_points", "pred_rebounds", "pred_assists", "pred_pra"]
INSERT_HISTORY_SQL = (
    "INSERT INTO projection_history (" + ", ".join(_HISTORY_COLS) + ") "
    "VALUES (" + ", ".join(["%s"] * len(_HISTORY_COLS)) + ") "
    "ON DUPLICATE KEY UPDATE pred_points = VALUES(pred_points), "
    "pred_rebounds = VALUES(pred_rebounds), pred_assists = VALUES(pred_assists), "
    "pred_pra = VALUES(pred_pra)"
)

UPSERT_MODEL_RUN_SQL = (
    "INSERT INTO model_runs (model_version, trained_at, train_rows, train_start, train_end, "
    "features, evaluation) VALUES (%s, %s, %s, %s, %s, %s, %s) "
    "ON DUPLICATE KEY UPDATE evaluation = VALUES(evaluation)"
)


def prepare_projections(df):
    """Clean the model's projection CSV and add PRA. Same rules as the
    original load_matchup_projections.py; keeps model_version, player_id and
    last_game_date when the CSV has them."""
    df = df.copy()
    df.columns = df.columns.str.strip().str.lower()
    df = df.rename(columns=PROJECTION_RENAMES)
    for c in ("player_name", "team_abbreviation", "opponent"):
        df[c] = df[c].str.strip()
    for c in ("pred_points", "pred_rebounds", "pred_assists"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=PROJECTION_COLUMNS[:6])
    df["pred_pra"] = df["pred_points"] + df["pred_rebounds"] + df["pred_assists"]
    for c in ("pred_points", "pred_rebounds", "pred_assists", "pred_pra"):
        df[c] = df[c].round(2)
    for c in OPTIONAL_COLUMNS:
        if c not in df.columns:
            df[c] = None
    return df[PROJECTION_COLUMNS + OPTIONAL_COLUMNS].reset_index(drop=True)


def load_model_run(conn, meta):
    """Record a trained model (metadata dict from model_store.save)."""
    row = (
        meta["model_version"], meta["trained_at"].replace("T", " ")[:19], meta.get("train_rows"),
        meta.get("train_start") or None, meta.get("train_end") or None,
        json.dumps(meta.get("features")), json.dumps(meta.get("evaluation"), default=str),
    )
    return executemany_in_batches(conn, UPSERT_MODEL_RUN_SQL, [row])


def load_projections(conn, df, model_meta=None):
    """Write the latest projections to matchup_projections and, when the
    model version is known, every row to projection_history too."""
    prepared = prepare_projections(df)
    if model_meta is not None:
        load_model_run(conn, model_meta)
        prepared["model_version"] = model_meta["model_version"]
    n = executemany_in_batches(conn, UPSERT_PROJECTIONS_SQL, to_db_rows(prepared[_CURRENT_COLS]))
    if prepared["model_version"].notna().all():
        executemany_in_batches(conn, INSERT_HISTORY_SQL, to_db_rows(prepared[_HISTORY_COLS]))
    return n
