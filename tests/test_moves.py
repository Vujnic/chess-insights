from chess_insights.moves import parse_moves

PGN = """[Event "Test"]
[White "A"]
[Black "B"]
[Result "1-0"]

1. e4 {[%clk 0:05:00]} e5 {[%clk 0:04:59.5]} 2. Nf3 {[%clk 0:04:58]} 1-0
"""


def test_parses_every_move_in_order():
    moves = parse_moves("g1", PGN, "white")
    assert [m["ply"] for m in moves] == [1, 2, 3]
    assert [m["san"] for m in moves] == ["e4", "e5", "Nf3"]
    assert [m["uci"] for m in moves] == ["e2e4", "e7e5", "g1f3"]


def test_marks_which_moves_are_mine():
    white = parse_moves("g1", PGN, "white")
    black = parse_moves("g1", PGN, "black")
    assert [m["is_mine"] for m in white] == [True, False, True]
    assert [m["is_mine"] for m in black] == [False, True, False]


def test_reads_clock_in_seconds():
    moves = parse_moves("g1", PGN, "white")
    assert [m["clock_left"] for m in moves] == [300.0, 299.5, 298.0]
