import time

class Stopwatch: 
    def __init__(self):
        """Initializing the stopwatch, with a 0.0 start time."""
        self.startTime = None

    def start(self):
        """Log when the stopwatch is started, using monotonic to get a more accurate time count."""
        self.startTime = time.monotonic()
        

    def elapsed(self):
        """If there is no start time (the stopwatch isn't started) then return 0, otherwise return the current time (new measurement) minus the logged start time."""
        if self.startTime is None:
            return 0.0
        return time.monotonic() - self.startTime