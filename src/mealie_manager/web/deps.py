"""FastAPI dependency providers that read from ``app.state``."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from jinja2 import Environment
from sqlalchemy.orm import Session

from mealie_manager.clients.mealie import MealieClient
from mealie_manager.clock import Clock
from mealie_manager.services.auth import AuthService
from mealie_manager.services.classification import ClassificationService
from mealie_manager.services.denied_urls import DeniedUrlsService
from mealie_manager.services.library import LibraryService
from mealie_manager.services.plan_editing import PlanEditService
from mealie_manager.services.planning import PlanService
from mealie_manager.services.providers import ProviderService
from mealie_manager.services.save import SaveService
from mealie_manager.services.save_guard import SaveGuard
from mealie_manager.services.settings import MealieSettingsService, PlanningSettingsService
from mealie_manager.services.site_rules import SiteRulesService
from mealie_manager.services.suggestion import SuggestionService


def get_db(request: Request) -> Iterator[Session]:
    """Yield one session per request."""
    with request.app.state.session_factory() as session:
        yield session


def get_clock(request: Request) -> Clock:
    clock: Clock = request.app.state.clock
    return clock


def get_templates(request: Request) -> Environment:
    templates: Environment = request.app.state.templates
    return templates


def get_auth_service(db: Annotated[Session, Depends(get_db)]) -> AuthService:
    return AuthService(db)


AuthDep = Annotated[AuthService, Depends(get_auth_service)]


def get_mealie_settings_service(
    db: Annotated[Session, Depends(get_db)], request: Request
) -> MealieSettingsService:
    return MealieSettingsService(
        db, request.app.state.settings.secret_key, request.app.state.mealie_transport
    )


MealieSettingsDep = Annotated[MealieSettingsService, Depends(get_mealie_settings_service)]


def get_planning_settings_service(
    db: Annotated[Session, Depends(get_db)],
) -> PlanningSettingsService:
    return PlanningSettingsService(db)


PlanningSettingsDep = Annotated[PlanningSettingsService, Depends(get_planning_settings_service)]


def get_site_rules_service(db: Annotated[Session, Depends(get_db)]) -> SiteRulesService:
    return SiteRulesService(db)


SiteRulesDep = Annotated[SiteRulesService, Depends(get_site_rules_service)]


def get_provider_service(
    db: Annotated[Session, Depends(get_db)], request: Request
) -> ProviderService:
    return ProviderService(
        db,
        request.app.state.settings.secret_key,
        request.app.state.finder_factory,
        request.app.state.classifier_factory,
    )


ProviderServiceDep = Annotated[ProviderService, Depends(get_provider_service)]


def get_mealie_client(
    settings: MealieSettingsDep, request: Request
) -> Iterator[MealieClient | None]:
    """A client for the saved connection (closed after the request), or None when not connected."""
    connection = settings.connection()
    if connection is None:
        yield None
        return
    with MealieClient(
        connection.base_url, connection.api_key, request.app.state.mealie_transport
    ) as client:
        yield client


def get_plan_service(
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MealieClient | None, Depends(get_mealie_client)],
    clock: Annotated[Clock, Depends(get_clock)],
    providers: Annotated[ProviderService, Depends(get_provider_service)],
) -> PlanService:
    return PlanService(
        db,
        LibraryService(db, client),
        clock,
        client,
        classification=ClassificationService(db, providers, clock),
    )


PlanServiceDep = Annotated[PlanService, Depends(get_plan_service)]


def get_suggestion_service(
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MealieClient | None, Depends(get_mealie_client)],
    providers: Annotated[ProviderService, Depends(get_provider_service)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> SuggestionService | None:
    """The discovery and review service, or None when Mealie is not connected."""
    if client is None:
        return None
    return SuggestionService(
        db,
        client,
        providers,
        LibraryService(db, client),
        SiteRulesService(db),
        clock,
        classification=ClassificationService(db, providers, clock),
    )


SuggestionServiceDep = Annotated[SuggestionService | None, Depends(get_suggestion_service)]


def set_ai_enabled(
    request: Request, providers: Annotated[ProviderService, Depends(get_provider_service)]
) -> None:
    """Record on the request whether AI is on (a provider linked with a model), for the plan
    templates; and the provider's name when it is linked without a model."""
    name = providers.active_display_name()
    request.state.ai_enabled = name is not None
    request.state.ai_provider_name = name
    request.state.ai_model_missing_name = providers.model_missing_display_name()


def get_denied_urls_service(db: Annotated[Session, Depends(get_db)]) -> DeniedUrlsService:
    return DeniedUrlsService(db)


DeniedUrlsDep = Annotated[DeniedUrlsService, Depends(get_denied_urls_service)]


def set_denied_count(request: Request, denied: DeniedUrlsDep) -> None:
    """Record the denied-URL count on the request, for the settings templates."""
    request.state.denied_count = denied.count()


def get_plan_edit_service(
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MealieClient | None, Depends(get_mealie_client)],
    providers: Annotated[ProviderService, Depends(get_provider_service)],
    clock: Annotated[Clock, Depends(get_clock)],
) -> PlanEditService:
    return PlanEditService(
        db,
        LibraryService(db, client),
        client,
        classification=ClassificationService(db, providers, clock),
    )


PlanEditServiceDep = Annotated[PlanEditService, Depends(get_plan_edit_service)]


def get_save_service(
    db: Annotated[Session, Depends(get_db)],
    client: Annotated[MealieClient | None, Depends(get_mealie_client)],
) -> SaveService | None:
    """The save service, or None when Mealie is not connected."""
    return None if client is None else SaveService(db, client)


SaveServiceDep = Annotated[SaveService | None, Depends(get_save_service)]


def get_save_guard(request: Request) -> SaveGuard:
    guard: SaveGuard = request.app.state.save_guard
    return guard


SaveGuardDep = Annotated[SaveGuard, Depends(get_save_guard)]


class LoginRedirect(Exception):  # noqa: N818 - a control-flow signal, not an error
    """Raised by ``require_login``; the app turns it into a redirect."""

    def __init__(self, location: str) -> None:
        super().__init__(location)
        self.location = location


def require_login(request: Request, auth: AuthDep) -> None:
    """Guard: send to /setup before a password exists, to /login without a session."""
    if not auth.is_configured():
        raise LoginRedirect("/setup")
    if not auth.session_is_valid(request.session):
        raise LoginRedirect("/login")
