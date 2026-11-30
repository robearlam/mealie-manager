from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from mealie_manager.db.session import make_engine, make_session_factory, run_migrations
from mealie_manager.domain.models import SiteRuleKind
from mealie_manager.services.site_rules import InvalidSiteRuleError, SiteRulesService


@pytest.fixture
def session(tmp_path: Path) -> Iterator[Session]:
    path = tmp_path / "t.db"
    run_migrations(path)
    with make_session_factory(make_engine(path))() as db:
        yield db


@pytest.fixture
def service(session: Session) -> SiteRulesService:
    return SiteRulesService(session)


def test_add_normalises_and_lists(service: SiteRulesService) -> None:
    entry = service.add("WWW.BBCGoodFood.com", "allow")
    assert (entry.domain, entry.rule) == ("bbcgoodfood.com", SiteRuleKind.ALLOW)
    assert [(e.domain, e.rule) for e in service.list()] == [("bbcgoodfood.com", SiteRuleKind.ALLOW)]


def test_list_is_ordered_by_domain(service: SiteRulesService) -> None:
    service.add("b.com", "deny")
    service.add("a.com", "allow")
    assert [e.domain for e in service.list()] == ["a.com", "b.com"]


def test_adding_to_other_list_moves_the_domain(service: SiteRulesService) -> None:
    service.add("example.com", "allow")
    service.add("example.com", "deny")
    entries = service.list()
    assert len(entries) == 1
    assert entries[0].rule is SiteRuleKind.DENY


def test_remove(service: SiteRulesService) -> None:
    service.add("example.com", "allow")
    service.remove("WWW.example.com")
    assert service.list() == []


def test_remove_unknown_or_invalid_is_a_no_op(service: SiteRulesService) -> None:
    service.add("example.com", "allow")
    service.remove("other.com")
    service.remove("not a domain")
    assert len(service.list()) == 1


def test_add_invalid_domain(service: SiteRulesService) -> None:
    with pytest.raises(InvalidSiteRuleError) as info:
        service.add("https://x.com", "allow")
    assert info.value.field == "domain"
    assert service.list() == []


def test_add_invalid_rule(service: SiteRulesService) -> None:
    with pytest.raises(InvalidSiteRuleError) as info:
        service.add("x.com", "maybe")
    assert info.value.field == "rule"
    assert service.list() == []


def test_rule_for_exact_and_subdomain(service: SiteRulesService) -> None:
    service.add("bbcgoodfood.com", "allow")
    assert service.rule_for("bbcgoodfood.com") is SiteRuleKind.ALLOW
    assert service.rule_for("www.bbcgoodfood.com") is SiteRuleKind.ALLOW


def test_rule_for_lookalike_and_empty_list(service: SiteRulesService) -> None:
    assert service.rule_for("bbcgoodfood.com") is None
    service.add("bbcgoodfood.com", "allow")
    assert service.rule_for("notbbcgoodfood.com") is None
    assert service.rule_for("bbcgoodfood.com.evil.net") is None


def test_rule_for_longest_entry_wins(service: SiteRulesService) -> None:
    service.add("bbcgoodfood.com", "allow")
    service.add("recipes.bbcgoodfood.com", "deny")
    assert service.rule_for("recipes.bbcgoodfood.com") is SiteRuleKind.DENY
    assert service.rule_for("x.recipes.bbcgoodfood.com") is SiteRuleKind.DENY
    assert service.rule_for("www.bbcgoodfood.com") is SiteRuleKind.ALLOW


def test_rule_for_ignores_case_port_and_trailing_dot(service: SiteRulesService) -> None:
    service.add("example.com", "deny")
    assert service.rule_for("WWW.Example.COM:8080") is SiteRuleKind.DENY
    assert service.rule_for("example.com.") is SiteRuleKind.DENY
