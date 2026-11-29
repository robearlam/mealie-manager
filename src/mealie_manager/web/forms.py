"""Form input models. Messages are raised verbatim so tests can assert the exact text."""

from pydantic import BaseModel, ValidationError, model_validator
from pydantic_core import PydanticCustomError

from mealie_manager.web.messages import PASSWORD_REQUIRED, PASSWORDS_DONT_MATCH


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


def field_errors(error: ValidationError) -> dict[str, str]:
    """Map a setup-form validation error to the field it belongs to."""
    messages: dict[str, str] = {}
    for item in error.errors():
        if item["type"] == "password_required":
            messages["password"] = PASSWORD_REQUIRED
        elif item["type"] == "password_mismatch":
            messages["password_confirm"] = PASSWORDS_DONT_MATCH
    return messages
