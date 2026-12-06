"""Integration test against a real MySQL/MariaDB server.

Skipped unless NBA_RUN_DB_TESTS=1. Uses NBA_DB_* settings to connect and
works in a separate database, prediction_modeldb_test, which it drops and
recreates. It never touches prediction_modeldb.
"""
import os

import pandas as pd
import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("NBA_RUN_DB_TESTS") != "1", reason="set NBA_RUN_DB_TESTS=1 to run")

TEST_DB = "prediction_modeldb_test"
SCHEMA = os.path.join(os.path.dirname(__file__), "..", "..", "database", "schema.sql")


@pytest.fixture
def conn(monkeypatch):
    import mysql.connector
    from nba_pipeline.config import db_config
    cfg = db_config()
    admin = mysql.connector.connect(host=cfg.host, port=cfg.port, user=cfg.user, password=cfg.password)
    sql = open(SCHEMA).read().replace("prediction_modeldb", TEST_DB)
    cur = admin.cursor()
    no_comments = "\n".join(l for l in sql.splitlines() if not l.strip().startswith("--"))
    for stmt in no_comments.split(";"):
        if stmt.strip():
            cur.execute(stmt)
    admin.commit()
    admin.close()

    monkeypatch.setenv("NBA_DB_NAME", TEST_DB)
    from nba_pipeline.db import get_connection
    c = get_connection()
    yield c
    c.close()


def _count(conn, table):
    cur = conn.cursor()
    cur.execute(f"SELECT COUNT(*) FROM {table}")
    (n,) = cur.fetchone()
    cur.close()
    return n


def test_full_load_is_repeatable(conn, raw_gamelogs, features):
    from nba_pipeline.loaders import load_aggregates, load_game_logs, load_projections
    from nba_pipeline.model import train_models
    from nba_pipeline.projections import build_matchup_projections

    for _ in range(2):  # second pass must update, not duplicate
        load_game_logs(conn, raw_gamelogs[raw_gamelogs["AVAILABLE_FLAG"] == 1])
        load_aggregates(conn)
        proj = build_matchup_projections(features, train_models(features))
        load_projections(conn, proj)

    n_players = raw_gamelogs["PLAYER_ID"].nunique()
    assert _count(conn, "players") == n_players
    assert _count(conn, "player_aggregates") == n_players
    assert _count(conn, "player_game_logs") == (raw_gamelogs["AVAILABLE_FLAG"] == 1).sum()
    assert _count(conn, "matchup_projections") == len(proj)
