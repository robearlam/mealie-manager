from tests.contract.gate import contract_gate


def test_runs_when_url_is_set() -> None:
    assert contract_gate({"MEALIE_TEST_URL": "http://mealie:9000"}) == "run"
    assert contract_gate({"MEALIE_TEST_URL": "http://m", "MEALIE_TEST_REQUIRED": "1"}) == "run"


def test_skips_without_url() -> None:
    assert contract_gate({}) == "skip"
    assert contract_gate({"MEALIE_TEST_URL": "", "MEALIE_TEST_REQUIRED": "0"}) == "skip"


def test_fails_without_url_when_required() -> None:
    assert contract_gate({"MEALIE_TEST_REQUIRED": "1"}) == "fail"
