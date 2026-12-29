import chess

from chess_insights.board_features import (
    attacked_pieces,
    game_features,
    material,
    position_features,
)


def test_starting_material_is_equal():
    board = chess.Board()
    assert material(board, chess.WHITE) == 39
    assert material(board, chess.WHITE) == material(board, chess.BLACK)


def test_nothing_hangs_in_the_starting_position():
    assert attacked_pieces(chess.Board(), chess.WHITE) == (0, 0)
    assert attacked_pieces(chess.Board(), chess.BLACK) == (0, 0)


def test_undefended_attacked_piece_is_hanging():
    board = chess.Board("4k3/8/8/3p4/4R3/8/8/K7 w - - 0 1")
    assert attacked_pieces(board, chess.WHITE) == (1, 0)


def test_defended_piece_attacked_by_cheaper_piece_is_threatened():
    board = chess.Board("4k3/8/8/3p4/4R3/8/8/K3R3 w - - 0 1")
    assert attacked_pieces(board, chess.WHITE) == (0, 1)


def test_defended_piece_attacked_by_equal_piece_is_safe():
    board = chess.Board("4k3/8/8/4r3/4R3/8/8/K3R3 w - - 0 1")
    assert attacked_pieces(board, chess.WHITE) == (0, 0)


def test_hanging_pieces_in_the_scholars_mate_position():
    board = chess.Board()
    for uci in ["e2e4", "e7e5", "d1h5", "b8c6", "f1c4", "g8f6"]:
        board.push_uci(uci)
    features = position_features(board, opp_last_capture=False, opp_last_check=False)
    assert features["my_hanging"] == 2
    assert features["material_diff"] == 0
    assert features["n_legal"] == 43
    assert features["in_check"] is False


def test_features_are_written_from_the_side_to_moves_view():
    board = chess.Board("4k3/8/8/8/8/8/PP6/4K3 w - - 0 1")
    assert position_features(board, False, False)["material_diff"] == 2
    board = chess.Board("4k3/8/8/8/8/8/PP6/4K3 b - - 0 1")
    assert position_features(board, False, False)["material_diff"] == -2


def test_game_features_only_cover_my_moves_from_ply_two():
    moves = [(1, "e2e4", True), (2, "e7e5", False), (3, "g1f3", True), (4, "b8c6", False)]
    rows = game_features("g1", moves)
    assert [r["ply"] for r in rows] == [3]
    black = [(1, "e2e4", False), (2, "e7e5", True), (3, "g1f3", False), (4, "b8c6", True)]
    assert [r["ply"] for r in game_features("g1", black)] == [2, 4]


def test_remembers_the_opponents_last_move():
    moves = [(1, "e2e4", False), (2, "d7d5", True), (3, "e4d5", False), (4, "d8d5", True)]
    rows = game_features("g1", moves)
    assert rows[0]["opp_last_capture"] is False
    assert rows[1]["opp_last_capture"] is True
