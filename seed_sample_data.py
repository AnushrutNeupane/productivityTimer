"""Seed log.db with realistic sample productivity sessions for testing StatsWindow."""

import random
from datetime import datetime, timedelta

from logger import Logger


def seedSampleData(dbPath="log.db", days=21, clearExisting=True):
    logger = Logger(dbPath)
    if clearExisting:
        logger.conn.execute("DELETE FROM events")
        logger.conn.commit()

    random.seed(42)
    now = datetime.now().replace(minute=0, second=0, microsecond=0)

    for offset in range(days - 1, -1, -1):
        day = now - timedelta(days=offset)
        # Skip an occasional rest day
        if offset > 2 and random.random() < 0.12:
            continue

        sessionCount = random.randint(1, 4)
        currentTime = day.replace(hour=9, minute=random.randint(0, 45))

        for _ in range(sessionCount):
            plannedSec = random.choice([15 * 60, 25 * 60, 30 * 60, 45 * 60])
            startIso = currentTime.isoformat(timespec="seconds")
            logger.conn.execute(
                "INSERT INTO events (time, event, duration) VALUES (?, ?, ?)",
                (startIso, "Timer Started", plannedSec),
            )

            # ~20% chance the timer was cancelled early
            if random.random() < 0.2:
                elapsedBeforeCancel = random.randint(max(60, plannedSec // 5), plannedSec - 60)
                endIso = (currentTime + timedelta(seconds=elapsedBeforeCancel)).isoformat(
                    timespec="seconds"
                )
                logger.conn.execute(
                    "INSERT INTO events (time, event, duration) VALUES (?, ?, ?)",
                    (endIso, "Timer Cancelled", elapsedBeforeCancel),
                )
                currentTime += timedelta(seconds=elapsedBeforeCancel + random.randint(600, 3600))
            else:
                finishTime = currentTime + timedelta(seconds=plannedSec)
                logger.conn.execute(
                    "INSERT INTO events (time, event, duration) VALUES (?, ?, ?)",
                    (finishTime.isoformat(timespec="seconds"), "Timer Finished", plannedSec),
                )
                logger.conn.execute(
                    "INSERT INTO events (time, event, duration) VALUES (?, ?, ?)",
                    (finishTime.isoformat(timespec="seconds"), "Stopwatch Started", None),
                )
                # Momentum overtime past the timer
                overtimeSec = random.randint(120, 25 * 60)
                stopTime = finishTime + timedelta(seconds=overtimeSec)
                logger.conn.execute(
                    "INSERT INTO events (time, event, duration) VALUES (?, ?, ?)",
                    (
                        stopTime.isoformat(timespec="seconds"),
                        "Stopwatch Stopped",
                        plannedSec + overtimeSec,
                    ),
                )
                currentTime = stopTime + timedelta(seconds=random.randint(900, 4800))

    logger.conn.commit()
    logger.conn.close()
    print(f"Seeded {days} days of sample focus sessions into {dbPath}.")


if __name__ == "__main__":
    seedSampleData()
