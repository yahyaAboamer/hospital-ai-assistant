"""Usage limits, so a public demo cannot run up the API bill."""

import os
import threading
from collections import Counter
from datetime import datetime, timezone

MAX_QUESTION_CHARS = 500
QUESTIONS_PER_VISIT = int(os.getenv("QUESTIONS_PER_VISIT", "15"))
QUESTIONS_PER_ADDRESS = int(os.getenv("QUESTIONS_PER_ADDRESS", "40"))  # higher: an office can share one address
QUESTIONS_PER_DAY = int(os.getenv("QUESTIONS_PER_DAY", "150"))


class DailyLimit:
    """Counts today's questions, in total and per network address.

    Refreshing the page does not reset it. Kept in memory only, so it restarts with the app.
    """

    def __init__(self, total: int = QUESTIONS_PER_DAY, per_address: int = QUESTIONS_PER_ADDRESS):
        self.total = total
        self.per_address = per_address
        self.used: Counter[str] = Counter()
        self.day = None
        self._lock = threading.Lock()

    def take(self, address: str) -> bool:
        """Use one question. Returns False when this address or the whole demo has none left today."""
        with self._lock:
            today = datetime.now(timezone.utc).date()
            if today != self.day:
                self.day = today
                self.used.clear()
            if self.used[address] >= self.per_address or self.used.total() >= self.total:
                return False
            self.used[address] += 1
            return True
