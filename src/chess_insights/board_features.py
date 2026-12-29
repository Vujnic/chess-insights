"""Describes the position right before each of my moves with simple numbers (material, hanging pieces, ...)."""
import time

import chess

from chess_insights.db import (
    get_games_without_board_features,
    get_moves_with_owner,
    insert_board_features,
)

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}
KING_AS_ATTACKER = 100


def material(board, color):
    return sum(PIECE_VALUES[pt] * len(board.pieces(pt, color)) for pt in PIECE_VALUES)


def attacked_pieces(board, color):
    """Pieces of `color` that the opponent attacks.

    Returns (hanging, threatened):
      hanging    = attacked and not defended at all
      threatened = defended, but attacked by a cheaper piece (a bad trade for the owner)
    The king is ignored.
    """
    enemy = not color
    hanging = threatened = 0
    for square in board.pieces(chess.PAWN, color) | board.pieces(chess.KNIGHT, color) \
            | board.pieces(chess.BISHOP, color) | board.pieces(chess.ROOK, color) \
            | board.pieces(chess.QUEEN, color):
        attackers = board.attackers(enemy, square)
        if not attackers:
            continue
        if not board.attackers(color, square):
            hanging += 1
            continue
        cheapest = min(
            KING_AS_ATTACKER if board.piece_type_at(a) == chess.KING else PIECE_VALUES[board.piece_type_at(a)]
            for a in attackers
        )
        if cheapest < PIECE_VALUES[board.piece_type_at(square)]:
            threatened += 1
    return hanging, threatened


def position_features(board, opp_last_capture, opp_last_check):
    me = board.turn
    my_hanging, my_threatened = attacked_pieces(board, me)
    opp_hanging, opp_threatened = attacked_pieces(board, not me)
    legal = list(board.legal_moves)
    my_material = material(board, me)
    opp_material = material(board, not me)
    return {
        "material_diff": my_material - opp_material,
        "total_material": my_material + opp_material,
        "n_legal": len(legal),
        "n_captures": sum(board.is_capture(move) for move in legal),
        "in_check": board.is_check(),
        "opp_last_capture": opp_last_capture,
        "opp_last_check": opp_last_check,
        "my_hanging": my_hanging,
        "my_threatened": my_threatened,
        "opp_hanging": opp_hanging,
        "opp_threatened": opp_threatened,
    }


def game_features(game_uuid, moves):
    board = chess.Board()
    rows = []
    last_capture = last_check = False

    for ply, uci, is_mine in moves:
        move = chess.Move.from_uci(uci)
        if is_mine and ply >= 2:
            row = position_features(board, last_capture, last_check)
            row.update({"game_uuid": game_uuid, "ply": ply})
            rows.append(row)
        last_capture = board.is_capture(move)
        last_check = board.gives_check(move)
        board.push(move)

    return rows


def main():
    game_ids = get_games_without_board_features("blitz")
    total = len(game_ids)
    print(f"Games to process: {total}")
    start = time.time()

    for i, game_uuid in enumerate(game_ids, start=1):
        rows = game_features(game_uuid, get_moves_with_owner(game_uuid))
        insert_board_features(rows)
        if i % 200 == 0 or i == total:
            print(f"{i}/{total}  ({time.time() - start:.0f}s)")


if __name__ == "__main__":
    main()
