import pytest

from mealie_manager.domain.levels import (
    Level,
    LevelSource,
    MeasureLevel,
    Preference,
    RecipeLevels,
    ai_levels,
    ai_only,
    calorie_level,
    first_number,
    level_record,
    mealie_levels,
    merge_levels,
    poorly_matches,
    preference_points,
    protein_level,
    recorded_levels,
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


def test_ai_levels_count_exact_level_words_only() -> None:
    assert ai_levels("low", "medium", "high") == RecipeLevels(
        calorie=MeasureLevel(Level.LOW, LevelSource.AI),
        protein=MeasureLevel(Level.MEDIUM, LevelSource.AI),
        cost=MeasureLevel(Level.HIGH, LevelSource.AI),
    )
    assert ai_levels("Low", "very low", " high") == RecipeLevels()
    assert ai_levels(1, None, ["low"]) == RecipeLevels()


def test_merged_levels_keep_mealies_figure_and_fill_the_gaps_from_the_ai() -> None:
    merged = merge_levels(mealie_levels("700", None), ai_levels("low", "high", "low"))
    assert merged == RecipeLevels(
        calorie=MeasureLevel(Level.HIGH, LevelSource.MEALIE),
        protein=MeasureLevel(Level.HIGH, LevelSource.AI),
        cost=MeasureLevel(Level.LOW, LevelSource.AI),
    )
    assert merge_levels(RecipeLevels(), RecipeLevels()) == RecipeLevels()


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


@pytest.mark.parametrize(
    ("preference", "levels", "poor"),
    [
        (Preference.LOWER_CALORIE, ai_levels("high", None, None), True),
        (Preference.LOWER_CALORIE, ai_levels("medium", None, None), False),
        (Preference.LOWER_CALORIE, ai_levels("low", "low", "high"), False),
        (Preference.HIGHER_PROTEIN, ai_levels(None, "low", None), True),
        (Preference.HIGHER_PROTEIN, ai_levels(None, "medium", None), False),
        (Preference.LOWER_COST, ai_levels(None, None, "high"), True),
        (Preference.LOWER_COST, ai_levels(None, None, "medium"), False),
        (Preference.LOWER_COST, RecipeLevels(), False),
    ],
)
def test_poorly_matches_only_at_the_wrong_end(
    preference: Preference, levels: RecipeLevels, poor: bool
) -> None:
    assert poorly_matches(levels, (preference,)) is poor


def test_one_wrong_end_among_several_preferences_is_a_poor_match() -> None:
    levels = ai_levels("low", "high", "high")
    assert poorly_matches(levels, tuple(Preference))
    assert not poorly_matches(levels, (Preference.LOWER_CALORIE, Preference.HIGHER_PROTEIN))
    assert not poorly_matches(levels, ())


def test_recorded_levels_reads_back_a_level_record() -> None:
    levels = merge_levels(mealie_levels("350 kcal", None), ai_levels("high", None, "low"))
    assert recorded_levels(level_record(levels)) == levels
    assert recorded_levels({}) == RecipeLevels()


def test_ai_only_drops_mealies_measures() -> None:
    levels = merge_levels(mealie_levels("350 kcal", None), ai_levels(None, "high", "low"))
    assert ai_only(levels) == ai_levels(None, "high", "low")
    assert ai_only(mealie_levels("350 kcal", "32 g")) == RecipeLevels()


def test_level_record_holds_known_measures_only() -> None:
    levels = merge_levels(mealie_levels("350 kcal", None), ai_levels("high", None, "low"))
    assert level_record(levels) == {
        "calorie": {"level": "low", "source": "mealie"},
        "cost": {"level": "low", "source": "ai"},
    }
    assert level_record(RecipeLevels()) == {}
