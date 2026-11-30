from mealie_manager.clients.llm.base import parse_recipe_urls

RECIPE = """Lentil Soup
Ingredients: 1 cup lentils, 2 carrots, 1 onion
Method: Simmer everything for 30 minutes and serve warm."""


def test_bare_json() -> None:
    assert parse_recipe_urls('{"urls": ["https://a.test/r", "http://b.test/x"]}') == [
        "https://a.test/r",
        "http://b.test/x",
    ]


def test_fenced_json_with_prose() -> None:
    reply = 'Here you go:\n```json\n{"urls": ["https://a.test/r"]}\n```\nEnjoy!'
    assert parse_recipe_urls(reply) == ["https://a.test/r"]


def test_json_inside_prose_without_fence() -> None:
    reply = 'Sure. {"urls": ["https://a.test/r"]} Hope that helps.'
    assert parse_recipe_urls(reply) == ["https://a.test/r"]


def test_empty_urls_list_does_not_fall_back_to_regex() -> None:
    reply = 'Nothing from https://a.test/r fits. {"urls": []}'
    assert parse_recipe_urls(reply) == []


def test_non_string_and_non_http_items_are_dropped() -> None:
    reply = (
        '{"urls": [1, null, "ftp://a.test/x", "javascript:alert(1)", '
        '"https://ok.test/r", {"u": "https://no.test"}]}'
    )
    assert parse_recipe_urls(reply) == ["https://ok.test/r"]


def test_prose_urls_lose_trailing_punctuation() -> None:
    reply = "Try https://a.test/r1, then (https://b.test/r2). Also https://c.test/r3!"
    assert parse_recipe_urls(reply) == [
        "https://a.test/r1",
        "https://b.test/r2",
        "https://c.test/r3",
    ]


def test_duplicates_removed_in_order() -> None:
    reply = "https://a.test/1 https://b.test/2 https://a.test/1"
    assert parse_recipe_urls(reply) == ["https://a.test/1", "https://b.test/2"]
    assert parse_recipe_urls('{"urls": ["https://a.test/1", "https://a.test/1"]}') == [
        "https://a.test/1"
    ]


def test_recipe_text_without_url_gives_empty_list() -> None:
    assert parse_recipe_urls(RECIPE) == []
    assert parse_recipe_urls("") == []


def test_recipe_text_with_one_url_returns_only_the_url() -> None:
    result = parse_recipe_urls(f"{RECIPE}\nSource: https://a.test/lentil-soup")
    assert result == ["https://a.test/lentil-soup"]


def test_malformed_json_falls_back_to_regex() -> None:
    reply = '{"urls": ["https://a.test/r", ]'
    assert parse_recipe_urls(reply) == ["https://a.test/r"]


def test_json_without_urls_list_falls_back_to_regex() -> None:
    reply = '{"links": ["x"]} see https://a.test/r'
    assert parse_recipe_urls(reply) == ["https://a.test/r"]
