"""Technical indicators (step 6). Expected values are worked out by hand."""
import pytest

from app.indicators import ema, momentum, rsi, sma


def approx(values):
    return [None if v is None else pytest.approx(v, abs=1e-3) for v in values]


def test_sma():
    assert sma([1, 2, 3, 4, 5], 3) == [None, None, 2, 3, 4]


def test_ema_is_seeded_with_the_sma_then_smoothed():
    # n=2 -> alpha = 2/3. Seed = mean(2, 4) = 3.
    # 2/3*6 + 1/3*3 = 5;  2/3*8 + 1/3*5 = 7;  2/3*4 + 1/3*7 = 5
    assert ema([2, 4, 6, 8, 4], 2) == approx([None, 3, 5, 7, 5])


def test_rsi_uses_wilder_smoothing():
    # Changes: +1, +1, -1, +2.  n=3.
    # First average over 3 changes: gain 2/3, loss 1/3 -> RS 2 -> RSI 66.667
    # Next: gain (2/3*2 + 2)/3 = 10/9, loss (1/3*2 + 0)/3 = 2/9 -> RS 5 -> RSI 83.333
    assert rsi([10, 11, 12, 11, 13], 3) == approx([None, None, None, 66.667, 83.333])


def test_rsi_extremes():
    assert rsi([1, 2, 3, 4], 3)[-1] == 100  # only gains
    assert rsi([4, 3, 2, 1], 3)[-1] == 0  # only losses
    assert rsi([5, 5, 5, 5], 3)[-1] == 50  # no movement at all


def test_momentum_is_percent_change_over_n_days():
    assert momentum([100, 110, 121], 1) == approx([None, 10, 10])
    assert momentum([100, 110, 121], 2) == approx([None, None, 21])


def test_series_shorter_than_the_window_has_no_values():
    assert sma([1, 2], 3) == [None, None]
    assert ema([1, 2], 3) == [None, None]
    assert rsi([1, 2, 3], 3) == [None, None, None]
    assert momentum([1, 2], 2) == [None, None]


@pytest.mark.parametrize("fn", [sma, ema, rsi, momentum])
def test_window_must_be_positive(fn):
    with pytest.raises(ValueError):
        fn([1, 2, 3], 0)
