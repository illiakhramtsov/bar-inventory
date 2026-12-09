"""Юніт-тести функцій розрахунку залишку."""

import pytest

from app.calculations import fill_percent, remaining_volume_ml


def test_full_bottle_returns_full_volume():
    assert remaining_volume_ml(1180, 1180, 520, 700) == 700.0


def test_empty_bottle_returns_zero():
    assert remaining_volume_ml(520, 1180, 520, 700) == 0.0


def test_half_bottle():
    # (850 - 520) / (1180 - 520) = 0.5 -> 350 мл
    assert remaining_volume_ml(850, 1180, 520, 700) == 350.0


def test_weight_above_full_is_clamped():
    assert remaining_volume_ml(1300, 1180, 520, 700) == 700.0


def test_weight_below_empty_is_clamped():
    assert remaining_volume_ml(100, 1180, 520, 700) == 0.0


def test_invalid_weights_raise():
    with pytest.raises(ValueError):
        remaining_volume_ml(800, 500, 520, 700)


def test_invalid_volume_raises():
    with pytest.raises(ValueError):
        remaining_volume_ml(800, 1180, 520, 0)


def test_fill_percent():
    assert fill_percent(350, 700) == 50.0
    assert fill_percent(233.3, 700) == 33.3


def test_fill_percent_invalid_volume():
    with pytest.raises(ValueError):
        fill_percent(100, 0)
