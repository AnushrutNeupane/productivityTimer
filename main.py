import tkinter as tk
from tkinter import ttk

from logger import Logger
from stopwatch import Stopwatch
from timer import Timer

UPDATE_MS = 50  # how often the display refreshes

# TODO: add a timer-to-stopwatch transition so when a timer finishes, it smoothly becomes a stopwatch.


def formatSeconds(total):
    total = max(0, int(round(total)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Clock")
        self.resizable(False, False)
        self.logger = Logger()

        # Stopwatch state
        self.sw = None
        self.swJob = None

        # Timer state
        self.timer = None
        self.timerJob = None
        self.timerDuration = 0

        notebook = ttk.Notebook(self)
        notebook.pack(padx=10, pady=10)

        self.stopwatchTab = ttk.Frame(notebook)
        self.timerTab = ttk.Frame(notebook)
        notebook.add(self.stopwatchTab, text="Stopwatch")
        notebook.add(self.timerTab, text="Timer")

        self.buildStopwatchTab()
        self.buildTimerTab()

        self.protocol("WM_DELETE_WINDOW", self.onClose)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def buildStopwatchTab(self):
        self.swLabel = ttk.Label(
            self.stopwatchTab, text="00:00:00", font=("Consolas", 36)
        )
        self.swLabel.grid(row=0, column=0, columnspan=3, padx=20, pady=15)

        buttons = [
            ("Start", self.startStopwatch),
            ("Stop", self.stopStopwatch),
            ("Reset", self.resetStopwatch),
        ]
        for col, (text, cmd) in enumerate(buttons):
            ttk.Button(self.stopwatchTab, text=text, command=cmd).grid(
                row=1, column=col, padx=5, pady=(0, 15)
            )

    def buildTimerTab(self):
        self.timerLabel = ttk.Label(
            self.timerTab, text="00:00:00", font=("Consolas", 36)
        )
        self.timerLabel.grid(row=0, column=0, columnspan=3, padx=20, pady=15)

        self.hourBox = self.makeSpinbox(0, 99, column=0, label="Hours")
        self.minBox = self.makeSpinbox(0, 59, column=1, label="Minutes")
        self.secBox = self.makeSpinbox(0, 59, column=2, label="Seconds")

        buttons = [
            ("Start", self.startTimer),
            ("Cancel", self.cancelTimer),
        ]
        for col, (text, cmd) in enumerate(buttons):
            ttk.Button(self.timerTab, text=text, command=cmd).grid(
                row=3, column=col, padx=5, pady=15
            )

    def makeSpinbox(self, low, high, column, label):
        ttk.Label(self.timerTab, text=label).grid(row=1, column=column)
        box = ttk.Spinbox(self.timerTab, from_=low, to=high, width=5, justify="center")
        box.set(0)
        box.grid(row=2, column=column, padx=5)
        return box

    @staticmethod
    def readBox(box):
        """Read the box as an int, treating a blank or invalid value as 0."""
        try:
            return max(0, int(box.get()))
        except ValueError:
            return 0

    # ------------------------------------------------------------------
    # Stopwatch
    # ------------------------------------------------------------------
    def startStopwatch(self):
        if self.swJob is not None:  # already running
            return
        self.sw = Stopwatch()
        self.sw.start()
        self.logger.logEvent("Stopwatch Started")
        self.tickStopwatch()

    def tickStopwatch(self):
        self.swLabel.config(text=formatSeconds(self.sw.elapsed()))
        # Schedule the next update instead of looping, so the window stays responsive
        self.swJob = self.after(UPDATE_MS, self.tickStopwatch)

    def stopStopwatch(self):
        if self.swJob is None:  # not running
            return
        self.after_cancel(self.swJob)
        self.swJob = None
        elapsed = round(self.sw.elapsed())
        self.swLabel.config(text=formatSeconds(elapsed))
        self.logger.logEvent("Stopwatch Stopped", elapsed)

    def resetStopwatch(self):
        self.stopStopwatch()
        self.swLabel.config(text="00:00:00")

    # ------------------------------------------------------------------
    # Timer
    # ------------------------------------------------------------------
    def startTimer(self):
        """Start a countdown timer from the spinbox values."""
        if self.timerJob is not None:  # already running
            return
        duration = (
            self.readBox(self.hourBox) * 3600
            + self.readBox(self.minBox) * 60
            + self.readBox(self.secBox)
        )
        if duration <= 0:
            return
        self.timerDuration = duration
        self.timer = Timer(duration)
        self.timer.start()
        self.logger.logEvent("Timer Started", duration)
        self.tickTimer()

    def tickTimer(self):
        if self.timer.isFinished():
            self.timerJob = None
            self.timerLabel.config(text="00:00:00")
            self.logger.logEvent("Timer Finished", self.timerDuration)
            self.bell()  # system beep
            return
        self.timerLabel.config(text=formatSeconds(self.timer.remaining()))
        self.timerJob = self.after(UPDATE_MS, self.tickTimer)

    def cancelTimer(self):
        if self.timerJob is None:
            return
        self.after_cancel(self.timerJob)
        self.timerJob = None
        self.timerLabel.config(text="00:00:00")
        self.logger.logEvent("Timer Cancelled", self.timerDuration)

    # ------------------------------------------------------------------
    def onClose(self):
        self.stopStopwatch()
        self.cancelTimer()
        self.logger.conn.close()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()