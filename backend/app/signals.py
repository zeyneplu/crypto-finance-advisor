"""Rule-based buy / sell / hold signal from technical indicators.

Educational only: four textbook rules each vote -1, 0 or +1, and the votes
are summed. This is not a trading strategy and has not been backtested.
"""
from .indicators import ema, momentum, rsi, sma

SHORT, LONG = 20, 50
RSI_WINDOW, MOMENTUM_WINDOW = 14, 14
RSI_OVERSOLD, RSI_OVERBOUGHT = 30, 70
MOMENTUM_BAND_PCT = 5.0
BUY_AT, SELL_AT = 2, -2  # score thresholds; anything in between is hold
MIN_HISTORY = LONG + 1  # enough closes for every rule


def label(score: int) -> str:
    return "buy" if score >= BUY_AT else "sell" if score <= SELL_AT else "hold"


def _vote(value: float, low: float, high: float) -> int:
    return 1 if value > high else -1 if value < low else 0


def rule_signal(closes: list[float]) -> dict:
    if len(closes) < MIN_HISTORY:
        raise ValueError(f"need at least {MIN_HISTORY} days of price history, got {len(closes)}")
    price = closes[-1]
    sma_short, sma_long = sma(closes, SHORT)[-1], sma(closes, LONG)[-1]
    ema_short = ema(closes, SHORT)[-1]
    rsi_now = rsi(closes, RSI_WINDOW)[-1]
    mom = momentum(closes, MOMENTUM_WINDOW)[-1]
    # Tiny tolerance so float noise on a flat series does not cast a vote.
    eps = 1e-9 * price

    trend = _vote(sma_short - sma_long, -eps, eps)
    above_ema = _vote(price - ema_short, -eps, eps)
    mom_vote = _vote(mom, -MOMENTUM_BAND_PCT, MOMENTUM_BAND_PCT)
    # RSI is read the contrarian way: overbought votes sell, oversold votes buy.
    rsi_vote = -_vote(rsi_now, RSI_OVERSOLD, RSI_OVERBOUGHT)

    reasons = [
        {
            "rule": "trend",
            "value": round(sma_short - sma_long, 2),
            "vote": trend,
            "explanation": {
                1: f"{SHORT}-day average is above the {LONG}-day average (uptrend)",
                -1: f"{SHORT}-day average is below the {LONG}-day average (downtrend)",
                0: f"{SHORT}-day and {LONG}-day averages are level (no trend)",
            }[trend],
        },
        {
            "rule": "price_vs_ema",
            "value": round(price - ema_short, 2),
            "vote": above_ema,
            "explanation": {
                1: f"price is above its {SHORT}-day exponential average",
                -1: f"price is below its {SHORT}-day exponential average",
                0: f"price is at its {SHORT}-day exponential average",
            }[above_ema],
        },
        {
            "rule": "momentum",
            "value": round(mom, 2),
            "vote": mom_vote,
            "explanation": {
                1: f"price rose more than {MOMENTUM_BAND_PCT:g}% over {MOMENTUM_WINDOW} days",
                -1: f"price fell more than {MOMENTUM_BAND_PCT:g}% over {MOMENTUM_WINDOW} days",
                0: f"price moved less than {MOMENTUM_BAND_PCT:g}% over {MOMENTUM_WINDOW} days",
            }[mom_vote],
        },
        {
            "rule": "rsi",
            "value": round(rsi_now, 2),
            "vote": rsi_vote,
            "explanation": {
                1: f"RSI below {RSI_OVERSOLD}: oversold, a bounce is possible",
                -1: f"RSI above {RSI_OVERBOUGHT}: overbought, a pullback is possible",
                0: f"RSI between {RSI_OVERSOLD} and {RSI_OVERBOUGHT}: neutral",
            }[rsi_vote],
        },
    ]
    score = sum(r["vote"] for r in reasons)
    signal = label(score)
    return {
        "signal": signal,
        "score": score,
        "indicators": {
            "sma_20": round(sma_short, 2),
            "sma_50": round(sma_long, 2),
            "ema_20": round(ema_short, 2),
            "rsi_14": round(rsi_now, 2),
            "momentum_14_pct": round(mom, 2),
        },
        "reasons": reasons,
    }
