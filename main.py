import tkinter as tk
from tkinter import ttk

from logger import Logger
from stopwatch import Stopwatch
from timer import Timer

try:
    from ctypes import windll

    windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass

UPDATE_MS = 50  # how often the display refreshes

# Theme palette & typography
BG = "#0f172a"
SURFACE = "#1e293b"
SURFACE_ALT = "#334155"
TEXT = "#f8fafc"
MUTED = "#94a3b8"
ACCENT = "#3b82f6"
ACCENT_HOVER = "#2563eb"
DANGER = "#ef4444"
DANGER_HOVER = "#dc2626"
SUCCESS = "#22c55e"

FONT_UI = ("Segoe UI", 10)
FONT_UI_BOLD = ("Segoe UI", 10, "bold")
FONT_DISPLAY = ("Consolas", 44, "bold")


def formatSeconds(total):
    total = max(0, int(round(total)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Productivity Timer")
        self.resizable(False, False)
        self.configure(bg=BG)
        self.logger = Logger()

        self.mode = "idle"  # "idle", "timer", or "stopwatch"
        self.tickJob = None
        self.timer = None
        self.sw = None
        self.timerDuration = 0

        self.configureStyles()
        self.buildUI()
        self.protocol("WM_DELETE_WINDOW", self.onClose)

    # ------------------------------------------------------------------
    # Styling & Layout
    # ------------------------------------------------------------------
    def configureStyles(self):
        style = ttk.Style(self)
        style.theme_use("clam")

        style.configure("TFrame", background=SURFACE)
        style.configure("TLabel", background=SURFACE, foreground=TEXT, font=FONT_UI)
        style.configure("Muted.TLabel", background=SURFACE, foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Display.TLabel", background=SURFACE, foreground=TEXT, font=FONT_DISPLAY)

        style.configure(
            "TButton",
            background=SURFACE_ALT,
            foreground=TEXT,
            font=FONT_UI_BOLD,
            padding=(16, 8),
            borderwidth=0,
            focusthickness=0,
        )
        style.map("TButton", background=[("active", "#475569")])

        style.configure("Primary.TButton", background=ACCENT, foreground="#ffffff")
        style.map("Primary.TButton", background=[("active", ACCENT_HOVER)])

        style.configure("Danger.TButton", background=DANGER, foreground="#ffffff")
        style.map("Danger.TButton", background=[("active", DANGER_HOVER)])

        style.configure(
            "TEntry",
            fieldbackground=BG,
            foreground=TEXT,
            insertcolor=TEXT,
            borderwidth=0,
            padding=6,
        )

    def buildUI(self):
        container = ttk.Frame(self, padding=24)
        container.pack(padx=16, pady=16, fill="both", expand=True)

        for col in range(3):
            container.columnconfigure(col, weight=1)

        self.statusLabel = ttk.Label(container, text="Set a duration", style="Muted.TLabel")
        self.statusLabel.grid(row=0, column=0, columnspan=3, pady=(0, 4))

        self.displayLabel = ttk.Label(container, text="00:00:00", style="Display.TLabel")
        self.displayLabel.grid(row=1, column=0, columnspan=3, padx=16, pady=(0, 16))

        ttk.Label(container, text="Duration (H:M:S)", style="Muted.TLabel").grid(
            row=2, column=0, columnspan=3, pady=(0, 4)
        )
        self.durationEntry = ttk.Entry(
            container, width=14, justify="center", font=("Consolas", 13, "bold")
        )
        self.durationEntry.insert(0, "0:0:0")
        self.durationEntry.grid(row=3, column=0, columnspan=3, padx=6)
        self.durationEntry.bind("<Return>", lambda _event: self.startSession())

        buttons = [
            ("Start", self.startSession, "Primary.TButton"),
            ("Stop", self.stopSession, "Danger.TButton"),
            ("Reset", self.resetSession, "TButton"),
        ]
        for col, (text, cmd, btnStyle) in enumerate(buttons):
            ttk.Button(container, text=text, command=cmd, style=btnStyle).grid(
                row=4, column=col, padx=6, pady=(20, 0), sticky="ew"
            )

    @staticmethod
    def parseDuration(text):
        """Parse 'H:M:S', '::S', 'M:S', or 'S' into total seconds, or None if invalid."""
        raw = text.strip()
        if not raw:
            return 0
        parts = raw.split(":")
        if len(parts) > 3:
            return None
        parts = ["0"] * (3 - len(parts)) + parts
        values = []
        for part in parts:
            cleaned = part.strip()
            if not cleaned:
                values.append(0)
                continue
            try:
                num = int(cleaned)
            except ValueError:
                return None
            if num < 0:
                return None
            values.append(num)
        h, m, s = values
        return h * 3600 + m * 60 + s

    # ------------------------------------------------------------------
    # Session Lifecycle (Timer -> Stopwatch)
    # ------------------------------------------------------------------
    def startSession(self):
        """Start the countdown timer from the typed duration."""
        if self.mode != "idle":
            return
        duration = self.parseDuration(self.durationEntry.get())
        if duration is None:
            self.statusLabel.config(text="Use H:M:S format", foreground=DANGER)
            return
        if duration <= 0:
            self.statusLabel.config(text="Enter a duration > 0", foreground=DANGER)
            return

        self.timerDuration = duration
        self.timer = Timer(duration)
        self.timer.start()
        self.mode = "timer"
        self.statusLabel.config(text="Timer running...", foreground=ACCENT)
        self.logger.logEvent("Timer Started", duration)
        self.tick()

    def tick(self):
        if self.mode == "timer":
            if self.timer.isFinished():
                self.logger.logEvent("Timer Finished", self.timerDuration)
                self.bell()
                self.sw = Stopwatch()
                self.sw.start(
                    startTime=self.timer.endTime,
                    initialElapsed=self.timerDuration,
                )
                self.mode = "stopwatch"
                self.statusLabel.config(text="Momentum mode — Stopwatch", foreground=SUCCESS)
                self.logger.logEvent("Stopwatch Started")
                self.displayLabel.config(text=formatSeconds(self.sw.elapsed()))
            else:
                self.displayLabel.config(text=formatSeconds(self.timer.remaining()))
        elif self.mode == "stopwatch":
            self.displayLabel.config(text=formatSeconds(self.sw.elapsed()))

        self.tickJob = self.after(UPDATE_MS, self.tick)

    def stopSession(self):
        if self.mode == "idle":
            return
        if self.tickJob is not None:
            self.after_cancel(self.tickJob)
            self.tickJob = None

        if self.mode == "timer":
            self.displayLabel.config(text="00:00:00")
            self.logger.logEvent("Timer Cancelled", self.timerDuration)
        elif self.mode == "stopwatch":
            elapsed = round(self.sw.elapsed())
            self.displayLabel.config(text=formatSeconds(elapsed))
            self.logger.logEvent("Stopwatch Stopped", elapsed)

        self.statusLabel.config(text="Stopped", foreground=MUTED)
        self.mode = "idle"

    def resetSession(self):
        self.stopSession()
        self.displayLabel.config(text="00:00:00")
        self.statusLabel.config(text="Set a duration", foreground=MUTED)

    # ------------------------------------------------------------------
    def onClose(self):
        self.stopSession()
        self.logger.conn.close()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()