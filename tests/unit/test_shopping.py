from datetime import date

from mealie_manager.domain.shopping import shopping_list_name

DASH = chr(0x2013)


def test_list_name_uses_iso_dates_and_an_en_dash() -> None:
    name = shopping_list_name(date(2026, 12, 1), date(2026, 12, 5))
    assert name == f"Mealie Manager 2026-12-01{DASH}2026-12-05"
    assert DASH in name
    assert "-" not in name.replace("2026-12-01", "").replace("2026-12-05", "")


def test_list_name_for_a_one_day_plan_repeats_the_date() -> None:
    day = date(2026, 12, 1)
    assert shopping_list_name(day, day) == f"Mealie Manager 2026-12-01{DASH}2026-12-01"
