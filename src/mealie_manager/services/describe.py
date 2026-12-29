"""Read plan settings out of a description in words (F81, ADR-031)."""

import logging
from datetime import date

from mealie_manager.clients.llm.base import LlmError
from mealie_manager.domain.models import PlanDescription
from mealie_manager.services.providers import ProviderService

logger = logging.getLogger(__name__)


def describe_plan(
    providers: ProviderService, description: str, today: date
) -> PlanDescription | None:
    """The settings the AI read, or None when AI is off or the request fails (F81).

    The description is neither stored nor logged; a failure logs only the provider, the model and
    the error class.
    """
    describer = providers.describer()
    if describer is None:
        return None
    try:
        return describer.describe_plan(description, today)
    except LlmError as exc:
        logger.warning(
            "Reading a plan description failed: provider=%s model=%s error=%s",
            providers.linked_name(),
            providers.active_model(),
            type(exc).__name__,
        )
        return None
