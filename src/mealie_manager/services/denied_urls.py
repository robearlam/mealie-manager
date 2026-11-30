"""The URLs the user denied: count and clear (F07)."""

from sqlalchemy.orm import Session

from mealie_manager.db.repositories import DeniedUrlRepository


class DeniedUrlsService:
    """Show how many URLs are denied and forget them all on request."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._denied = DeniedUrlRepository(session)

    def count(self) -> int:
        """How many URLs are denied."""
        return self._denied.count()

    def clear(self) -> int:
        """Forget every denied URL; return how many were removed (F07)."""
        removed = self._denied.clear()
        self._session.commit()
        return removed
