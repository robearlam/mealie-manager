"""Form input models. Messages are raised verbatim so tests can assert the exact text."""

from pydantic import BaseModel, ValidationError, field_validator, model_validator
from pydantic_core import PydanticCustomError

from mealie_manager.web.messages import (
    ENTER_MEALIE_URL,
    PASSWORD_REQUIRED,
    PASSWORDS_DONT_MATCH,
    URL_MUST_BE_HTTP,
)


class SetupForm(BaseModel):
    password: str = ""
    password_confirm: str = ""

    @model_validator(mode="after")
    def _check(self) -> "SetupForm":
        if not self.password:
            raise PydanticCustomError("password_required", PASSWORD_REQUIRED)
        if self.password != self.password_confirm:
            raise PydanticCustomError("password_mismatch", PASSWORDS_DONT_MATCH)
        return self


class LoginForm(BaseModel):
    password: str = ""


class MealieForm(BaseModel):
    """Mealie connection fields. A blank key is allowed: the service may use the stored one."""

    base_url: str = ""
    api_key: str = ""

    @field_validator("base_url")
    @classmethod
    def _normalise_url(cls, value: str) -> str:
        url = value.strip()
        if not url:
            raise PydanticCustomError("mealie_url_required", ENTER_MEALIE_URL)
        if not url.lower().startswith(("http://", "https://")):
            raise PydanticCustomError("mealie_url_scheme", URL_MUST_BE_HTTP)
        return url.rstrip("/")

    @field_validator("api_key")
    @classmethod
    def _strip_key(cls, value: str) -> str:
        return value.strip()


_FIELD_ERRORS = {
    "password_required": ("password", PASSWORD_REQUIRED),
    "password_mismatch": ("password_confirm", PASSWORDS_DONT_MATCH),
    "mealie_url_required": ("base_url", ENTER_MEALIE_URL),
    "mealie_url_scheme": ("base_url", URL_MUST_BE_HTTP),
}


def field_errors(error: ValidationError) -> dict[str, str]:
    """Map a form validation error to the field it belongs to."""
    messages: dict[str, str] = {}
    for item in error.errors():
        mapped = _FIELD_ERRORS.get(item["type"])
        if mapped is not None:
            messages[mapped[0]] = mapped[1]
    return messages
