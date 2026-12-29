import os
from pathlib import Path

import psycopg

CONNECTION = os.environ.get(
    "CHESS_INSIGHTS_DSN",
    "host=localhost port=5433 dbname=chess_insights user=chess password=chess",
)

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

UNANALYZED_GAMES = """
    SELECT g.uuid
    FROM games g
    WHERE g.time_class = %s
      AND NOT EXISTS (SELECT 1 FROM evals e WHERE e.game_uuid = g.uuid)
    ORDER BY g.played_at
"""


INSERT_BOARD_FEATURES = """
    INSERT INTO board_features (
        game_uuid, ply, material_diff, total_material, n_legal, n_captures, in_check,
        opp_last_capture, opp_last_check, my_hanging, my_threatened, opp_hanging, opp_threatened
    ) VALUES (
        %(game_uuid)s, %(ply)s, %(material_diff)s, %(total_material)s, %(n_legal)s, %(n_captures)s,
        %(in_check)s, %(opp_last_capture)s, %(opp_last_check)s, %(my_hanging)s, %(my_threatened)s,
        %(opp_hanging)s, %(opp_threatened)s
    )
    ON CONFLICT (game_uuid, ply) DO NOTHING
"""

GAMES_WITHOUT_BOARD_FEATURES = """
    SELECT g.uuid
    FROM games g
    WHERE g.time_class = %s
      AND NOT EXISTS (SELECT 1 FROM board_features b WHERE b.game_uuid = g.uuid)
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


def get_games_without_board_features(time_class="blitz"):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.execute(GAMES_WITHOUT_BOARD_FEATURES, (time_class,))
            return [row[0] for row in cur.fetchall()]


def get_moves_with_owner(game_uuid):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT ply, uci, is_mine FROM moves WHERE game_uuid = %s ORDER BY ply", (game_uuid,))
            return cur.fetchall()


def insert_board_features(rows):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.executemany(INSERT_BOARD_FEATURES, rows)
