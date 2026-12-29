from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_score,
    recall_score,
    roc_auc_score,
)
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


def report(name, y_true, scores, y_pred):
    print(f"\n{name}")
    print(f"  ROC-AUC:        {roc_auc_score(y_true, scores):.3f}")
    print(f"  PR-AUC:         {average_precision_score(y_true, scores):.3f}")
    print(f"  Precision:      {precision_score(y_true, y_pred, zero_division=0):.3f}")
    print(f"  Recall:         {recall_score(y_true, y_pred):.3f}")
    print("  Confusion matrix [[TN FP] [FN TP]]:")
    print(confusion_matrix(y_true, y_pred))


def fit_gradient_boosting(X_train, y_train):
    return HistGradientBoostingClassifier(
        class_weight="balanced",
        learning_rate=0.05,
        max_iter=200,
        max_depth=4,
        random_state=42,
    ).fit(X_train, y_train)


def importance_report(model, X_test, y_test, columns):
    result = permutation_importance(
        model, X_test, y_test, scoring="roc_auc", n_repeats=5, random_state=42
    )
    print("\nFeature importance (ROC-AUC drop when the feature is shuffled):")
    for name, imp in sorted(zip(columns, result.importances_mean), key=lambda p: -p[1]):
        print(f"  {name:18s} {imp:.4f}")


def top_k_report(y_test, scores):
    order = scores.argsort()[::-1]
    print("\nRiskiest moves by model score:")
    for pct in (1, 5, 10, 20):
        k = int(len(scores) * pct / 100)
        top = y_test.iloc[order[:k]]
        print(f"  top {pct:2d}%: {top.mean() * 100:5.1f}% are blunders "
              f"(baseline {y_test.mean() * 100:.1f}%), captured {top.sum() / y_test.sum() * 100:.0f}% of all blunders")


def run_gradient_boosting(name, train, test, columns, y_train, y_test, details=False):
    X_train = train[columns].astype(float)
    X_test = test[columns].astype(float)
    model = fit_gradient_boosting(X_train, y_train)
    scores = model.predict_proba(X_test)[:, 1]
    report(name, y_test, scores, model.predict(X_test))
    if details:
        importance_report(model, X_test, y_test, columns)
        top_k_report(y_test, scores)
    return model


if __name__ == "__main__":
    df = add_features(load_features_board())
    if df.empty:
        raise SystemExit("No rows found. Run the board step first: pipeline --only board,views")
    train, test = time_split(df)

    X_train = train[FEATURES].astype(float)
    y_train = train[TARGET].astype(int)
    X_test = test[FEATURES].astype(float)
    y_test = test[TARGET].astype(int)

    print(f"Blunder share in test: {y_test.mean():.4f}  (a random model's PR-AUC equals this)")

    baseline = DummyClassifier(strategy="most_frequent").fit(X_train, y_train)
    report(
        "BASELINE (always 'not a blunder')",
        y_test,
        baseline.predict_proba(X_test)[:, 1],
        baseline.predict(X_test),
    )

    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(class_weight="balanced", max_iter=1000),
    ).fit(X_train, y_train)

    report(
        "LOGISTIC REGRESSION",
        y_test,
        model.predict_proba(X_test)[:, 1],
        model.predict(X_test),
    )

    coefs = model[-1].coef_[0]
    print("\nCoefficients (by magnitude):")
    for name, coef in sorted(zip(FEATURES, coefs), key=lambda p: -abs(p[1])):
        print(f"  {name:16s} {coef:+.3f}")

    X_train_ext = train[FEATURES_EXT].astype(float)
    X_test_ext = test[FEATURES_EXT].astype(float)

    lr_ext = make_pipeline(
        StandardScaler(),
        LogisticRegression(class_weight="balanced", max_iter=1000),
    ).fit(X_train_ext, y_train)
    report(
        "LOGISTIC REGRESSION + new features",
        y_test,
        lr_ext.predict_proba(X_test_ext)[:, 1],
        lr_ext.predict(X_test_ext),
    )

    run_gradient_boosting(
        "GRADIENT BOOSTING + new features", train, test, FEATURES_EXT, y_train, y_test)

    run_gradient_boosting(
        "GRADIENT BOOSTING + new features + board position",
        train, test, FEATURES_ALL, y_train, y_test, details=True)

    # What could a player know DURING a game? No Stockfish evaluation, only the clock and the board.
    run_gradient_boosting(
        "GRADIENT BOOSTING without Stockfish (clock + board only)",
        train, test, FEATURES_NO_ENGINE, y_train, y_test, details=True)
