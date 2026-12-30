import math
import time


class Timer:
    """Countdown timer. Tracks state only: no printing, no sleeping."""

    def __init__(self, duration):
        self.duration = duration  # total length in seconds
        self.endTime = None

    def start(self):
        self.endTime = time.monotonic() + self.duration

    def _secondsLeft(self):
        """Exact seconds left (float), never below 0."""
        if self.endTime is None:
            return self.duration
        return max(0.0, self.endTime - time.monotonic())
    
    def remaining(self):
        """Whole seconds left, rounded up so 00:00:00 only shows when finished."""
        return math.ceil(self._secondsLeft())

    def elapsed(self):
        """Exact seconds elapsed since start(), clamped to [0, duration]."""
        if self.endTime is None:
            return 0.0
        return max(0.0, min(self.duration, self.duration - self._secondsLeft()))

    def isFinished(self):
        return self.endTime is not None and self._secondsLeft() <= 0