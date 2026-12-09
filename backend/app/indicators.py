"""Technical indicators on a list of daily closes (oldest first).

Each function returns a list the same length as its input, with None where
there is not yet enough history for a value.
"""


def _check(n: int) -> None:
    if not isinstance(n, int) or n < 1:
        raise ValueError("window must be a positive whole number")


def sma(values: list[float], n: int) -> list[float | None]:
    """Simple moving average of the last n values."""
    _check(n)
    out: list[float | None] = [None] * len(values)
    window = 0.0
    for i, v in enumerate(values):
        window += v
        if i >= n:
            window -= values[i - n]
        if i >= n - 1:
            out[i] = window / n
    return out


def ema(values: list[float], n: int) -> list[float | None]:
    """Exponential moving average, alpha = 2/(n+1), seeded with the first n-value SMA."""
    _check(n)
    out: list[float | None] = [None] * len(values)
    if len(values) < n:
        return out
    alpha = 2 / (n + 1)
    current = sum(values[:n]) / n
    out[n - 1] = current
    for i in range(n, len(values)):
        current = alpha * values[i] + (1 - alpha) * current
        out[i] = current
    return out


def rsi(values: list[float], n: int = 14) -> list[float | None]:
    """Relative Strength Index with Wilder's smoothing, 0..100.

    100 means only gains in the window, 0 only losses, 50 no movement.
    """
    _check(n)
    out: list[float | None] = [None] * len(values)
    if len(values) <= n:
        return out
    changes = [values[i] - values[i - 1] for i in range(1, len(values))]
    gain = sum(max(c, 0) for c in changes[:n]) / n
    loss = sum(max(-c, 0) for c in changes[:n]) / n

    def value(g, l):
        if g == 0 and l == 0:
            return 50.0
        if l == 0:
            return 100.0
        return 100 - 100 / (1 + g / l)

    out[n] = value(gain, loss)
    for i in range(n, len(changes)):
        c = changes[i]
        gain = (gain * (n - 1) + max(c, 0)) / n
        loss = (loss * (n - 1) + max(-c, 0)) / n
        out[i + 1] = value(gain, loss)
    return out


def momentum(values: list[float], n: int) -> list[float | None]:
    """Percent change over the last n values."""
    _check(n)
    out: list[float | None] = [None] * len(values)
    for i in range(n, len(values)):
        out[i] = (values[i] / values[i - n] - 1) * 100
    return out
