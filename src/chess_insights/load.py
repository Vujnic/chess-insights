import json
from datetime import datetime, timezone
from pathlib import Path
from chess_insights.config import USERNAME
from chess_insights.db import insert_games, insert_moves
from chess_insights.moves import parse_moves

RAW_DIR = Path(__file__).resolve().parents[2] / "data" / "raw"

def load_month(path):
    return json.loads(path.read_text())


def parse_game(game, username):
    if game["white"]["username"].lower() == username.lower():
        color = "white"
    else:
        color = "black"

    opp_color = "black" if color == "white" else "white"
    me = game[color]
    opponent = game[opp_color]

    return {
        "uuid": game["uuid"],
        "url": game["url"],
        "played_at": datetime.fromtimestamp(game["end_time"], tz=timezone.utc),
        "time_class": game["time_class"],
        "time_control": game["time_control"],
        "rated": game["rated"],
        "my_color": color,
        "my_rating": me["rating"],
        "opp_rating": opponent["rating"],
        "my_result": me["result"],
        "eco_url": game.get("eco"),
        "pgn": game["pgn"],
    }


def main():
    total = 0
    skipped = 0
    parsed_games = []
    errors = []
    all_moves = []

    for path in sorted(RAW_DIR.glob("*.json")):
        for game in load_month(path):
            total += 1

            if game["rules"] != "chess":
                skipped += 1
                continue

            try:
                game_row = parse_game(game, USERNAME)
                game_moves = parse_moves(game["uuid"], game["pgn"], game_row["my_color"])
                parsed_games.append(game_row)
                all_moves.extend(game_moves)
            except Exception as error:
                errors.append((game.get("uuid"), repr(error)))

    print(f"Total: {total}")
    print(f"Skipped (variants): {skipped}")
    print(f"Successfully parsed: {len(parsed_games)}")
    print(f"Errors: {len(errors)}")
    for uuid, error in errors:
        print(uuid, error)
    insert_games(parsed_games)
    insert_moves(all_moves)


if __name__ == "__main__":
    main()