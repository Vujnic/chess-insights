import sys
import time

import chess.engine

from chess_insights.db import get_unanalyzed_games, get_uci_moves, insert_evals
from chess_insights.engine import STOCKFISH_PATH, analyze_game

DEPTH = 12


def main(limit=None):
    game_ids = get_unanalyzed_games("blitz")
    if limit:
        game_ids = game_ids[:limit]

    total = len(game_ids)
    print(f"Za analizu: {total} partija")
    start = time.time()

    with chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH) as engine:
        engine.configure({"Threads": 4, "Hash": 256})

        for i, game_uuid in enumerate(game_ids, start=1):
            uci_moves = get_uci_moves(game_uuid)
            rows = analyze_game(engine, game_uuid, uci_moves, DEPTH)
            insert_evals(rows)

            elapsed = time.time() - start
            per_game = elapsed / i
            remaining = per_game * (total - i)
            print(f"{i}/{total}  {len(rows)} poteza  "
                  f"~{remaining / 60:.0f} min preostalo")


if __name__ == "__main__":
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else None
    main(limit)