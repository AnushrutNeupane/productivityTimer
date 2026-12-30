import customtkinter as ctk

from logger import Logger
from stats import StatsWindow
from stopwatch import Stopwatch
from timer import Timer

UPDATE_MS = 50  # how often the display refreshes

# Adaptive (light, dark) color pairs for system theme support
BG = ("#f1f5f9", "#0f172a")
SURFACE = ("#ffffff", "#1e293b")
TEXT = ("#0f172a", "#f8fafc")
MUTED = ("#64748b", "#94a3b8")
ENTRY_BORDER = ("#cbd5e1", "#334155")

ACCENT = ("#2563eb", "#3b82f6")
ACCENT_HOVER = ("#1d4ed8", "#2563eb")
DANGER = ("#dc2626", "#ef4444")
DANGER_HOVER = ("#b91c1c", "#dc2626")
SECONDARY = ("#e2e8f0", "#334155")
SECONDARY_HOVER = ("#cbd5e1", "#475569")
SUCCESS = ("#16a34a", "#22c55e")


def formatSeconds(total):
    total = max(0, int(round(total)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}"


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("system")

        self.title("Productivity Timer")
        self.resizable(False, False)
        self.configure(fg_color=BG)
        self.logger = Logger()

        self.mode = "idle"  # "idle", "timer", or "stopwatch"
        self.tickJob = None
        self.timer = None
        self.sw = None
        self.timerDuration = 0
        self.statsWindow = None

        self.buildUI()
        self.protocol("WM_DELETE_WINDOW", self.onClose)

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------
    def buildUI(self):
        card = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=16)
        card.pack(padx=18, pady=18, fill="both", expand=True)

        for col in range(3):
            card.columnconfigure(col, weight=1)

        self.statusLabel = ctk.CTkLabel(
            card,
            text="Click time to edit (H:M:S)",
            text_color=MUTED,
            font=ctk.CTkFont(family="Segoe UI", size=12),
        )
        self.statusLabel.grid(row=0, column=0, columnspan=3, padx=24, pady=(20, 6))

        self.displayVar = ctk.StringVar(value="00:00:00")
        self.displayEntry = ctk.CTkEntry(
            card,
            textvariable=self.displayVar,
            width=260,
            height=68,
            justify="center",
            corner_radius=12,
            fg_color="transparent",
            border_width=0,
            border_color=ENTRY_BORDER,
            text_color=TEXT,
            font=ctk.CTkFont(family="Consolas", size=48, weight="bold"),
        )
        self.displayEntry.grid(row=1, column=0, columnspan=3, padx=28, pady=(0, 8))
        self.displayEntry.bind("<Return>", lambda _event: self.startSession())
        self.displayEntry.bind("<FocusIn>", self.onDisplayFocusIn)
        self.displayEntry.bind("<FocusOut>", self.onDisplayFocusOut)

        buttons = [
            ("Start", self.startSession, ACCENT, ACCENT_HOVER, "#ffffff"),
            ("Stop", self.stopSession, DANGER, DANGER_HOVER, "#ffffff"),
            ("Reset", self.resetSession, SECONDARY, SECONDARY_HOVER, TEXT),
        ]
        for col, (text, cmd, color, hover, textColor) in enumerate(buttons):
            leftPad = 24 if col == 0 else 6
            rightPad = 24 if col == 2 else 6
            ctk.CTkButton(
                card,
                text=text,
                command=cmd,
                height=38,
                width=96,
                corner_radius=12,
                fg_color=color,
                hover_color=hover,
                text_color=textColor,
                font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            ).grid(row=2, column=col, padx=(leftPad, rightPad), pady=(14, 12), sticky="ew")

        ctk.CTkButton(
            card,
            text="View Focus Stats",
            command=self.openStats,
            height=32,
            corner_radius=10,
            fg_color="transparent",
            hover_color=SECONDARY,
            border_width=1,
            border_color=ENTRY_BORDER,
            text_color=MUTED,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        ).grid(row=3, column=0, columnspan=3, padx=24, pady=(0, 20), sticky="ew")

    def onDisplayFocusIn(self, _event):
        if self.mode == "idle":
            self.displayEntry.configure(border_width=1)

    def onDisplayFocusOut(self, _event):
        self.displayEntry.configure(border_width=0)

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
        duration = self.parseDuration(self.displayVar.get())
        if duration is None:
            self.statusLabel.configure(text="Use H:M:S format", text_color=DANGER)
            return
        if duration <= 0:
            self.statusLabel.configure(text="Enter a duration > 0", text_color=DANGER)
            return

        self.timerDuration = duration
        self.timer = Timer(duration)
        self.timer.start()
        self.mode = "timer"
        self.displayEntry.configure(state="readonly", border_width=0)
        self.statusLabel.configure(text="Timer running...", text_color=ACCENT)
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
                self.statusLabel.configure(
                    text="Momentum mode — Stopwatch", text_color=SUCCESS
                )
                self.logger.logEvent("Stopwatch Started")
                self.displayVar.set(formatSeconds(self.sw.elapsed()))
            else:
                self.displayVar.set(formatSeconds(self.timer.remaining()))
        elif self.mode == "stopwatch":
            self.displayVar.set(formatSeconds(self.sw.elapsed()))

        self.tickJob = self.after(UPDATE_MS, self.tick)

    def stopSession(self):
        if self.mode == "idle":
            return
        if self.tickJob is not None:
            self.after_cancel(self.tickJob)
            self.tickJob = None

        if self.mode == "timer":
            elapsed = round(self.timer.elapsed())
            self.displayVar.set("00:00:00")
            self.logger.logEvent("Timer Cancelled", elapsed)
        elif self.mode == "stopwatch":
            elapsed = round(self.sw.elapsed())
            self.displayVar.set(formatSeconds(elapsed))
            self.logger.logEvent("Stopwatch Stopped", elapsed)

        self.displayEntry.configure(state="normal")
        self.statusLabel.configure(text="Stopped", text_color=MUTED)
        self.mode = "idle"

    def resetSession(self):
        self.stopSession()
        self.displayVar.set("00:00:00")
        self.statusLabel.configure(text="Click time to edit (H:M:S)", text_color=MUTED)

    def openStats(self):
        if self.statsWindow is not None and self.statsWindow.winfo_exists():
            self.statsWindow.refresh()
            self.statsWindow.lift()
            self.statsWindow.focus()
            return
        self.statsWindow = StatsWindow(self, self.logger.conn)

    # ------------------------------------------------------------------
    def onClose(self):
        self.stopSession()
        self.logger.conn.close()
        self.destroy()


if __name__ == "__main__":
    App().mainloop()