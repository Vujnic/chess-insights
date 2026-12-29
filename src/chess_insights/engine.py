import shutil

import chess
import chess.engine

STOCKFISH_PATH = shutil.which("stockfish") or "/opt/homebrew/bin/stockfish"

def analyze_game(engine, game_uuid, uci_moves, depth=12):
    board = chess.Board()
    rows = []

    for ply, uci in enumerate(uci_moves, start=1):
        board.push(chess.Move.from_uci(uci))
        info = engine.analyse(board, chess.engine.Limit(depth=depth))

        score = info["score"].white()
        eval_cp = score.score(mate_score=10000)
        is_mate = score.is_mate()
        pv = info.get("pv")
        best_uci = pv[0].uci() if pv else None

        rows.append({
            "game_uuid": game_uuid,
            "ply": ply,
            "eval_cp": eval_cp,
            "is_mate": is_mate,
            "depth": depth,
            "best_uci": best_uci,
        })

    return rows
