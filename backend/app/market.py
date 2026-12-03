"""Market data from CoinGecko's public API (no key), or from offline fixtures.

Two modes:
- "live": HTTPS GET to api.coingecko.com, with a timeout and a short in-memory
  cache so a page refresh does not spend the public rate limit.
- "fixtures": serve the synthetic sample responses in data/market_fixtures/.
Both go through the same parsing code, so fixtures exercise the real parser.
"""
import json
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from numbers import Real
from pathlib import Path

FIXTURE_DIR = Path(__file__).resolve().parent / "data" / "market_fixtures"
BASE_URL = "https://api.coingecko.com/api/v3"
VS_CURRENCY = "usd"
MODES = ("live", "fixtures")
MAX_DAYS = 365  # the keyless public API serves at most one year of history
TIMEOUT_SECONDS = 10
USER_AGENT = "crypto-finance-advisor/0.1 (educational project)"

# Supported assets: CoinGecko id -> ticker symbol. Order is the display order.
ASSETS = {"bitcoin": "BTC", "ethereum": "ETH", "solana": "SOL"}


class MarketDataError(Exception):
    """Market data could not be fetched or did not have the expected shape."""


def resolve_asset(name: str) -> str | None:
    """Accept a CoinGecko id or a ticker, any case; return the id or None."""
    key = name.strip().lower()
    if key in ASSETS:
        return key
    for asset_id, symbol in ASSETS.items():
        if symbol.lower() == key:
            return asset_id
    return None


def http_get_json(url: str, timeout: float):
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def _number(value) -> bool:
    return isinstance(value, Real) and not isinstance(value, bool) and value == value  # not NaN


class MarketClient:
    def __init__(
        self,
        mode: str = "live",
        transport=http_get_json,
        clock=time.monotonic,
        ttl_prices: float = 60,
        ttl_history: float = 900,
    ):
        if mode not in MODES:
            raise ValueError(f"MARKET_DATA_MODE must be one of {MODES}, got {mode!r}")
        self.mode = mode
        self.source = "coingecko" if mode == "live" else "fixtures"
        self._transport = transport
        self._clock = clock
        self._ttl = {"prices": ttl_prices, "history": ttl_history}
        self._cache: dict = {}
        self._lock = threading.Lock()

    # -- raw payloads -------------------------------------------------------

    def _fetch(self, kind: str, url: str, fixture: str, cache_key):
        """Return (payload, fresh). Only fresh live payloads are worth caching."""
        if self.mode == "fixtures":
            try:
                return json.loads((FIXTURE_DIR / fixture).read_text()), False
            except (OSError, ValueError) as err:
                raise MarketDataError(f"fixture {fixture} unreadable: {err}") from err
        now = self._clock()
        with self._lock:
            hit = self._cache.get(cache_key)
            if hit and now - hit[0] < self._ttl[kind]:
                return hit[1], False
        try:
            payload = self._transport(url, timeout=TIMEOUT_SECONDS)
        except (OSError, ValueError, urllib.error.URLError) as err:  # timeouts are OSError
            raise MarketDataError(f"request to CoinGecko failed: {err}") from err
        return payload, True

    def _store(self, cache_key, payload, fresh: bool):
        # The timestamp is the fetch time; a cache hit must not extend it.
        if fresh:
            with self._lock:
                self._cache[cache_key] = (self._clock(), payload)

    # -- public API ---------------------------------------------------------

    def prices(self) -> list[dict]:
        query = urllib.parse.urlencode(
            {
                "ids": ",".join(ASSETS),
                "vs_currencies": VS_CURRENCY,
                "include_24hr_change": "true",
                "include_last_updated_at": "true",
            }
        )
        key = ("prices",)
        payload, fresh = self._fetch("prices", f"{BASE_URL}/simple/price?{query}", "simple_price.json", key)
        result = self._parse_prices(payload)
        self._store(key, payload, fresh)  # reached only for well-formed payloads
        return result

    def history(self, asset_id: str, days: int) -> list[dict]:
        query = urllib.parse.urlencode({"vs_currency": VS_CURRENCY, "days": days, "interval": "daily"})
        url = f"{BASE_URL}/coins/{asset_id}/market_chart?{query}"
        key = ("history", asset_id, days)
        payload, fresh = self._fetch("history", url, f"market_chart_{asset_id}.json", key)
        points = self._parse_history(payload)[-days:]
        self._store(key, payload, fresh)
        return points

    # -- parsing --------------------------------------------------------------

    @staticmethod
    def _parse_prices(payload) -> list[dict]:
        if not isinstance(payload, dict):
            raise MarketDataError("unexpected price response")
        result = []
        for asset_id, symbol in ASSETS.items():
            entry = payload.get(asset_id)
            if not isinstance(entry, dict) or not _number(entry.get(VS_CURRENCY)):
                raise MarketDataError(f"no {VS_CURRENCY} price for {asset_id}")
            change = entry.get(f"{VS_CURRENCY}_24h_change")
            updated = entry.get("last_updated_at")
            result.append(
                {
                    "id": asset_id,
                    "symbol": symbol,
                    "price": float(entry[VS_CURRENCY]),
                    "change_24h_pct": round(float(change), 2) if _number(change) else None,
                    "last_updated": (
                        datetime.fromtimestamp(updated, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                        if _number(updated)
                        else None
                    ),
                }
            )
        return result

    @staticmethod
    def _parse_history(payload) -> list[dict]:
        prices = payload.get("prices") if isinstance(payload, dict) else None
        if not isinstance(prices, list) or not prices:
            raise MarketDataError("unexpected history response")
        by_date: dict[str, float] = {}
        for point in prices:
            if not (isinstance(point, list) and len(point) == 2 and _number(point[0]) and _number(point[1])):
                raise MarketDataError("malformed price point in history")
            day = datetime.fromtimestamp(point[0] / 1000, tz=timezone.utc).date().isoformat()
            # The last point of a day wins: CoinGecko appends the current price
            # as an extra point on the latest day.
            by_date[day] = round(float(point[1]), 2)
        return [{"date": d, "price": p} for d, p in sorted(by_date.items())]
