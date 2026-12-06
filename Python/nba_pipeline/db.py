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
