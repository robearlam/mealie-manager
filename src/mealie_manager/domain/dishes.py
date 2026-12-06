"""Dish names: the normal form of the short name the AI gives a recipe title (ADR-020, ADR-023)."""

MAX_DISH_NAME = 80


def normalise_dish(value: object) -> str | None:
    """Trimmed, lower-case, single-spaced name of 1 to 80 printable characters, else None."""
    if not isinstance(value, str):
        return None
    name = " ".join(value.lower().split())
    if not 1 <= len(name) <= MAX_DISH_NAME or not name.isprintable():
        return None
    return name
