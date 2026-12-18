import io
import chess.pgn


def parse_moves(game_uuid, pgn, my_color):
    game = chess.pgn.read_game(io.StringIO(pgn))
    board = game.board()
    moves = []
    ply = 1

    for node in game.mainline():
        move = node.move
        san = board.san(move)
        uci = move.uci()
        clock = node.clock()
        color = "white" if board.turn else "black"
        board.push(move)
        moves.append({
            "game_uuid": game_uuid,
            "ply": ply,
            "color": color,
            "is_mine": color == my_color,
            "san": san,
            "uci": uci,
            "clock_left": clock,
        })
        ply += 1

    return moves


if __name__ == "__main__":
    from chess_insights.load import RAW_DIR, load_month, parse_game
    sample_pgn = """[Event "Casual Game"]
[Site "Online"]
[Date "2026.12.18"]
[Round "-"]
[White "Player A"]
[Black "Player B"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 3. Bb5 a6 1-0
"""
    for move in parse_moves("test", sample_pgn, "white"):
        print(move)

    print("-" * 40)

    target = "bf5395bf-8aab-11ed-b5e4-78ac4409ff3c"
    for raw_game in load_month(RAW_DIR / "2023-01.json"):
        if raw_game["uuid"] == target:
            game = parse_game(raw_game, "vuja03")
            moves = parse_moves(game["uuid"], game["pgn"], game["my_color"])
            print(len(moves))
            print(moves[0])
            print(moves[-1])