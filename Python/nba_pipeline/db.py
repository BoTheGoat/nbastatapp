"""One place to open MySQL connections and run batched writes."""
import logging

import mysql.connector
from mysql.connector import Error

from .config import db_config

log = logging.getLogger(__name__)


def get_connection():
    """Open a connection using the environment settings.

    Returns None (and logs the error) if the connection fails, matching the
    behavior of the original db_connection.get_connection().
    """
    cfg = db_config()
    try:
        return mysql.connector.connect(
            host=cfg.host,
            port=cfg.port,
            user=cfg.user,
            password=cfg.password,
            database=cfg.database,
        )
    except Error as e:
        log.error("Database connection failed: %s", e)
        return None


def executemany_in_batches(conn, sql, rows, batch_size=1000):
    """Run one statement for many rows, committing every batch.

    Returns the number of rows sent. Rolls back the current batch and
    re-raises on error, so a failure is never silent.
    """
    cursor = conn.cursor()
    sent = 0
    try:
        for i in range(0, len(rows), batch_size):
            batch = rows[i:i + batch_size]
            cursor.executemany(sql, batch)
            conn.commit()
            sent += len(batch)
    except Error:
        conn.rollback()
        raise
    finally:
        cursor.close()
    return sent


def to_db_rows(df):
    """Turn a DataFrame into a list of tuples with NaN/NaT replaced by None
    and numpy scalars replaced by plain Python values."""
    clean = df.astype(object).where(df.notna(), None)
    return [tuple(r) for r in clean.itertuples(index=False, name=None)]


class SchemaError(RuntimeError):
    pass


# What the loaders need, and the file that adds it to an older database.
_REQUIRED = [
    ("players", None, "database/schema.sql"),
    ("player_game_logs", None, "database/schema.sql"),
    ("player_aggregates", None, "database/schema.sql"),
    ("matchup_projections", None, "database/schema.sql"),
    ("matchup_projections", "uq_matchup_projection", "database/migrate_001_unique_projections.sql"),
    ("matchup_projections", "model_version", "database/migrate_002_model_runs.sql"),
    ("model_runs", None, "database/migrate_002_model_runs.sql"),
    ("projection_history", None, "database/migrate_002_model_runs.sql"),
]


def check_schema(conn):
    """Raise SchemaError naming the SQL files to run when the database is
    missing a table, column or unique key that the loaders write to.

    Without this, an older database fails halfway through a load with
    errors like "Unknown column 'model_version'"."""
    cur = conn.cursor()
    try:
        cur.execute("SELECT DATABASE()")
        (schema,) = cur.fetchone()
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = %s", (schema,))
        tables = {r[0].lower() for r in cur.fetchall()}
        cur.execute("SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = %s", (schema,))
        names = {(t.lower(), c.lower()) for t, c in cur.fetchall()}
        cur.execute("SELECT table_name, index_name FROM information_schema.statistics WHERE table_schema = %s", (schema,))
        names |= {(t.lower(), i.lower()) for t, i in cur.fetchall()}
    finally:
        cur.close()
    missing = []
    for table, name, fix in _REQUIRED:
        ok = table in tables if name is None else (table, name.lower()) in names
        if not ok:
            missing.append((f"{table}.{name}" if name else table, fix))
    if missing:
        fixes = []
        for _, f in missing:
            if f not in fixes:
                fixes.append(f)
        what = ", ".join(m for m, _ in missing)
        raise SchemaError(
            f"Database '{schema}' is missing {what}. Run, in order: {', '.join(fixes)} "
            "(schema.sql deletes and recreates the database; the migrate files keep your data).")
