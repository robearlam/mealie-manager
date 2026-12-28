"""Weighted ingredient reuse, the planner's objective and the plan page's figure (C5). Pure."""

from collections import Counter
from collections.abc import Collection, Iterable, Mapping


def name_weights(recipes: Iterable[Mapping[str, int]]) -> dict[str, int]:
    """Max weight seen per name over the given resolved recipes: one weight per planning call."""
    weights: dict[str, int] = {}
    for resolved in recipes:
        for name, weight in resolved.items():
            if weight > weights.get(name, 0):
                weights[name] = weight
    return weights


def reuse_score(recipes: Iterable[Collection[str]], weights: Mapping[str, int]) -> int:
    """Sum of ``(k - 1) * weight`` over names used by ``k`` cooked recipes (C5).

    ``recipes`` holds the resolved names of each cooked slot; a recipe cooked twice appears twice.
    """
    uses: Counter[str] = Counter()
    for names in recipes:
        uses.update(set(names))
    return sum((k - 1) * weights.get(name, 1) for name, k in uses.items())


def reuse_with_each(
    others: Iterable[Collection[str]],
    candidates: Mapping[str, Collection[str]],
    weights: Mapping[str, int],
) -> dict[str, int]:
    """Per candidate id, ``reuse_score`` of the other cooked recipes plus that candidate."""
    kept = list(others)
    return {
        recipe_id: reuse_score([*kept, names], weights) for recipe_id, names in candidates.items()
    }
