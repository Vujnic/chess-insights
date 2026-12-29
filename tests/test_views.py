"""Checks the SQL views on a tiny made-up game (rolled back afterwards)."""
import pytest

GAME = "test-game"


@pytest.fixture
def tiny_game(db):
    db.execute(
        """
        INSERT INTO games (uuid, url, played_at, time_class, time_control, rated,
                           my_color, my_rating, opp_rating, my_result, pgn)
        VALUES (%s, 'u', '2024-01-01T12:00:00Z', 'blitz', '300', true,
                'white', 900, 950, 'win', '')
        """,
        (GAME,),
    )
    moves = [(1, "white", True, "e4", "e2e4", 295.0),
             (2, "black", False, "e5", "e7e5", 295.0),
             (3, "white", True, "Nf3", "g1f3", 290.0),
             (4, "black", False, "Nc6", "b8c6", 290.0),
             (5, "white", True, "Qh5", "d1h5", 285.0)]
    for ply, color, mine, san, uci, clock in moves:
        db.execute(
            "INSERT INTO moves VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (GAME, ply, color, mine, san, uci, clock),
        )
    evals = {1: 30, 2: 30, 3: -500, 4: -500, 5: -520}
    for ply, cp in evals.items():
        db.execute(
            "INSERT INTO evals (game_uuid, ply, eval_cp, depth, best_uci, is_mate) "
            "VALUES (%s, %s, %s, 12, NULL, false)",
            (GAME, ply, cp),
        )
    return db


def test_first_move_has_no_loss(tiny_game):
    rows = tiny_game.execute("SELECT ply FROM move_loss WHERE game_uuid = %s ORDER BY ply", (GAME,)).fetchall()
    assert [r[0] for r in rows] == [2, 3, 4, 5]


def test_loss_is_measured_from_the_movers_side(tiny_game):
    loss = dict(tiny_game.execute(
        "SELECT ply, loss_cp FROM move_loss WHERE game_uuid = %s", (GAME,)).fetchall())
    assert loss[3] == 530
    assert loss[2] == 0
    assert loss[4] == 0


def test_loss_in_win_chance_points(tiny_game):
    loss_wp = dict(tiny_game.execute(
        "SELECT ply, loss_wp FROM move_loss_wp WHERE game_uuid = %s", (GAME,)).fetchall())
    assert 38 < float(loss_wp[3]) < 40
    assert float(loss_wp[5]) < 2


def test_blunder_label_and_features(tiny_game):
    rows = tiny_game.execute(
        "SELECT ply, is_white, my_eval_before, rating_diff, clock_before, time_spent, prev_loss, is_blunder "
        "FROM move_features WHERE game_uuid = %s ORDER BY ply", (GAME,)).fetchall()
    assert [r[0] for r in rows] == [3, 5]
    ply3, ply5 = rows
    assert ply3[1] is True
    assert ply3[2] == 30
    assert ply3[3] == -50
    assert float(ply3[4]) == 300
    assert float(ply3[5]) == 10
    assert ply3[7] is True
    assert float(ply5[4]) == 290
    assert float(ply5[5]) == 5
    assert ply5[6] == 530
    assert ply5[7] is False
