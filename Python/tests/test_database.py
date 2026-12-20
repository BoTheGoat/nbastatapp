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


def test_full_load_is_repeatable(conn, raw_gamelogs, features, tmp_path):
    from nba_pipeline import model_store
    from nba_pipeline.loaders import load_aggregates, load_game_logs, load_projections
    from nba_pipeline.model import train_models
    from nba_pipeline.projections import build_matchup_projections

    trained = train_models(features, verbose=False)
    versions = ["20260101-000000", "20260102-000000"]
    for version in versions:  # second run must update current rows, add history
        meta = model_store.save(trained, version, str(tmp_path))
        load_game_logs(conn, raw_gamelogs[raw_gamelogs["AVAILABLE_FLAG"] == 1])
        load_aggregates(conn)
        proj = build_matchup_projections(features, trained, model_version=version)
        load_projections(conn, proj, model_meta=meta)

    n_players = raw_gamelogs["PLAYER_ID"].nunique()
    assert _count(conn, "players") == n_players
    assert _count(conn, "player_aggregates") == n_players
    assert _count(conn, "player_game_logs") == (raw_gamelogs["AVAILABLE_FLAG"] == 1).sum()
    assert _count(conn, "matchup_projections") == len(proj)
    assert _count(conn, "model_runs") == 2
    assert _count(conn, "projection_history") == 2 * len(proj)
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT model_version FROM matchup_projections")
    assert cur.fetchall() == [(versions[-1],)]
    cur.close()


def test_unversioned_csv_still_loads(conn):
    from nba_pipeline.loaders import load_projections
    csv = pd.DataFrame({"PLAYER_NAME": ["A"], "TEAM_ABBREVIATION": ["BOS"], "OPPONENT": ["PHI"],
                        "PROJ_PTS": [20.0], "PROJ_REB": [5.0], "PROJ_AST": [4.0]})
    assert load_projections(conn, csv) == 1
    assert _count(conn, "projection_history") == 0


def test_schema_check_names_the_missing_migration(conn):
    from nba_pipeline.db import SchemaError, check_schema
    check_schema(conn)  # fresh schema.sql passes
    cur = conn.cursor()
    cur.execute("ALTER TABLE matchup_projections DROP COLUMN model_version")
    cur.close()
    with pytest.raises(SchemaError, match="migrate_002"):
        check_schema(conn)


def test_run_pipeline_end_to_end(conn, fake_nba_api, tmp_path, monkeypatch):
    import run_pipeline
    monkeypatch.setenv("NBA_OUTPUT_DIR", str(tmp_path))
    assert run_pipeline.main(["--no-eval"])
    proj = pd.read_csv(tmp_path / "all_matchups_projections.csv")
    assert _count(conn, "matchup_projections") == len(proj)
    assert _count(conn, "player_aggregates") > 0
    assert _count(conn, "projection_history") == len(proj)
    calls = len(fake_nba_api)
    assert run_pipeline.main(["--no-eval", "--from-cache"])  # second run: nothing downloaded
    assert len(fake_nba_api) == calls
