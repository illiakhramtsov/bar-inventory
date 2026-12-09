"""Чисті функції розрахунку залишку напою за вагою пляшки."""


def remaining_volume_ml(weight_g: float, full_weight_g: float, empty_weight_g: float, volume_ml: float) -> float:
    """Повертає залишок напою в мл.

    Вважаємо, що маса рідини лінійно пропорційна її об'єму:
        залишок = (вага - вага_порожньої) / (вага_повної - вага_порожньої) * об'єм
    Результат обмежується діапазоном [0, volume_ml] і округлюється до 0.1 мл.
    """
    if full_weight_g <= empty_weight_g:
        raise ValueError("full_weight_g must be greater than empty_weight_g")
    if volume_ml <= 0:
        raise ValueError("volume_ml must be positive")
    liquid_share = (weight_g - empty_weight_g) / (full_weight_g - empty_weight_g)
    liquid_share = max(0.0, min(1.0, liquid_share))
    return round(liquid_share * volume_ml, 1)


def fill_percent(remaining_ml: float, volume_ml: float) -> float:
    """Відсоток заповненості пляшки, округлений до 0.1."""
    if volume_ml <= 0:
        raise ValueError("volume_ml must be positive")
    return round(remaining_ml / volume_ml * 100, 1)
