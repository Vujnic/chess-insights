import chess
import chess.engine

STOCKFISH_PATH = "/opt/homebrew/bin/stockfish"

def evaluate(engine, board, depth=12):
    info = engine.analyse(board, chess.engine.Limit(depth=depth))
    return info["score"].white().score(mate_score=10000)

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

if __name__ == "__main__":
    with chess.engine.SimpleEngine.popen_uci(STOCKFISH_PATH) as engine:
        board = chess.Board()
        print(evaluate(engine, board))

        board.push_san("e4")
        board.push_san("e5")
        board.push_san("Nf3")
        print(evaluate(engine, board))

        mate_board = chess.Board()
        for san in ["f3", "e5", "g4", "Qh4#"]:
            mate_board.push_san(san)
        print(evaluate(engine, mate_board))

        rows = analyze_game(engine, "test", ["e2e4", "e7e5", "g1f3", "b8c6", "f1b5", "a7a6"])
        for row in rows:
            print(row)

        from chess_insights.load import RAW_DIR, load_month, parse_game
        from chess_insights.moves import parse_moves

        target = "bf5395bf-8aab-11ed-b5e4-78ac4409ff3c"
        for raw_game in load_month(RAW_DIR / "2023-01.json"):
            if raw_game["uuid"] == target:
                game = parse_game(raw_game, "vuja03")
                moves = parse_moves(game["uuid"], game["pgn"], game["my_color"])
                uci_moves = [move["uci"] for move in moves]

                rows = analyze_game(engine, game["uuid"], uci_moves)
                for row in rows:
                    print(row["ply"], row["eval_cp"], row["best_uci"])

                for i in range(1, len(rows)):
                    swing = abs(rows[i]["eval_cp"] - rows[i - 1]["eval_cp"])
                    if swing >= 150:
                        print("veliki skok na ply", rows[i]["ply"], ":", swing)