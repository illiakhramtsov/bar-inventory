"""Чисті функції бізнес-логіки аналітики (без мережі та кешу — легко тестуються)."""

import math, os
from typing import Any


def shortage_report(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Повертає позиції, де залишок менший за мінімальний запас.

    Позиції без жодного зважування (remaining_ml is None) вважаються невідомими
    і в звіт про дефіцит не потрапляють. Результат відсортований за спаданням дефіциту.
    """
    report = []
    for item in items:
        remaining = item.get("remaining_ml")
        if remaining is None:
            continue
        min_stock = float(item.get("min_stock_ml") or 0)
        if remaining >= min_stock:
            continue
        deficit = round(min_stock - remaining, 1)
        volume = float(item["volume_ml"])
        report.append(
            {
                "id": item["id"],
                "name": item["name"],
                "category": item.get("category", "other"),
                "remaining_ml": remaining,
                "min_stock_ml": min_stock,
                "deficit_ml": deficit,
                "bottles_to_order": math.ceil(deficit / volume),
            }
        )
    report.sort(key=lambda row: row["deficit_ml"], reverse=True)
    return report


def inventory_summary(items: list[dict[str, Any]]) -> dict[str, Any]:
    """Загальна статистика складу бару."""
    counted = [item for item in items if item.get("remaining_ml") is not None]
    total_remaining = round(sum(item["remaining_ml"] for item in counted), 1)
    fill_values = [item["fill_percent"] for item in counted if item.get("fill_percent") is not None]
    average_fill = round(sum(fill_values) / len(fill_values), 1) if fill_values else None

    by_category: dict[str, float] = {}
    for item in counted:
        category = item.get("category", "other")
        by_category[category] = round(by_category.get(category, 0.0) + item["remaining_ml"], 1)

    return {
        "total_items": len(items),
        "counted_items": len(counted),
        "not_counted_items": len(items) - len(counted),
        "items_below_min": len(shortage_report(items)),
        "total_remaining_ml": total_remaining,
        "average_fill_percent": average_fill,
        "remaining_ml_by_category": dict(sorted(by_category.items())),
    }
