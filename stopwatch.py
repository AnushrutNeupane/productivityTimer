import time


class Stopwatch:
    def __init__(self):
        """Initialize the stopwatch with no active start time."""
        self.startTime = None
        self.initialElapsed = 0.0

    def start(self, startTime=None, initialElapsed=0.0):
        """Start tracking elapsed time using monotonic clock, with an optional offset."""
        self.startTime = time.monotonic() if startTime is None else startTime
        self.initialElapsed = initialElapsed

    def elapsed(self):
        """Return total elapsed seconds, or 0.0 if not started."""
        if self.startTime is None:  
            return 0.0
        return self.initialElapsed + (time.monotonic() - self.startTime)