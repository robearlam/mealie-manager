"""How a plan run reports its steps (PRD 005 N1, ADR-015).

This module imports no service, so planning, classification and suggestion can use it.
"""

from enum import StrEnum
from typing import Protocol


class RunStep(StrEnum):
    """The steps of a run, in the order they are shown."""

    READ = "read"
    SORT = "sort"
    BUILD = "build"
    SEARCH = "search"
    CHECK = "check"


class StepState(StrEnum):
    WAITING = "waiting"
    RUNNING = "running"
    DONE = "done"
    SKIPPED = "skipped"
    WARNING = "warning"
    FAILED = "failed"


class ProgressReporter(Protocol):
    def start(self, step: RunStep) -> None: ...

    def done(self, step: RunStep) -> None:
        """Mark the step done; a step with a warning keeps it."""
        ...

    def skip(self, step: RunStep) -> None: ...

    def warn(self, step: RunStep, message: str) -> None: ...

    def found(self, count: int, target: int) -> None: ...

    def planned(self, plan_id: int) -> None: ...


class NullReporter:
    """Report nothing."""

    def start(self, step: RunStep) -> None:
        return None

    def done(self, step: RunStep) -> None:
        return None

    def skip(self, step: RunStep) -> None:
        return None

    def warn(self, step: RunStep, message: str) -> None:
        return None

    def found(self, count: int, target: int) -> None:
        return None

    def planned(self, plan_id: int) -> None:
        return None


NO_PROGRESS: ProgressReporter = NullReporter()
