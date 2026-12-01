import re
from typing import Any

import pytest

from tests.acceptance.helpers import page, plan_id, post_plan, recipe_id

HX = {"HX-Request": "true"}
SHARED = re.compile(r"^shared-")
TIMES = chr(0xD7)


def _figures(doc: Any) -> tuple[str, str, str]:
    return (
        doc.text("summary-to-buy"),
        doc.text("summary-shared"),
        doc.text("summary-leftovers"),
    )


def _library(fake_mealie: Any) -> None:
    fake_mealie.add_recipe("Chicken stir-fry", ["chicken", "peppers", "rice", "soy sauce"])
    fake_mealie.add_recipe("Pepper fried rice", ["rice", "peppers", "egg", "soy sauce"])


@pytest.mark.parametrize("headers", [{}, HX], ids=["full-page", "htmx"])
def test_clearing_a_slot_refreshes_the_figures(
    logged_in_client: Any, fake_mealie: Any, headers: dict[str, str]
) -> None:
    _library(fake_mealie)
    created = post_plan(logged_in_client, days=2)
    doc = page(created)
    assert _figures(doc) == ("5", "3", "0")
    assert len(doc.matching(SHARED)) == 6

    response = logged_in_client.post(
        doc.one("clear-2026-12-02-dinner").get("action"), headers=headers
    )

    after = page(response)
    assert _figures(after) == ("4", "0", "0")
    assert after.matching(SHARED) == []
    reloaded = page(logged_in_client.get(f"/plans/{plan_id(created)}"))
    assert _figures(reloaded) == ("4", "0", "0")


def test_regenerate_keeps_the_summary_consistent(logged_in_client: Any, fake_mealie: Any) -> None:
    _library(fake_mealie)
    pid = plan_id(post_plan(logged_in_client, days=2))

    response = logged_in_client.post(f"/plans/{pid}/regenerate", headers=HX)

    doc = page(response)
    assert _figures(doc) == ("5", "3", "0")
    assert {e.text for e in doc.matching(SHARED)} >= {f"rice {TIMES}2", f"peppers {TIMES}2"}


def test_swap_updates_the_chips(logged_in_client: Any, fake_mealie: Any) -> None:
    _library(fake_mealie)
    other = fake_mealie.add_recipe("Lamb couscous", ["lamb", "couscous", "mint", "feta"])
    doc = page(post_plan(logged_in_client, days=2))
    assert _figures(doc) == ("5", "3", "0")
    assert doc.text("shared-rice") == f"rice {TIMES}2"
    base = doc.one("swap-2026-12-02-dinner").get("href").removesuffix("/options")

    response = logged_in_client.post(f"{base}/swap", data={"recipe_id": other.id}, headers=HX)

    after = page(response)
    assert _figures(after) == ("8", "0", "0")
    assert after.matching(SHARED) == []
    assert recipe_id(after.one("slot-2026-12-02-dinner")) == other.id
