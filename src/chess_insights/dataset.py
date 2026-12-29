import pandas as pd
import psycopg

from chess_insights.db import CONNECTION

FEATURES = [
    "ply",
    "is_white",
    "my_eval_before",
    "rating_diff",
    "clock_before",
    "time_spent",
    "prev_loss",
]
TARGET = "is_blunder"

FEATURES_EXT = FEATURES + ["abs_eval", "low_time", "time_ratio"]

BOARD_FEATURES = [
    "material_diff",
    "total_material",
    "n_legal",
    "n_captures",
    "in_check",
    "opp_last_capture",
    "opp_last_check",
    "my_hanging",
    "my_threatened",
    "opp_hanging",
    "opp_threatened",
]

FEATURES_ALL = FEATURES_EXT + BOARD_FEATURES

# What a player could know DURING a game: no Stockfish evaluation, no engine-based loss
FEATURES_NO_ENGINE = [
    "ply",
    "is_white",
    "rating_diff",
    "clock_before",
    "time_spent",
    "low_time",
    "time_ratio",
] + BOARD_FEATURES

def add_features(df):
    df = df.copy()
    df["abs_eval"] = df["my_eval_before"].abs()
    df["low_time"] = (df["clock_before"] < 10).astype(int)
    df["time_ratio"] = df["time_spent"] / df["clock_before"].clip(lower=1)
    return df

def load_features(view="move_features"):
    with psycopg.connect(CONNECTION) as conn:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM {view}")
            columns = [col.name for col in cur.description]
            rows = cur.fetchall()
        return pd.DataFrame(rows, columns=columns)

def load_features_board():
    return load_features("move_features_board")


def time_split(df, test_fraction=0.2):
    cutoff = df["played_at"].quantile(1 - test_fraction)
    train = df[df["played_at"] <= cutoff]
    test = df[df["played_at"] > cutoff]
    return train, test

if __name__ == "__main__":
    df = load_features()
    print("Total moves:", len(df))
    print("Missing values per column:")
    print(df[FEATURES + [TARGET]].isna().sum())

    train, test = time_split(df)
    print()
    print(f"Train: {len(train)} moves, from {train['played_at'].min()} to {train['played_at'].max()}")
    print(f"Test:  {len(test)} moves, from {test['played_at'].min()} to {test['played_at'].max()}")
    print()
    print("Blunder share, train:", round(train[TARGET].mean() * 100, 2), "%")
    print("Blunder share, test: ", round(test[TARGET].mean() * 100, 2), "%")
