"""HTTP route for the buy / sell / hold signal. Every response carries the disclaimer."""
from flask import Blueprint, current_app, jsonify

from .config import DISCLAIMER
from .market import ASSETS, MarketDataError, resolve_asset
from .signals import MIN_HISTORY, rule_signal

bp = Blueprint("signals", __name__, url_prefix="/api/signals")
HISTORY_DAYS = 120  # comfortably more than MIN_HISTORY


def _error(message, status):
    return jsonify(error=message, disclaimer=DISCLAIMER), status


@bp.errorhandler(MarketDataError)
def _upstream_failed(err):
    current_app.logger.warning("market data error: %s", err)
    return _error("market data is unavailable right now; try again shortly", 502)


@bp.get("/<asset>")
def signal(asset):
    asset_id = resolve_asset(asset)
    if asset_id is None:
        supported = ", ".join(f"{i} ({s})" for i, s in ASSETS.items())
        return _error(f"unknown asset; supported: {supported}", 404)
    market = current_app.extensions["market"]
    points = market.history(asset_id, HISTORY_DAYS)
    closes = [p["price"] for p in points]
    if len(closes) < MIN_HISTORY:
        return _error(f"not enough price history: need {MIN_HISTORY} days, have {len(closes)}", 422)
    return jsonify(
        id=asset_id,
        symbol=ASSETS[asset_id],
        as_of=points[-1]["date"],
        price=closes[-1],
        vs_currency="usd",
        method="rule-based",
        source=market.source,
        **rule_signal(closes),
        disclaimer=DISCLAIMER,
    )
