"""The site allow and deny lists (F08)."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from mealie_manager.db.repositories import SiteRuleRepository
from mealie_manager.domain.domains import domain_matches, normalise_domain
from mealie_manager.domain.models import SiteRuleKind


@dataclass(frozen=True, slots=True)
class SiteRuleEntry:
    domain: str
    rule: SiteRuleKind


class InvalidSiteRuleError(ValueError):
    """Raised for a bad domain or rule; ``field`` is ``domain`` or ``rule``."""

    def __init__(self, field: str) -> None:
        super().__init__(field)
        self.field = field


class SiteRulesService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = SiteRuleRepository(session)

    def list(self) -> list[SiteRuleEntry]:
        """Every entry, ordered by domain."""
        return [SiteRuleEntry(row.domain, SiteRuleKind(row.rule)) for row in self._repo.all()]

    def add(self, domain: str, rule: str) -> SiteRuleEntry:
        """Put a domain on a list, moving it if it is on the other (F08)."""
        normalised = normalise_domain(domain)
        if normalised is None:
            raise InvalidSiteRuleError("domain")
        try:
            kind = SiteRuleKind(rule)
        except ValueError:
            raise InvalidSiteRuleError("rule") from None
        self._repo.set(normalised, kind.value)
        self._session.commit()
        return SiteRuleEntry(normalised, kind)

    def remove(self, domain: str) -> None:
        """Take a domain off its list; unknown or invalid domains are ignored."""
        normalised = normalise_domain(domain)
        if normalised is None:
            return
        self._repo.delete(normalised)
        self._session.commit()

    def rule_for(self, host: str) -> SiteRuleKind | None:
        """The rule of the most specific entry matching ``host`` (F08)."""
        name = host.strip().lower().rstrip(".")
        if name.count(":") == 1:
            name = name.split(":", 1)[0]
        matches = [e for e in self.list() if domain_matches(e.domain, name)]
        if not matches:
            return None
        return max(matches, key=lambda e: len(e.domain)).rule
