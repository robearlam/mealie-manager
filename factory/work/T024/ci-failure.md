# CI failure on PR #15 (T024 Ship), supplied by a human

The CI `validate` job runs the contract tests against a real Mealie v2.8.0, with `MEALIE_TEST_REQUIRED=1`. Locally, the contract tests skip unless `MEALIE_TEST_URL` is set, so `factory/validate all` passes locally.

Failure:

```
tests/contract/test_mealie_save.py::test_delete_mealplan_entry_removes_it_and_a_second_delete_is_a_404
    entry_id = client.create_mealplan_entry(DAY, "dinner", recipe_id=recipe_id)
>   assert entry_id is not None
E   assert None is not None
tests/contract/test_mealie_save.py:42: AssertionError
```

Root cause, confirmed against a real Mealie v2.8.0: `POST /api/households/mealplans` returns 201 with **`"id": 1`, an integer, not a string**. `create_mealplan_entry` does `_optional_str(reply.get("id"))`, which turns an int into None.

Fix: accept an int (not a bool) or a non-empty str id, and return it as a `str`. Make `FakeMealie` return integer meal-plan ids, like real Mealie, so the unit and integration tests catch this. Add a unit test for an integer id.
