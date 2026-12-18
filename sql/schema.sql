--DROP TABLE IF EXISTS games;
CREATE TABLE IF NOT EXISTS games (
    uuid TEXT PRIMARY KEY,
    url TEXT NOT NULL,
    played_at TIMESTAMPTZ NOT NULL,
    time_class TEXT NOT NULL,
    time_control TEXT NOT NULL,
    rated BOOLEAN NOT NULL,
    my_color TEXT NOT NULL,
    my_rating INTEGER NOT NULL,
    opp_rating INTEGER NOT NULL,
    my_result TEXT NOT NULL,
    eco_url TEXT,
    pgn TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS moves (
    game_uuid TEXT NOT NULL REFERENCES games(uuid) ON DELETE CASCADE,
    ply INTEGER NOT NULL,
    color TEXT NOT NULL,
    is_mine BOOLEAN NOT NULL,
    san TEXT NOT NULL,
    uci TEXT NOT NULL,
    clock_left REAL,
    PRIMARY KEY (game_uuid, ply)
);