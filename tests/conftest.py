import psycopg
import pytest

from chess_insights.db import CONNECTION


@pytest.fixture
def db():
    """A connection whose changes are rolled back after the test; skips if the database is not ready."""
    conn = None
    try:
        conn = psycopg.connect(CONNECTION)
        conn.execute("SELECT 1 FROM move_features LIMIT 0")
    except (psycopg.OperationalError, psycopg.errors.UndefinedTable):
        if conn is not None:
            conn.close()
        pytest.skip("database with views not available (run: pipeline --only schema,views)")
    try:
        yield conn
    finally:
        conn.rollback()
        conn.close()
