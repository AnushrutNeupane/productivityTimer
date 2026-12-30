from datetime import date, datetime, timedelta

import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure


def formatDuration(seconds):
    """Format seconds into a compact human-readable string like '1h 24m' or '45m'."""
    total = max(0, int(round(seconds)))
    h, rem = divmod(total, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}h {m}m"
    if m > 0:
        return f"{m}m {s}s" if s else f"{m}m"
    return f"{s}s"


def loadDailyStats(conn, days=7):
    """Aggregate daily timer and stopwatch stats from the events table."""
    today = date.today()
    startDay = today - timedelta(days=days - 1)
    # Also fetch 7-day window if days > 7 so weekly average is always available
    queryStart = min(startDay, today - timedelta(days=6))

    rows = conn.execute(
        """
        SELECT time, event, duration
        FROM events
        WHERE date(time) >= ?
        ORDER BY time ASC, id ASC
        """,
        (queryStart.isoformat(),),
    ).fetchall()

    daily = {}
    lastFinishedDuration = None

    for timestamp, event, duration in rows:
        dayKey = datetime.fromisoformat(timestamp).date()
        bucket = daily.setdefault(
            dayKey,
            {
                "started": 0,
                "finished": 0,
                "cancelled": 0,
                "completedSec": 0,
                "overtimeSec": 0,
                "cancelledSec": 0,
            },
        )
        dur = duration or 0

        if event == "Timer Started":
            bucket["started"] += 1
        elif event == "Timer Finished":
            bucket["finished"] += 1
            bucket["completedSec"] += dur
            lastFinishedDuration = dur
        elif event == "Timer Cancelled":
            bucket["cancelled"] += 1
            bucket["cancelledSec"] += dur
            lastFinishedDuration = None
        elif event == "Stopwatch Stopped":
            # Stopwatch starts from timerDuration in Momentum mode; subtract it to get overtime
            if lastFinishedDuration is not None and dur >= lastFinishedDuration:
                overtime = dur - lastFinishedDuration
            else:
                overtime = dur
            bucket["overtimeSec"] += max(0, overtime)
            lastFinishedDuration = None

    dates = [startDay + timedelta(days=i) for i in range(days)]
    series = [
        daily.get(
            d,
            {
                "started": 0,
                "finished": 0,
                "cancelled": 0,
                "completedSec": 0,
                "overtimeSec": 0,
                "cancelledSec": 0,
            },
        )
        for d in dates
    ]

    # Compute 7-day daily average focus time (in seconds)
    weekDates = [today - timedelta(days=i) for i in range(7)]
    weekTotals = [
        daily[d]["completedSec"] + daily[d]["overtimeSec"] + daily[d]["cancelledSec"]
        if d in daily
        else 0
        for d in weekDates
    ]
    weeklyAvgSec = sum(weekTotals) / 7.0

    return dates, series, weeklyAvgSec


class StatsWindow(ctk.CTkToplevel):
    """Popup window showing daily focus graphs and session summaries."""

    def __init__(self, parent, conn):
        super().__init__(parent)
        self.conn = conn
        self.days = 7

        self.title("Focus Stats")
        self.geometry("760x540")
        self.minsize(680, 480)

        isDark = ctk.get_appearance_mode().lower() == "dark"
        self.bgColor = "#0f172a" if isDark else "#f1f5f9"
        self.surfaceColor = "#1e293b" if isDark else "#ffffff"
        self.textColor = "#f8fafc" if isDark else "#0f172a"
        self.mutedColor = "#94a3b8" if isDark else "#64748b"
        self.gridColor = "#334155" if isDark else "#e2e8f0"

        self.configure(fg_color=self.bgColor)
        self.buildLayout()
        self.refresh()

        self.transient(parent)
        self.lift()
        self.focus()

    def buildLayout(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=20, pady=(16, 10))

        ctk.CTkLabel(
            header,
            text="Daily Focus Overview",
            text_color=self.textColor,
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
        ).pack(side="left")

        self.rangeToggle = ctk.CTkSegmentedButton(
            header,
            values=["7d", "30d"],
            command=self.onRangeChange,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        )
        self.rangeToggle.set("7d")
        self.rangeToggle.pack(side="right")

        # Summary cards row
        cardsFrame = ctk.CTkFrame(self, fg_color="transparent")
        cardsFrame.pack(fill="x", padx=20, pady=(0, 12))
        for col in range(4):
            cardsFrame.columnconfigure(col, weight=1)

        self.cardStarted = self.makeCard(cardsFrame, 0, "Timers Started")
        self.cardFocus = self.makeCard(cardsFrame, 1, "Total Focus")
        self.cardOvertime = self.makeCard(cardsFrame, 2, "Momentum Overtime")
        self.cardWeekAvg = self.makeCard(cardsFrame, 3, "7-Day Daily Avg")

        # Chart container
        self.chartFrame = ctk.CTkFrame(self, fg_color=self.surfaceColor, corner_radius=14)
        self.chartFrame.pack(fill="both", expand=True, padx=20, pady=(0, 18))

        self.figure = Figure(figsize=(7, 3.6), dpi=100, facecolor=self.surfaceColor)
        self.ax = self.figure.add_subplot(111)
        self.canvas = FigureCanvasTkAgg(self.figure, master=self.chartFrame)
        self.canvas.get_tk_widget().pack(fill="both", expand=True, padx=12, pady=12)

        self.barContainers = []
        self.hoverDates = []
        self.hoverSeries = []
        self.tooltip = None
        self.lastHoverIdx = None
        self.canvas.mpl_connect("motion_notify_event", self.onHover)
        self.canvas.mpl_connect("axes_leave_event", self.onLeaveAxes)

    def makeCard(self, parent, column, title):
        card = ctk.CTkFrame(parent, fg_color=self.surfaceColor, corner_radius=12)
        card.grid(row=0, column=column, padx=5, sticky="ew")

        ctk.CTkLabel(
            card,
            text=title,
            text_color=self.mutedColor,
            font=ctk.CTkFont(family="Segoe UI", size=11),
        ).pack(anchor="w", padx=14, pady=(10, 2))

        valueLabel = ctk.CTkLabel(
            card,
            text="--",
            text_color=self.textColor,
            font=ctk.CTkFont(family="Segoe UI", size=18, weight="bold"),
        )
        valueLabel.pack(anchor="w", padx=14)

        subLabel = ctk.CTkLabel(
            card,
            text="",
            text_color=self.mutedColor,
            font=ctk.CTkFont(family="Segoe UI", size=10),
        )
        subLabel.pack(anchor="w", padx=14, pady=(0, 10))

        return (valueLabel, subLabel)

    def onRangeChange(self, value):
        self.days = 7 if value == "7d" else 30
        self.refresh()

    def refresh(self):
        dates, series, weeklyAvgSec = loadDailyStats(self.conn, days=self.days)

        totalStarted = sum(s["started"] for s in series)
        totalFinished = sum(s["finished"] for s in series)
        totalCancelled = sum(s["cancelled"] for s in series)
        totalCompletedSec = sum(s["completedSec"] for s in series)
        totalOvertimeSec = sum(s["overtimeSec"] for s in series)
        totalCancelledSec = sum(s["cancelledSec"] for s in series)
        totalFocusSec = totalCompletedSec + totalOvertimeSec + totalCancelledSec

        self.cardStarted[0].configure(text=str(totalStarted))
        self.cardStarted[1].configure(
            text=f"{totalFinished} done · {totalCancelled} cancelled"
        )
        self.cardFocus[0].configure(text=formatDuration(totalFocusSec))
        self.cardFocus[1].configure(text=f"Over last {self.days} days")
        self.cardOvertime[0].configure(text=formatDuration(totalOvertimeSec))
        self.cardOvertime[1].configure(text="Kept going past timer")
        self.cardWeekAvg[0].configure(text=formatDuration(weeklyAvgSec))
        self.cardWeekAvg[1].configure(text="Per day (last 7d)")

        self.drawChart(dates, series, weeklyAvgSec)

    def drawChart(self, dates, series, weeklyAvgSec):
        self.ax.clear()
        self.ax.set_facecolor(self.surfaceColor)

        labels = [
            d.strftime("%a %d") if self.days <= 7 else d.strftime("%m/%d") for d in dates
        ]
        completedMin = [s["completedSec"] / 60.0 for s in series]
        overtimeMin = [s["overtimeSec"] / 60.0 for s in series]
        cancelledMin = [s["cancelledSec"] / 60.0 for s in series]

        x = list(range(len(dates)))
        bottomOvertime = completedMin
        bottomCancelled = [c + o for c, o in zip(completedMin, overtimeMin)]

        completedBars = self.ax.bar(
            x, completedMin, label="Completed Timer", color="#3b82f6", width=0.6
        )
        overtimeBars = self.ax.bar(
            x,
            overtimeMin,
            bottom=bottomOvertime,
            label="Momentum Overtime",
            color="#22c55e",
            width=0.6,
        )
        cancelledBars = self.ax.bar(
            x,
            cancelledMin,
            bottom=bottomCancelled,
            label="Cancelled Early",
            color="#f59e0b",
            width=0.6,
        )
        self.barContainers = [completedBars, overtimeBars, cancelledBars]
        self.hoverDates = dates
        self.hoverSeries = series
        self.lastHoverIdx = None

        # Weekly average reference line
        avgMin = weeklyAvgSec / 60.0
        self.ax.axhline(
            avgMin,
            color="#94a3b8",
            linestyle="--",
            linewidth=1.3,
            label=f"7d Avg ({formatDuration(weeklyAvgSec)}/day)",
        )

        # Annotate timer counts above each bar
        for i, s in enumerate(series):
            totalMin = completedMin[i] + overtimeMin[i] + cancelledMin[i]
            if s["started"] > 0:
                note = f"{s['started']}x"
                if s["cancelled"] > 0:
                    note += f" ({s['cancelled']}!)"
                self.ax.text(
                    i,
                    totalMin + 1.5,
                    note,
                    ha="center",
                    va="bottom",
                    fontsize=8,
                    color=self.mutedColor,
                )

        self.ax.set_ylabel("Minutes", color=self.mutedColor, fontsize=9)
        self.ax.set_xticks(x)
        if self.days > 7:
            # Show every 3rd label for 30-day view so x-axis stays readable
            displayLabels = [lbl if i % 3 == 0 else "" for i, lbl in enumerate(labels)]
            self.ax.set_xticklabels(displayLabels, rotation=30, ha="right", fontsize=8)
        else:
            self.ax.set_xticklabels(labels, fontsize=9)

        self.ax.tick_params(colors=self.mutedColor, which="both")
        self.ax.grid(axis="y", color=self.gridColor, linestyle=":", linewidth=0.8)
        self.ax.set_axisbelow(True)
        for spine in ("top", "right"):
            self.ax.spines[spine].set_visible(False)
        for spine in ("left", "bottom"):
            self.ax.spines[spine].set_color(self.gridColor)

        legend = self.ax.legend(
            loc="upper left",
            frameon=False,
            fontsize=8,
            ncol=2,
            labelcolor=self.textColor,
        )
        for text in legend.get_texts():
            text.set_color(self.textColor)

        self.tooltip = self.ax.annotate(
            "",
            xy=(0, 0),
            xytext=(10, 10),
            textcoords="offset points",
            fontsize=8.5,
            color=self.textColor,
            bbox=dict(
                boxstyle="round,pad=0.5",
                fc=self.bgColor,
                ec=self.gridColor,
                lw=1,
            ),
            zorder=10,
        )
        self.tooltip.set_visible(False)

        self.figure.tight_layout()
        self.canvas.draw()

    def onLeaveAxes(self, _event):
        if self.tooltip is not None and self.tooltip.get_visible():
            self.tooltip.set_visible(False)
            self.lastHoverIdx = None
            self.canvas.draw_idle()

    def onHover(self, event):
        if event.inaxes != self.ax or self.tooltip is None:
            self.onLeaveAxes(event)
            return

        hoveredIdx = None
        for container in self.barContainers:
            for idx, rect in enumerate(container):
                if rect.contains(event)[0]:
                    hoveredIdx = idx
                    break
            if hoveredIdx is not None:
                break

        if hoveredIdx is None:
            self.onLeaveAxes(event)
            return

        if hoveredIdx == self.lastHoverIdx and self.tooltip.get_visible():
            return

        self.lastHoverIdx = hoveredIdx
        day = self.hoverDates[hoveredIdx]
        s = self.hoverSeries[hoveredIdx]
        totalSec = s["completedSec"] + s["overtimeSec"] + s["cancelledSec"]

        lines = [
            day.strftime("%a, %b %d"),
            f"Timers: {s['started']} started"
            + (f" ({s['cancelled']} cancelled)" if s["cancelled"] else ""),
            f"Timer Set/Done: {formatDuration(s['completedSec'])}",
            f"Overtime: {formatDuration(s['overtimeSec'])}",
        ]
        if s["cancelledSec"] > 0:
            lines.append(f"Cancelled: {formatDuration(s['cancelledSec'])}")
        lines.append(f"Total Focus: {formatDuration(totalSec)}")

        yAnchor = totalSec / 60.0
        nearRight = hoveredIdx >= len(self.hoverDates) - 2
        self.tooltip.xy = (hoveredIdx, yAnchor)
        self.tooltip.set_position((-12 if nearRight else 12, -10))
        self.tooltip.set_ha("right" if nearRight else "left")
        self.tooltip.set_va("top")
        self.tooltip.set_text("\n".join(lines))
        self.tooltip.set_visible(True)
        self.canvas.draw_idle()
