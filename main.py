import time
import sqlite3
from datetime import datetime


class Logger():
    def __init__(self):
        self.conn =sqlite3.connect("log.db")
        self.conn.execute(""" 
                          CREATE TABLE IF NOT EXISTS events(
                              id INTEGER PRIMARY KEY AUTOINCREMENT,
                              time TEXT NOT NULL,
                              event TEXT NOT NULL,
                              duration INTEGER
                              )
                        """)
        self.conn.commit()
        
    
    def logEvent(self, event, duration = None):
        self.conn.execute(
            "INSERT INTO events (time, event, duration) VALUES (?, ?, ?)",
            (datetime.now().isoformat(timespec ="seconds"), event, duration)
        )

class Clock():
    def __init__(self):
        self.logHelper = Logger()

        
    def startStopwatch(self):
            """
                method: startStopwatch(self:
                - starts a stopwatch instance from current time.
            """
            startTime = time.monotonic()     
            self.logHelper.logEvent(event="Stopwatch Started")
            try:
                while True:
                    elapsed = time.monotonic()
                    counter = round(elapsed - startTime)
                    h, rem = divmod(counter, 3600)
                    m, s = divmod(rem, 60)
                    print(f"\r{h:02d}:{m:02d}:{s:02d}", end="", flush=True)
                    time.sleep(0.05)
            except KeyboardInterrupt:
                self.logHelper.logEvent(event="Stopwatch Stopped")
                pass


            if counter > 3600:
                h, rem = divmod(counter, 3600)
                m, s  = divmod(rem, 60)
                print("\nThe stopwatch counted for", h ,"hours," , m, "minutes and", s,"seconds.")                    
            elif counter > 60:
                m, s = divmod(counter, 60)
                print("\nThe stopwatch counted for", m, "minutes and", s,"seconds.")
            else:
                print("\nThe counter counted for", counter, "seconds")
                
                
    def setTimer(self, hour = 0, minute = 0 , second = 0, isStopwatch = False):
        """
        method: setTimer(hour, minute, second):
        starts a new timer instance, takes 3 arguments:
        - hour: Hours
        - minute: Minutes
        - second: Second
        """
        
        duration = hour * 3600 + minute * 60 + second
        endTime = time.monotonic() + duration
        self.logHelper.logEvent("Timer Started", duration)
        while True:
            remaining = round(endTime - time.monotonic())
            if remaining <= 0 and isStopwatch == False:
                break
            h, rem = divmod(remaining, 3600)
            m, s = divmod(rem, 60)
            print(f"\r{h:02d}:{m:02d}:{s:02d}", end="", flush=True)
            time.sleep(0.05)

        print("\r00:00:00\nTime's up!")



clock = Clock()

clock.setTimer(second=10)