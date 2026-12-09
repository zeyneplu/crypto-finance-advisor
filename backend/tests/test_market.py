"""Market data (step 5).

CoinGecko cannot be reached from the build container, so:
- the HTTP API is tested in fixtures mode (recorded sample responses), and
- the live client is tested with a fake transport that returns payloads in
  CoinGecko's documented shape. Only the network call is faked.
"""
import json
from datetime import datetime, timezone

import pytest

from app import create_app
from app.market import FIXTURE_DIR, MarketClient, MarketDataError

DAY_MS = 86_400_000


def ms(day: str, hour: int = 0) -> int:
    dt = datetime.fromisoformat(day).replace(hour=hour, tzinfo=timezone.utc)
    return int(dt.timestamp() * 1000)


class FakeTransport:
    """Stands in for the HTTP GET; records the URLs requested."""

    def __init__(self, responses):
        self.responses = responses  # list of payloads or exceptions, served in order
        self.urls = []

    def __call__(self, url, timeout):
        self.urls.append(url)
        item = self.responses[min(len(self.urls) - 1, len(self.responses) - 1)]
        if isinstance(item, Exception):
            raise item
        return item


class FakeClock:
    def __init__(self):
        self.now = 1_000.0

    def __call__(self):
        return self.now


SIMPLE_PRICE = {
    "bitcoin": {"usd": 91234.5, "usd_24h_change": -1.234567, "last_updated_at": 1764547200},
    "ethereum": {"usd": 3012.25, "usd_24h_change": 2.5, "last_updated_at": 1764547200},
    "solana": {"usd": 141.07, "usd_24h_change": 0.0, "last_updated_at": 1764547200},
}

MARKET_CHART = {
    "prices": [
        [ms("2026-11-28"), 90000.0],
        [ms("2026-11-29"), 91000.0],
        [ms("2026-11-30"), 92000.0],
        [ms("2026-11-30", hour=15), 92500.0],  # CoinGecko's last point is "now", same day
    ],
    "market_caps": [[ms("2026-11-28"), 1.8e12]],
    "total_volumes": [[ms("2026-11-28"), 3.0e10]],
}


# ---- HTTP API, fixtures mode -------------------------------------------------


def fixture(name):
    return json.loads((FIXTURE_DIR / name).read_text())


def test_prices_in_fixtures_mode(client):
    res = client.get("/api/market/prices")
    assert res.status_code == 200
    body = res.get_json()
    assert body["source"] == "fixtures"
    assert body["vs_currency"] == "usd"
    assert "not financial advice" in body["disclaimer"]
    raw = fixture("simple_price.json")
    assert [p["id"] for p in body["prices"]] == ["bitcoin", "ethereum", "solana"]
    btc = body["prices"][0]
    assert btc["symbol"] == "BTC"
    assert btc["price"] == raw["bitcoin"]["usd"]
    assert btc["change_24h_pct"] == round(raw["bitcoin"]["usd_24h_change"], 2)


def test_history_in_fixtures_mode_returns_the_last_n_days(client):
    res = client.get("/api/market/history/bitcoin?days=30")
    assert res.status_code == 200
    body = res.get_json()
    assert (body["id"], body["symbol"], body["days"], body["source"]) == ("bitcoin", "BTC", 30, "fixtures")
    points = body["points"]
    assert len(points) == 30
    dates = [p["date"] for p in points]
    assert dates == sorted(dates) and len(set(dates)) == 30
    last_raw = fixture("market_chart_bitcoin.json")["prices"][-1][1]
    assert points[-1]["price"] == round(last_raw, 2)


def test_history_defaults_to_90_days(client):
    assert len(client.get("/api/market/history/ethereum").get_json()["points"]) == 90


def test_fixture_history_is_long_enough_for_indicators(client):
    # Steps 6 and 7 need about a year of daily closes.
    for asset in ("bitcoin", "ethereum", "solana"):
        points = client.get(f"/api/market/history/{asset}?days=365").get_json()["points"]
        assert len(points) == 365
        assert all(p["price"] > 0 for p in points)


def test_history_accepts_the_ticker_symbol(client):
    assert client.get("/api/market/history/btc?days=5").get_json()["id"] == "bitcoin"
    assert client.get("/api/market/history/SOL?days=5").get_json()["id"] == "solana"


def test_unknown_asset_is_404(client):
    res = client.get("/api/market/history/dogecoin")
    assert res.status_code == 404
    assert "bitcoin" in res.get_json()["error"]  # lists what is supported


@pytest.mark.parametrize("days", ["0", "366", "abc", "-5", "7.5"])
def test_bad_days_is_400(client, days):
    res = client.get(f"/api/market/history/bitcoin?days={days}")
    assert res.status_code == 400
    assert "days" in res.get_json()["error"]


def test_unknown_market_mode_fails_at_startup(tmp_path):
    with pytest.raises(ValueError, match="MARKET_DATA_MODE"):
        create_app({"MARKET_DATA_MODE": "liv", "DATABASE_PATH": str(tmp_path / "x.db")})


# ---- live client against CoinGecko's documented response shape --------------


def live(responses, ttl_prices=60, ttl_history=900):
    transport = FakeTransport(responses)
    clock = FakeClock()
    client = MarketClient(
        mode="live", transport=transport, clock=clock, ttl_prices=ttl_prices, ttl_history=ttl_history
    )
    return client, transport, clock


def test_live_prices_request_and_parsing():
    market, transport, _ = live([SIMPLE_PRICE])
    prices = market.prices()
    (url,) = transport.urls
    assert url.startswith("https://api.coingecko.com/api/v3/simple/price?")
    assert "ids=bitcoin%2Cethereum%2Csolana" in url
    assert "vs_currencies=usd" in url and "include_24hr_change=true" in url
    assert prices[0] == {
        "id": "bitcoin",
        "symbol": "BTC",
        "price": 91234.5,
        "change_24h_pct": -1.23,
        "last_updated": "2025-12-01T00:00:00Z",
    }
    assert [p["id"] for p in prices] == ["bitcoin", "ethereum", "solana"]


def test_live_history_keeps_one_point_per_day_the_latest():
    market, transport, _ = live([MARKET_CHART])
    points = market.history("bitcoin", days=3)
    (url,) = transport.urls
    assert url.startswith("https://api.coingecko.com/api/v3/coins/bitcoin/market_chart?")
    assert "vs_currency=usd" in url and "days=3" in url and "interval=daily" in url
    assert points == [
        {"date": "2026-11-28", "price": 90000.0},
        {"date": "2026-11-29", "price": 91000.0},
        {"date": "2026-11-30", "price": 92500.0},
    ]


def test_live_history_trims_to_the_requested_days():
    market, _, _ = live([MARKET_CHART])
    assert [p["date"] for p in market.history("bitcoin", days=2)] == ["2026-11-29", "2026-11-30"]


def test_prices_are_cached_until_the_ttl_expires():
    market, transport, clock = live([SIMPLE_PRICE], ttl_prices=60)
    market.prices()
    clock.now += 59
    market.prices()
    assert len(transport.urls) == 1
    clock.now += 2
    market.prices()
    assert len(transport.urls) == 2


def test_history_cache_is_per_asset_and_days():
    market, transport, clock = live([MARKET_CHART], ttl_history=900)
    market.history("bitcoin", days=3)
    market.history("bitcoin", days=3)
    market.history("ethereum", days=3)
    market.history("bitcoin", days=2)
    assert len(transport.urls) == 3


def test_failed_requests_are_not_cached():
    market, transport, _ = live([OSError("connection reset"), SIMPLE_PRICE])
    with pytest.raises(MarketDataError):
        market.prices()
    assert market.prices()[0]["price"] == 91234.5
    assert len(transport.urls) == 2


@pytest.mark.parametrize(
    "payload",
    [
        {"bitcoin": {"usd_24h_change": 1.0}},  # price missing
        {"bitcoin": {"usd": "high"}, "ethereum": {"usd": 1}, "solana": {"usd": 1}},
        ["not", "an", "object"],
    ],
)
def test_malformed_price_payload_is_a_market_error(payload):
    market, _, _ = live([payload])
    with pytest.raises(MarketDataError):
        market.prices()


@pytest.mark.parametrize("payload", [{"prices": []}, {"error": "coin not found"}, {"prices": [[1, None]]}])
def test_malformed_history_payload_is_a_market_error(payload):
    market, _, _ = live([payload])
    with pytest.raises(MarketDataError):
        market.history("bitcoin", days=3)


def test_upstream_failure_becomes_502_not_500(tmp_path):
    app = create_app({"TESTING": True, "DATABASE_PATH": str(tmp_path / "x.db")})
    app.extensions["market"] = MarketClient(mode="live", transport=FakeTransport([TimeoutError("timed out")]))
    res = app.test_client().get("/api/market/prices")
    assert res.status_code == 502
    assert "market data" in res.get_json()["error"]
