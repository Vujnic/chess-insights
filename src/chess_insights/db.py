import psycopg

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

def insert_games(games):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.executemany(INSERT_GAME, games)


def insert_moves(moves):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.executemany(INSERT_MOVE, moves)