"""HTTP routes for market data."""
from flask import Blueprint, current_app, jsonify, request

from .config import DISCLAIMER
from .market import ASSETS, MAX_DAYS, MarketDataError, resolve_asset

bp = Blueprint("market", __name__, url_prefix="/api/market")


def _market():
    return current_app.extensions["market"]


@bp.errorhandler(MarketDataError)
def _upstream_failed(err):
    current_app.logger.warning("market data error: %s", err)
    return jsonify(error="market data is unavailable right now; try again shortly"), 502


@bp.get("/prices")
def prices():
    market = _market()
    return jsonify(
        source=market.source,
        vs_currency="usd",
        prices=market.prices(),
        disclaimer=DISCLAIMER,
    )


@bp.get("/history/<asset>")
def history(asset):
    asset_id = resolve_asset(asset)
    if asset_id is None:
        supported = ", ".join(f"{i} ({s})" for i, s in ASSETS.items())
        return jsonify(error=f"unknown asset; supported: {supported}"), 404
    raw = request.args.get("days", "90")
    if not raw.isdigit() or not 1 <= int(raw) <= MAX_DAYS:
        return jsonify(error=f"days must be a whole number from 1 to {MAX_DAYS}"), 400
    days = int(raw)
    market = _market()
    return jsonify(
        id=asset_id,
        symbol=ASSETS[asset_id],
        days=days,
        source=market.source,
        vs_currency="usd",
        points=market.history(asset_id, days),
        disclaimer=DISCLAIMER,
    )
