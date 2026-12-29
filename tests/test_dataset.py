import pandas as pd

from chess_insights.dataset import add_features, time_split


def make_df():
    return pd.DataFrame({
        "my_eval_before": [-300, 0, 250],
        "clock_before": [5.0, 20.0, 0.0],
        "time_spent": [2.5, 5.0, 1.0],
        "played_at": pd.to_datetime(["2023-01-01", "2023-06-01", "2024-01-01"], utc=True),
    })


def test_abs_eval_ignores_the_side():
    assert add_features(make_df())["abs_eval"].tolist() == [300, 0, 250]


def test_low_time_means_under_ten_seconds():
    assert add_features(make_df())["low_time"].tolist() == [1, 0, 1]


def test_time_ratio_never_divides_by_zero():
    ratios = add_features(make_df())["time_ratio"].tolist()
    assert ratios == [0.5, 0.25, 1.0]


def test_add_features_leaves_the_input_untouched():
    df = make_df()
    add_features(df)
    assert "abs_eval" not in df.columns


def test_time_split_puts_the_newest_games_in_test():
    df = pd.DataFrame({"played_at": pd.date_range("2023-01-01", periods=100, freq="D", tz="UTC")})
    train, test = time_split(df, 0.2)
    assert len(train) + len(test) == 100
    assert len(test) == 20
    assert train["played_at"].max() < test["played_at"].min()
