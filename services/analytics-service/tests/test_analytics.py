"""Юніт-тести бізнес-логіки аналітики."""

from app.analytics import inventory_summary, shortage_report
from tests.conftest import SAMPLE_ITEMS


def test_shortage_report_contains_only_items_below_min():
    report = shortage_report(SAMPLE_ITEMS)
    assert [row["name"] for row in report] == ["Finlandia 0.5", "Jameson 0.7"]


def test_shortage_report_sorted_by_deficit_and_bottles_calculated():
    report = shortage_report(SAMPLE_ITEMS)
    finlandia, jameson = report
    assert finlandia["deficit_ml"] == 175.5
    assert finlandia["bottles_to_order"] == 1
    assert jameson["deficit_ml"] == 45.5
    assert jameson["bottles_to_order"] == 1


def test_bottles_to_order_rounds_up():
    items = [{"id": 1, "name": "X", "volume_ml": 500, "min_stock_ml": 1200, "remaining_ml": 100}]
    assert shortage_report(items)[0]["bottles_to_order"] == 3  # дефіцит 1100 мл / 500 мл


def test_item_exactly_at_min_is_not_shortage():
    items = [{"id": 1, "name": "X", "volume_ml": 500, "min_stock_ml": 200, "remaining_ml": 200}]
    assert shortage_report(items) == []


def test_shortage_report_empty_input():
    assert shortage_report([]) == []


def test_summary():
    summary = inventory_summary(SAMPLE_ITEMS)
    assert summary == {
        "total_items": 4,
        "counted_items": 3,
        "not_counted_items": 1,
        "items_below_min": 2,
        "total_remaining_ml": 1213.2,
        "average_fill_percent": 46.6,
        "remaining_ml_by_category": {"rum": 884.2, "vodka": 74.5, "whiskey": 254.5},
    }


def test_summary_empty():
    summary = inventory_summary([])
    assert summary["total_items"] == 0
    assert summary["average_fill_percent"] is None
    assert summary["remaining_ml_by_category"] == {}
