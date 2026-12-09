"""Write the offline market-data fixtures used when MARKET_DATA_MODE=fixtures.

The CoinGecko API could not be reached from the build environment, so these
are SYNTHETIC prices: a seeded random walk, written in the exact response
shape CoinGecko documents for /simple/price and /coins/{id}/market_chart.
They are not real market history. Re-running this script reproduces the
committed files byte for byte.

    python backend/scripts/make_market_fixtures.py
"""
import json
import math
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "app" / "data" / "market_fixtures"
END = datetime(2026, 11, 30, tzinfo=timezone.utc)
DAYS = 365
# id: (start price, daily volatility, daily drift, seed). Seeds were picked so
# each walk stays roughly within -40%/+60% of its start: plausible-looking,
# but still invented numbers.
ASSETS = {
    "bitcoin": (90000.0, 0.028, 0.0, 5),
    "ethereum": (3000.0, 0.038, 0.0, 7),
    "solana": (140.0, 0.045, 0.0, 58),
}


def walk(start, vol, drift, seed):
    rng = random.Random(seed)
    price, prices = start, []
    for _ in range(DAYS):
        prices.append(round(price, 2))
        price *= math.exp(drift - vol * vol / 2 + vol * rng.gauss(0, 1))
    return prices


def ms(dt):
    return int(dt.timestamp() * 1000)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    simple = {}
    for asset, params in ASSETS.items():
        closes = walk(*params)
        first = END - timedelta(days=DAYS - 1)
        prices = [[ms(first + timedelta(days=i)), p] for i, p in enumerate(closes)]
        # Like the live API, the last point is the current moment of the last day.
        intraday = round(closes[-1] * 1.004, 2)
        prices.append([ms(END + timedelta(hours=14)), intraday])
        chart = {
            "prices": prices,
            "market_caps": [[t, round(p * 19_000_000, 2)] for t, p in prices],
            "total_volumes": [[t, round(p * 400_000, 2)] for t, p in prices],
        }
        (OUT / f"market_chart_{asset}.json").write_text(json.dumps(chart, separators=(",", ":")) + "\n")
        simple[asset] = {
            "usd": intraday,
            "usd_24h_change": round((intraday / closes[-2] - 1) * 100, 6),
            "last_updated_at": int((END + timedelta(hours=14)).timestamp()),
        }
    (OUT / "simple_price.json").write_text(json.dumps(simple, indent=2) + "\n")


if __name__ == "__main__":
    main()
