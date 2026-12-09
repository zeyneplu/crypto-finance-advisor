"""Machine-learning layer: predict whether tomorrow's close is above today's.

Deliberately small and honest:
- Features at day t use only closes up to and including day t (no look-ahead).
- The newest 25 % of labelled days are held out; the model is trained on the
  older 75 % and scored on the held-out days, in time order.
- The score is compared with a naive baseline (always predict the direction
  that was most common in training) and a one-sided binomial test. Only a
  model that beats the baseline with p < 0.05 is allowed to vote in the signal.
"""
import statistics

from scipy.stats import binomtest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from .indicators import ema, momentum, rsi, sma

FEATURE_NAMES = [
    "return_1d_pct",
    "return_5d_pct",
    "momentum_14_pct",
    "rsi_14",
    "price_vs_sma20_pct",
    "sma20_vs_sma50_pct",
    "price_vs_ema20_pct",
    "volatility_10d_pct",
]
MIN_HISTORY_ML = 50  # SMA50 needs 50 closes, so the first feature row is day 49
MIN_CLOSES = 150  # about 100 labelled days, 25 of them held out
HOLDOUT_FRACTION = 0.25
SIGNIFICANCE = 0.05
VOTE_BAND = 0.05  # vote only when prob_up is at least 5 points away from 50 %


def feature_rows(closes: list[float]) -> list[tuple[int, list[float]]]:
    """(day index, features) for every day where all features exist."""
    sma20, sma50, ema20 = sma(closes, 20), sma(closes, 50), ema(closes, 20)
    rsi14, mom14 = rsi(closes, 14), momentum(closes, 14)
    returns = [None] + [(closes[i] / closes[i - 1] - 1) * 100 for i in range(1, len(closes))]
    rows = []
    for t in range(MIN_HISTORY_ML - 1, len(closes)):
        price = closes[t]
        rows.append(
            (
                t,
                [
                    returns[t],
                    (price / closes[t - 5] - 1) * 100,
                    mom14[t],
                    rsi14[t],
                    (price / sma20[t] - 1) * 100,
                    (sma20[t] / sma50[t] - 1) * 100,
                    (price / ema20[t] - 1) * 100,
                    statistics.pstdev(returns[t - 9 : t + 1]),
                ],
            )
        )
    return rows


def majority_baseline(train_labels: list[int], test_labels: list[int]) -> float:
    """Accuracy on the test set of always predicting the training majority."""
    majority = 1 if sum(train_labels) * 2 >= len(train_labels) else 0
    return sum(1 for y in test_labels if y == majority) / len(test_labels)


def _model():
    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))


def _fit_prob_up(X, y, X_new) -> list[float]:
    if len(set(y)) < 2:  # only one direction ever seen: nothing to learn
        return [float(y[0])] * len(X_new)
    model = _model().fit(X, y)
    up = list(model.classes_).index(1)
    return [float(p[up]) for p in model.predict_proba(X_new)]


def predict_direction(closes: list[float]) -> dict:
    if len(closes) < MIN_CLOSES:
        raise ValueError(f"need at least {MIN_CLOSES} days of price history for the ML layer, got {len(closes)}")
    rows = feature_rows(closes)
    labelled = rows[:-1]  # the newest day has no "tomorrow" yet
    X = [f for _, f in labelled]
    y = [1 if closes[t + 1] > closes[t] else 0 for t, _ in labelled]
    n_test = round(len(labelled) * HOLDOUT_FRACTION)
    n_train = len(labelled) - n_test
    X_train, y_train, X_test, y_test = X[:n_train], y[:n_train], X[n_train:], y[n_train:]

    test_prob = _fit_prob_up(X_train, y_train, X_test)
    correct = sum(1 for p, actual in zip(test_prob, y_test) if (p >= 0.5) == (actual == 1))
    accuracy = correct / n_test
    baseline = majority_baseline(y_train, y_test)
    learnable = len(set(y_train)) == 2
    if baseline >= 1:
        p_value = 1.0
    else:
        p_value = float(binomtest(correct, n_test, baseline, alternative="greater").pvalue)
    counted = learnable and p_value < SIGNIFICANCE

    # Final model: all labelled days, predicting tomorrow from the newest day.
    prob_up = _fit_prob_up(X, y, [rows[-1][1]])[0]
    vote = 0
    if counted:
        vote = 1 if prob_up >= 0.5 + VOTE_BAND else -1 if prob_up <= 0.5 - VOTE_BAND else 0
    return {
        "model": "logistic_regression",
        "target": "next-day direction (up or down)",
        "features": FEATURE_NAMES,
        "prob_up": round(prob_up, 3),
        "direction": "up" if prob_up >= 0.5 else "down",
        "holdout": {
            "accuracy": round(accuracy, 3),
            "baseline_accuracy": round(baseline, 3),
            "p_value": round(p_value, 4),
            "n_train": n_train,
            "n_test": n_test,
            "train_end_index": labelled[n_train - 1][0],
            "test_start_index": labelled[n_train][0],
            "test_end_index": labelled[-1][0],
        },
        "counted_in_signal": counted,
        "vote": vote,
    }
