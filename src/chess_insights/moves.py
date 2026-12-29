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
