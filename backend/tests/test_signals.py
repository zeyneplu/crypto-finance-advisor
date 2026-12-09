"""Rule-based buy / sell / hold signal (step 6)."""
from statistics import mean

import pytest

from app import create_app
from app.market import MarketClient
from app.signals import MIN_HISTORY, rule_signal

RISING = [100 * 1.01**i for i in range(120)]  # +1 % every day
FALLING = [100 * 0.99**i for i in range(120)]  # -1 % every day
FLAT = [100.0] * 120


def votes(result):
    return {r["rule"]: r["vote"] for r in result["reasons"]}


def test_steady_rise_is_buy():
    # SMA20 > SMA50 (+1), price > EMA20 (+1), 14-day momentum +14.9 % (+1),
    # RSI 100 is overbought (-1): score 2, the buy threshold.
    result = rule_signal(RISING)
    assert votes(result) == {"trend": 1, "price_vs_ema": 1, "momentum": 1, "rsi": -1}
    assert (result["score"], result["signal"]) == (2, "buy")


def test_steady_fall_is_sell():
    result = rule_signal(FALLING)
    assert votes(result) == {"trend": -1, "price_vs_ema": -1, "momentum": -1, "rsi": 1}
    assert (result["score"], result["signal"]) == (-2, "sell")


def test_flat_market_is_hold():
    result = rule_signal(FLAT)
    assert votes(result) == {"trend": 0, "price_vs_ema": 0, "momentum": 0, "rsi": 0}
    assert (result["score"], result["signal"]) == (0, "hold")


@pytest.mark.parametrize("price", [77894.65, 3784.03, 100.76, 0.1])
def test_flat_market_at_awkward_prices_casts_no_votes(price):
    # Running sums of such floats leave ~1e-12 noise; it must not read as a trend.
    result = rule_signal([price] * 120)
    assert votes(result) == {"trend": 0, "price_vs_ema": 0, "momentum": 0, "rsi": 0}


def test_mixed_votes_below_the_threshold_are_hold():
    # Long rise, then a sharp 4-day drop: trend still up (+1), price under
    # EMA20 (-1), 14-day momentum about -3.9 % (inside the 5 % band, 0) and
    # RSI about 45 (neutral, 0). Score 0.
    closes = RISING[:116] + [RISING[115] * f for f in (0.95, 0.90, 0.88, 0.87)]
    result = rule_signal(closes)
    assert votes(result) == {"trend": 1, "price_vs_ema": -1, "momentum": 0, "rsi": 0}
    assert (result["score"], result["signal"]) == (0, "hold")


def test_every_reason_explains_itself():
    for reason in rule_signal(RISING)["reasons"]:
        assert set(reason) == {"rule", "value", "vote", "explanation"}
        assert reason["explanation"]


def test_indicator_values_are_reported():
    ind = rule_signal(FLAT)["indicators"]
    assert ind == {"sma_20": 100.0, "sma_50": 100.0, "ema_20": 100.0, "rsi_14": 50.0, "momentum_14_pct": 0.0}


def test_too_little_history_is_an_error():
    with pytest.raises(ValueError, match="history"):
        rule_signal(FLAT[: MIN_HISTORY - 1])
    rule_signal(FLAT[:MIN_HISTORY])  # exactly enough is fine


# ---- HTTP ------------------------------------------------------------------


def test_signal_endpoint(client):
    res = client.get("/api/signals/btc")
    assert res.status_code == 200
    body = res.get_json()
    assert (body["id"], body["symbol"], body["source"]) == ("bitcoin", "BTC", "fixtures")
    assert body["signal"] in {"buy", "sell", "hold"}
    assert body["method"] == "rule-based"
    assert "not financial advice" in body["disclaimer"]
    # Cross-check against the history endpoint, computed independently here.
    closes = [p["price"] for p in client.get("/api/market/history/btc?days=120").get_json()["points"]]
    assert body["as_of"] == "2026-11-30"
    assert body["price"] == closes[-1]
    assert body["indicators"]["sma_20"] == pytest.approx(mean(closes[-20:]), abs=0.01)
    assert body["indicators"]["sma_50"] == pytest.approx(mean(closes[-50:]), abs=0.01)
    assert body["indicators"]["momentum_14_pct"] == pytest.approx((closes[-1] / closes[-15] - 1) * 100, abs=0.01)
    assert body["score"] == sum(r["vote"] for r in body["reasons"])


@pytest.mark.parametrize("asset", ["bitcoin", "ethereum", "solana"])
def test_every_supported_asset_has_a_signal(client, asset):
    assert client.get(f"/api/signals/{asset}").status_code == 200


def test_unknown_asset_is_404_with_disclaimer(client):
    res = client.get("/api/signals/dogecoin")
    assert res.status_code == 404
    assert "not financial advice" in res.get_json()["disclaimer"]


def test_upstream_failure_is_502_with_disclaimer(tmp_path):
    def broken(url, timeout):
        raise TimeoutError("timed out")

    app = create_app({"TESTING": True, "DATABASE_PATH": str(tmp_path / "x.db")})
    app.extensions["market"] = MarketClient(mode="live", transport=broken)
    res = app.test_client().get("/api/signals/btc")
    assert res.status_code == 502
    assert "not financial advice" in res.get_json()["disclaimer"]


def test_short_history_is_reported_not_crashed(tmp_path):
    short = {"prices": [[1764460800000 + i * 86_400_000, 100.0] for i in range(10)]}
    app = create_app({"TESTING": True, "DATABASE_PATH": str(tmp_path / "x.db")})
    app.extensions["market"] = MarketClient(mode="live", transport=lambda url, timeout: short)
    res = app.test_client().get("/api/signals/btc")
    assert res.status_code == 422
    assert "history" in res.get_json()["error"]
    assert "not financial advice" in res.get_json()["disclaimer"]
