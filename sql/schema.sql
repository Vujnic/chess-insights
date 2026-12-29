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

CREATE TABLE IF NOT EXISTS evals (
    game_uuid TEXT NOT NULL,
    ply INTEGER NOT NULL,
    eval_cp INTEGER NOT NULL,
    depth INTEGER NOT NULL,
    best_uci TEXT,
    is_mate BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (game_uuid, ply),
    FOREIGN KEY (game_uuid, ply) REFERENCES moves(game_uuid, ply) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS board_features (
    game_uuid TEXT NOT NULL,
    ply INTEGER NOT NULL,
    material_diff INTEGER NOT NULL,
    total_material INTEGER NOT NULL,
    n_legal INTEGER NOT NULL,
    n_captures INTEGER NOT NULL,
    in_check BOOLEAN NOT NULL,
    opp_last_capture BOOLEAN NOT NULL,
    opp_last_check BOOLEAN NOT NULL,
    my_hanging INTEGER NOT NULL,
    my_threatened INTEGER NOT NULL,
    opp_hanging INTEGER NOT NULL,
    opp_threatened INTEGER NOT NULL,
    PRIMARY KEY (game_uuid, ply),
    FOREIGN KEY (game_uuid, ply) REFERENCES moves(game_uuid, ply) ON DELETE CASCADE
);
