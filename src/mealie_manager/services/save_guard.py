"""Keep two saves of the same plan from running at once (F10)."""

import threading


class SaveGuard:
    """In-process lock per plan id; one uvicorn worker serves the app, so this is enough."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._running: set[int] = set()

    def acquire(self, plan_id: int) -> bool:
        """Mark the plan as being saved; False when a save of it is already running."""
        with self._lock:
            if plan_id in self._running:
                return False
            self._running.add(plan_id)
            return True

    def release(self, plan_id: int) -> None:
        with self._lock:
            self._running.discard(plan_id)
