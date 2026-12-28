import pytest

from mealie_manager.domain.levels import (
    Level,
    LevelSource,
    MeasureLevel,
    Preference,
    RecipeLevels,
    calorie_level,
    first_number,
    mealie_levels,
    preference_points,
    protein_level,
    stored_levels,
)


@pytest.mark.parametrize(
    ("text", "number"),
    [
        ("1,200 kcal", 1200.0),
        ("412 kcal", 412.0),
        ("31.5 g", 31.5),
        ("about 12,5 g", 12.0),
        ("n/a", None),
        ("", None),
        (None, None),
    ],
)
def test_first_number(text: str | None, number: float | None) -> None:
    assert first_number(text) == number


@pytest.mark.parametrize(
    ("text", "level"),
    [
        ("400", Level.LOW),
        ("401", Level.MEDIUM),
        ("650 kcal", Level.MEDIUM),
        ("651 kcal", Level.HIGH),
        ("1,200 kcal", Level.HIGH),
        ("n/a", None),
        (None, None),
    ],
)
def test_calorie_level(text: str | None, level: Level | None) -> None:
    assert calorie_level(text) is level


@pytest.mark.parametrize(
    ("text", "level"),
    [
        ("25 g", Level.HIGH),
        ("24.9 g", Level.MEDIUM),
        ("10 g", Level.MEDIUM),
        ("9 g", Level.LOW),
        ("", None),
    ],
)
def test_protein_level(text: str, level: Level | None) -> None:
    assert protein_level(text) is level


def test_mealie_and_stored_levels_carry_their_source() -> None:
    expected = RecipeLevels(
        calorie=MeasureLevel(Level.LOW, LevelSource.MEALIE),
        protein=MeasureLevel(Level.HIGH, LevelSource.MEALIE),
    )
    assert mealie_levels("350 kcal", "32 g") == expected
    assert stored_levels("low", "high") == expected
    assert mealie_levels(None, "n/a") == RecipeLevels()
    assert stored_levels(None, None) == RecipeLevels()


@pytest.mark.parametrize("source", list(LevelSource))
@pytest.mark.parametrize(
    ("preference", "field", "wanted", "unwanted"),
    [
        (Preference.LOWER_CALORIE, "calorie", Level.LOW, Level.HIGH),
        (Preference.HIGHER_PROTEIN, "protein", Level.HIGH, Level.LOW),
        (Preference.LOWER_COST, "cost", Level.LOW, Level.HIGH),
    ],
)
def test_points_per_level(
    source: LevelSource, preference: Preference, field: str, wanted: Level, unwanted: Level
) -> None:
    def points(level: Level) -> int:
        levels = RecipeLevels(**{field: MeasureLevel(level, source)})
        return preference_points(levels, [preference])

    assert (points(wanted), points(Level.MEDIUM), points(unwanted)) == (2, 1, 0)
    assert preference_points(RecipeLevels(), [preference]) == 1


def test_points_are_summed_and_none_without_preferences() -> None:
    levels = mealie_levels("350 kcal", "15 g")
    assert preference_points(levels, list(Preference)) == 2 + 1 + 1
    assert preference_points(levels, []) == 0
