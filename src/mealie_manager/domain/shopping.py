"""Shopping-list naming (F10)."""

from datetime import date

EN_DASH = chr(0x2013)


def shopping_list_name(start: date, end: date) -> str:
    """Name of the list a save creates: ``Mealie Manager <start> <en dash> <end>`` (F10)."""
    return f"Mealie Manager {start.isoformat()}{EN_DASH}{end.isoformat()}"
