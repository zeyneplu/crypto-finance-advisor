"""ML prediction layer (step 7): next-day direction from indicator features."""
import math
import random

import pytest

from app.ml import FEATURE_NAMES, MIN_HISTORY_ML, feature_rows, majority_baseline, predict_direction


def random_walk(n=365, seed=42, vol=0.03):
    rng = random.Random(seed)
    price, out = 100.0, []
    for _ in range(n):
        out.append(price)
        price *= math.exp(vol * rng.gauss(0, 1))
    return out


def zigzag(n=365):
    # Up 2 %, down 1.5 %, up 2 %, ...: tomorrow's direction is always the
    # opposite of today's, so yesterday's return predicts it perfectly.
    out, price = [], 100.0
    for i in range(n):
        out.append(price)
        price *= 1.02 if i % 2 == 0 else 0.985
    return out


# ---- features --------------------------------------------------------------


def test_feature_rows_start_once_every_indicator_exists():
    closes = random_walk(120)
    rows = feature_rows(closes)
    indices = [i for i, _ in rows]
    assert indices == list(range(MIN_HISTORY_ML - 1, 120))
    assert all(len(f) == len(FEATURE_NAMES) for _, f in rows)
    assert all(math.isfinite(x) for _, f in rows for x in f)


def test_features_never_look_ahead():
    # Changing prices from day k onwards must not change any feature row before k.
    closes = random_walk(150)
    k = 100
    altered = closes[:k] + [c * 3 for c in closes[k:]]
    before = {i: f for i, f in feature_rows(closes) if i < k}
    after = {i: f for i, f in feature_rows(altered) if i < k}
    assert before == after


def test_one_day_return_feature():
    closes = random_walk(80)
    rows = dict(feature_rows(closes))
    t = 70
    assert rows[t][FEATURE_NAMES.index("return_1d_pct")] == pytest.approx((closes[t] / closes[t - 1] - 1) * 100)


# ---- baseline ----------------------------------------------------------------


def test_majority_baseline_uses_the_training_majority_on_the_test_set():
    # Training is mostly "up" (1), so the baseline always says up;
    # the test set is half up, so the baseline scores 0.5.
    assert majority_baseline([1, 1, 0], [0, 0, 1, 1]) == 0.5
    assert majority_baseline([0, 0, 1], [0, 0, 1, 1]) == 0.5
    assert majority_baseline([0, 0, 1], [0, 0, 0, 1]) == 0.75


# ---- training and evaluation ----------------------------------------------


def test_split_is_time_ordered_with_the_newest_quarter_held_out():
    result = predict_direction(random_walk(365))
    h = result["holdout"]
    labelled = 365 - (MIN_HISTORY_ML - 1) - 1  # last day has no "tomorrow" yet
    assert h["n_train"] + h["n_test"] == labelled
    assert h["n_test"] == round(labelled * 0.25)
    assert h["train_end_index"] < h["test_start_index"]
    assert h["test_end_index"] == 363


def test_learnable_pattern_is_learned_and_counts():
    result = predict_direction(zigzag())
    h = result["holdout"]
    assert h["accuracy"] >= 0.95
    assert h["baseline_accuracy"] <= 0.55
    assert h["p_value"] < 0.05
    assert result["counted_in_signal"] is True
    # Day 364 was reached by the odd step i=363 (x0.985), a down day,
    # so the pattern says tomorrow is up.
    assert result["direction"] == "up" and result["prob_up"] > 0.9


def test_random_walk_is_not_counted():
    result = predict_direction(random_walk(365))
    h = result["holdout"]
    assert abs(h["accuracy"] - h["baseline_accuracy"]) < 0.15
    assert h["p_value"] >= 0.05
    assert result["counted_in_signal"] is False
    assert 0 <= result["prob_up"] <= 1


def test_one_sided_history_does_not_crash():
    rising = [100 * 1.01**i for i in range(200)]
    result = predict_direction(rising)
    assert result["counted_in_signal"] is False
    assert result["direction"] == "up"


def test_prediction_is_deterministic():
    closes = random_walk(365, seed=7)
    assert predict_direction(closes) == predict_direction(closes)


def test_too_little_history_is_an_error():
    with pytest.raises(ValueError, match="history"):
        predict_direction(random_walk(100))


# ---- HTTP --------------------------------------------------------------------


def test_signal_endpoint_reports_the_ml_layer(client):
    body = client.get("/api/signals/btc").get_json()
    ml = body["ml"]
    assert ml["model"] == "logistic_regression"
    assert ml["target"] == "next-day direction (up or down)"
    assert 0 <= ml["prob_up"] <= 1 and ml["direction"] in {"up", "down"}
    h = ml["holdout"]
    for key in ("accuracy", "baseline_accuracy", "p_value", "n_train", "n_test", "test_start", "test_end"):
        assert key in h
    assert h["test_end"] == "2026-11-29"  # the last day whose next day is known
    # Fixtures are a random walk: the ML layer must say so and must not vote.
    assert "synthetic" in ml["note"] and "no information" in ml["note"]
    assert ml["counted_in_signal"] is False
    assert [r["rule"] for r in body["reasons"]] == ["trend", "price_vs_ema", "momentum", "rsi"]
    assert body["score"] == sum(r["vote"] for r in body["reasons"])


def test_rule_part_of_the_signal_is_unchanged_by_the_ml_layer(client):
    # Step 6 computed rules on 120 days; the ML layer needs a year of history.
    body = client.get("/api/signals/btc").get_json()
    closes = [p["price"] for p in client.get("/api/market/history/btc?days=120").get_json()["points"]]
    from app.signals import rule_signal

    assert body["indicators"] == rule_signal(closes)["indicators"]


def _app_with_history(tmp_path, closes):
    from app import create_app
    from app.market import MarketClient

    start = 1732924800000  # 2024-11-30 00:00 UTC
    payload = {"prices": [[start + i * 86_400_000, c] for i, c in enumerate(closes)]}
    app = create_app({"TESTING": True, "DATABASE_PATH": str(tmp_path / "x.db")})
    app.extensions["market"] = MarketClient(mode="live", transport=lambda url, timeout: payload)
    return app.test_client()


def test_a_model_that_beats_the_baseline_gets_a_vote(tmp_path):
    body = _app_with_history(tmp_path, zigzag()).get("/api/signals/btc").get_json()
    assert body["ml"]["counted_in_signal"] is True
    ml_reason = body["reasons"][-1]
    assert (ml_reason["rule"], ml_reason["vote"]) == ("ml", 1)
    assert body["score"] == sum(r["vote"] for r in body["reasons"])
    assert "past" in body["ml"]["note"]  # live-mode wording, not the synthetic one


def test_short_history_keeps_the_rules_and_explains_the_missing_ml(tmp_path):
    body = _app_with_history(tmp_path, zigzag(80)).get("/api/signals/btc").get_json()
    assert body["signal"] in {"buy", "sell", "hold"}
    assert body["ml"]["counted_in_signal"] is False
    assert "not enough history" in body["ml"]["note"]
    assert len(body["reasons"]) == 4
