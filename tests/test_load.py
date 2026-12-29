from chess_insights.load import parse_game

RAW = {
    "uuid": "abc",
    "url": "https://www.chess.com/game/live/1",
    "end_time": 1700000000,
    "time_class": "blitz",
    "time_control": "300",
    "rated": True,
    "white": {"username": "Me", "rating": 900, "result": "win"},
    "black": {"username": "Rival", "rating": 950, "result": "resigned"},
    "eco": "https://www.chess.com/openings/Italian-Game",
    "pgn": "1. e4 e5 1-0",
}


def test_picks_my_side_case_insensitively():
    game = parse_game(RAW, "me")
    assert game["my_color"] == "white"
    assert game["my_rating"] == 900
    assert game["opp_rating"] == 950
    assert game["my_result"] == "win"


def test_plays_black_when_not_white():
    game = parse_game(RAW, "rival")
    assert game["my_color"] == "black"
    assert game["my_result"] == "resigned"
    assert game["my_rating"] == 950


def test_end_time_is_a_utc_timestamp():
    game = parse_game(RAW, "me")
    assert game["played_at"].isoformat() == "2023-11-14T22:13:20+00:00"
