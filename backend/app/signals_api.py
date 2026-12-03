"""HTTP route for the buy / sell / hold signal. Every response carries the disclaimer."""
from flask import Blueprint, current_app, jsonify

from .config import DISCLAIMER
from .market import ASSETS, MAX_DAYS, MarketDataError, resolve_asset
from .ml import MIN_CLOSES, predict_direction
from .signals import MIN_HISTORY, label, rule_signal

bp = Blueprint("signals", __name__, url_prefix="/api/signals")
RULE_DAYS = 120  # the rules look at the last 120 closes (unchanged since step 6)
ML_DAYS = MAX_DAYS  # the ML layer trains on up to a year

NOTE_SYNTHETIC = (
    "These prices are synthetic (a random walk), so this hold-out score carries "
    "no information about any real market. The model is shown for demonstration only."
)
NOTE_LIVE = (
    "The hold-out score measures the past {n} days only. A model that once beat "
    "the baseline can stop doing so at any time; this is not a forecast to trade on."
)


def _ml_block(closes, dates, source):
    if len(closes) < MIN_CLOSES:
        return {
            "counted_in_signal": False,
            "note": f"not enough history for the ML layer: need {MIN_CLOSES} days, have {len(closes)}",
        }
    result = predict_direction(closes)
    h = result["holdout"]
    holdout = {k: v for k, v in h.items() if not k.endswith("_index")}
    holdout.update(
        train_end=dates[h["train_end_index"]],
        test_start=dates[h["test_start_index"]],
        test_end=dates[h["test_end_index"]],
    )
    result["holdout"] = holdout
    result["note"] = NOTE_SYNTHETIC if source == "fixtures" else NOTE_LIVE.format(n=h["n_test"])
    return result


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
    points = market.history(asset_id, ML_DAYS)
    closes = [p["price"] for p in points]
    if len(closes) < MIN_HISTORY:
        return _error(f"not enough price history: need {MIN_HISTORY} days, have {len(closes)}", 422)
    result = rule_signal(closes[-RULE_DAYS:])
    ml = _ml_block(closes, [p["date"] for p in points], market.source)
    if ml.get("counted_in_signal"):
        # Only a model that beat the baseline on held-out days gets a vote.
        result["reasons"].append(
            {
                "rule": "ml",
                "value": ml["prob_up"],
                "vote": ml["vote"],
                "explanation": (
                    f"model gives {ml['prob_up']:.0%} chance of an up day and beat the baseline "
                    f"on {ml['holdout']['n_test']} held-out days (p={ml['holdout']['p_value']})"
                ),
            }
        )
        result["score"] += ml["vote"]
        result["signal"] = label(result["score"])
    return jsonify(
        id=asset_id,
        symbol=ASSETS[asset_id],
        as_of=points[-1]["date"],
        price=closes[-1],
        vs_currency="usd",
        method="rule-based",
        source=market.source,
        **result,
        ml=ml,
        disclaimer=DISCLAIMER,
    )
