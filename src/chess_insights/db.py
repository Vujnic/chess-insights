import psycopg
from pathlib import Path

CONNECTION = "host=localhost port=5433 dbname=chess_insights user=chess password=chess"

INSERT_GAME = """
    INSERT INTO games (
        uuid, url, played_at, time_class, time_control, rated,
        my_color, my_rating, opp_rating, my_result, eco_url, pgn
    ) VALUES (
        %(uuid)s, %(url)s, %(played_at)s, %(time_class)s, %(time_control)s, %(rated)s,
        %(my_color)s, %(my_rating)s, %(opp_rating)s, %(my_result)s, %(eco_url)s, %(pgn)s
    )
    ON CONFLICT (uuid) DO NOTHING
"""

INSERT_MOVE = """
    INSERT INTO moves (
        game_uuid, ply, color, is_mine, san, uci, clock_left
    ) VALUES (
        %(game_uuid)s, %(ply)s, %(color)s, %(is_mine)s, %(san)s, %(uci)s, %(clock_left)s
    )
    ON CONFLICT (game_uuid, ply) DO NOTHING
"""

INSERT_EVAL = """
    INSERT INTO evals (game_uuid, ply, eval_cp, depth, best_uci, is_mate)
    VALUES (%(game_uuid)s, %(ply)s, %(eval_cp)s, %(depth)s, %(best_uci)s, %(is_mate)s)
    ON CONFLICT (game_uuid, ply) DO NOTHING
"""

# Blitz partije koje još nemaju nijednu ocenu (da skripta može da se nastavi posle prekida)
UNANALYZED_GAMES = """
    SELECT g.uuid
    FROM games g
    WHERE g.time_class = %s
      AND NOT EXISTS (SELECT 1 FROM evals e WHERE e.game_uuid = g.uuid)
    ORDER BY g.played_at
"""


def get_unanalyzed_games(time_class="blitz"):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.execute(UNANALYZED_GAMES, (time_class,))
            return [row[0] for row in cur.fetchall()]


def get_uci_moves(game_uuid):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT uci FROM moves WHERE game_uuid = %s ORDER BY ply", (game_uuid,))
            return [row[0] for row in cur.fetchall()]


def insert_evals(rows):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.executemany(INSERT_EVAL, rows)

def insert_games(games):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.executemany(INSERT_GAME, games)


def insert_moves(moves):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.executemany(INSERT_MOVE, moves)

def run_sql_file(path):
    sql = Path(path).read_text()
    with psycopg.connect(CONNECTION) as conn:
        conn.execute(sql)