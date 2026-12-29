"""Usage limits, so a public demo cannot run up the API bill."""

import os
import threading
from datetime import datetime, timezone

MAX_QUESTION_CHARS = 500
QUESTIONS_PER_VISIT = int(os.getenv("QUESTIONS_PER_VISIT", "15"))
QUESTIONS_PER_DAY = int(os.getenv("QUESTIONS_PER_DAY", "150"))


class DailyLimit:
    """Counts questions from all visitors. Kept in memory, so it restarts with the app."""

    def __init__(self, limit: int = QUESTIONS_PER_DAY):
        self.limit = limit
        self.used = 0
        self.day = None
        self._lock = threading.Lock()

    def take(self) -> bool:
        """Use one question. Returns False when today's allowance is gone."""
        with self._lock:
            today = datetime.now(timezone.utc).date()
            if today != self.day:
                self.day, self.used = today, 0
            if self.used >= self.limit:
                return False
            self.used += 1
            return True
