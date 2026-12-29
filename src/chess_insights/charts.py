from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from chess_insights.dataset import (
    FEATURES,
    FEATURES_ALL,
    FEATURES_EXT,
    FEATURES_NO_ENGINE,
    TARGET,
    add_features,
    load_features_board,
    time_split,
)
from chess_insights.train import fit_gradient_boosting

FIGURES_DIR = Path(__file__).resolve().parents[2] / "reports" / "figures"

BLUE = "#257de0"
ORANGE = "#f47230"
GRAY = "#b4b4b4"
INK = "#191919"
INK_SOFT = "#666666"

plt.rcParams.update({
    "font.size": 11,
    "axes.edgecolor": GRAY,
    "axes.labelcolor": INK_SOFT,
    "xtick.color": INK_SOFT,
    "ytick.color": INK_SOFT,
    "text.color": INK,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})


def blunder_rate(df, labels, bucket):
    rates = df.groupby(bucket, observed=False)[TARGET].mean() * 100
    counts = df.groupby(bucket, observed=False).size()
    return [(label, rates.get(label, np.nan), counts.get(label, 0)) for label in labels]


def bucket_clock(df):
    labels = ["under 10 s", "10 to 30 s", "over 30 s"]
    return pd.cut(df["clock_before"], [-np.inf, 10, 30, np.inf], labels=labels, right=False), labels


def bucket_position(df):
    labels = ["clearly\nworse", "slightly\nworse", "equal", "slightly\nbetter", "clearly\nbetter"]
    e = df["my_eval_before"]
    values = np.select(
        [e < -200, e < -50, e <= 50, e <= 200],
        labels[:4],
        default=labels[4],
    )
    return pd.Series(pd.Categorical(values, categories=labels), index=df.index), labels


def bucket_phase(df):
    labels = ["opening\n(moves 1-10)", "middlegame\n(moves 11-30)", "endgame\n(move 31+)"]
    return pd.cut(df["ply"], [0, 21, 61, np.inf], labels=labels, right=False), labels


def plot_blunder_rates(df):
    overall = df[TARGET].mean() * 100
    panels = [
        ("By clock left before the move", *bucket_clock(df)),
        ("By position type (Stockfish)", *bucket_position(df)),
        ("By game phase", *bucket_phase(df)),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
    for ax, (title, bucket, labels) in zip(axes, panels):
        rows = blunder_rate(df, labels, bucket)
        names = [r[0] for r in rows]
        values = [r[1] for r in rows]
        colors = [GRAY if name == "clearly\nworse" else BLUE for name in names]
        bars = ax.bar(names, values, color=colors, width=0.62)
        for bar, value in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2, value + 0.25, f"{value:.1f}%",
                    ha="center", va="bottom", fontsize=10,
                    bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
        ax.axhline(overall, color=INK_SOFT, linestyle="--", linewidth=1)
        ax.set_title(title, loc="left", fontsize=11.5, color=INK)
        ax.tick_params(axis="x", labelsize=9.5)
    axes[0].set_ylabel("Blunders, % of my moves")
    axes[2].text(2.45, overall + 0.3, f"all moves {overall:.1f}%", ha="right", fontsize=9.5, color=INK_SOFT)
    top = max(bar.get_height() for ax in axes for bar in ax.patches)
    axes[0].set_ylim(0, top * 1.22)
    fig.suptitle("When do my blunders happen?", x=0.01, ha="left", fontsize=14)
    fig.text(0.01, 0.01, "Gray bar: when already clearly worse there is little winning chance left, "
             "so a 20-point drop is rarely possible.", fontsize=9.5, color=INK_SOFT)
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    return fig


def fit_models(train, test):
    y_train = train[TARGET].astype(int)
    scores = {}

    def linear(columns):
        return make_pipeline(
            StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000)
        ).fit(train[columns].astype(float), y_train)

    scores["Logistic regression"] = linear(FEATURES).predict_proba(test[FEATURES].astype(float))[:, 1]
    scores["+ new features"] = linear(FEATURES_EXT).predict_proba(test[FEATURES_EXT].astype(float))[:, 1]
    for name, columns in [
        ("Gradient boosting", FEATURES_EXT),
        ("+ board position", FEATURES_ALL),
        ("No Stockfish\n(clock + board only)", FEATURES_NO_ENGINE),
    ]:
        model = fit_gradient_boosting(train[columns].astype(float), y_train)
        scores[name] = model.predict_proba(test[columns].astype(float))[:, 1]
    return scores


def plot_model_comparison(scores, y_test):
    names = list(scores)[::-1]
    base_rate = y_test.mean()
    metrics = [
        ("ROC-AUC", roc_auc_score, 0.5, "random 0.50"),
        ("PR-AUC", average_precision_score, base_rate, f"random {base_rate:.2f}"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.2), sharey=True)
    for ax, (title, metric, random_level, random_label) in zip(axes, metrics):
        values = [metric(y_test, scores[name]) for name in names]
        offset = max(values) * 0.012
        colors = [ORANGE if name.startswith("No Stockfish") else BLUE for name in names]
        bars = ax.barh(names, values, color=colors, height=0.62)
        for bar, value in zip(bars, values):
            ax.text(value + offset, bar.get_y() + bar.get_height() / 2, f"{value:.3f}",
                    va="center", fontsize=10)
        ax.axvline(random_level, color=INK_SOFT, linestyle="--", linewidth=1)
        ax.text(random_level, len(names) - 0.45, random_label, ha="center", va="bottom",
                fontsize=9.5, color=INK_SOFT)
        ax.set_title(title, loc="left", fontsize=11.5, color=INK)
        ax.set_xlim(0, max(values) * 1.18)
    fig.suptitle("Predicting my blunders: how much does each ingredient add?", x=0.01, ha="left", fontsize=14)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    return fig


def precision_at_top(scores, y_test, percents):
    order = np.argsort(scores)[::-1]
    y = y_test.to_numpy()[order]
    return [y[: max(1, int(len(y) * p / 100))].mean() * 100 for p in percents]


def plot_top_k(scores, y_test):
    percents = list(range(1, 31))
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for name, color, label in [
        ("+ board position", BLUE, "with Stockfish"),
        ("No Stockfish\n(clock + board only)", ORANGE, "without Stockfish"),
    ]:
        values = precision_at_top(scores[name], y_test, percents)
        ax.plot(percents, values, color=color, linewidth=2)
        ax.text(percents[-1] + 0.6, values[-1], label, color=INK, va="center", fontsize=10)
    base = y_test.mean() * 100
    ax.axhline(base, color=INK_SOFT, linestyle="--", linewidth=1)
    ax.text(percents[-1] + 0.6, base, f"random {base:.1f}%", color=INK_SOFT, va="bottom", fontsize=10)
    ax.set_xlim(0, 40)
    ax.set_ylim(bottom=0)
    ax.set_xlabel("Share of moves flagged as riskiest (%)")
    ax.set_ylabel("Flagged moves that are blunders (%)")
    ax.set_title("If I only review the riskiest moves, how many are real blunders?",
                 loc="left", fontsize=12.5)
    fig.tight_layout()
    return fig


def main():
    df = add_features(load_features_board())
    if df.empty:
        raise SystemExit("No rows found. Run first: pipeline --only board,views")
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    train, test = time_split(df)
    y_test = test[TARGET].astype(int)
    scores = fit_models(train, test)

    figures = {
        "blunder_rates.png": plot_blunder_rates(df),
        "model_comparison.png": plot_model_comparison(scores, y_test),
        "top_moves.png": plot_top_k(scores, y_test),
    }
    for filename, fig in figures.items():
        fig.savefig(FIGURES_DIR / filename, dpi=160)
        plt.close(fig)
        print(f"Saved {FIGURES_DIR / filename}")


if __name__ == "__main__":
    main()
