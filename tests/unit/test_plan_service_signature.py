import inspect
from typing import Any

import pytest

from mealie_manager.services.planning import PlanService


def test_client_is_a_required_argument() -> None:
    parameter = inspect.signature(PlanService.__init__).parameters["client"]
    assert parameter.default is inspect.Parameter.empty


def test_constructing_without_a_client_is_a_type_error() -> None:
    args: tuple[Any, ...] = (None, None, None)
    with pytest.raises(TypeError):
        PlanService(*args)
