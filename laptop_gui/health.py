
# link counters and USB vs radio row matching

import time

STALE_AFTER_S = 2.0


class LinkStats:

    def __init__(self):
        self.state = "closed"   # closed, open, lost
        self.error = ""
        self.rows_ok = 0
        self.rows_bad = 0
        self.last_bad = ""
        self.last_rx = None
        self.rate_hz = 0.0

    def good_row(self):
        now = time.monotonic()
        if self.last_rx is not None:
            dt = now - self.last_rx
            if dt > 0 and self.rate_hz == 0.0:
                self.rate_hz = 1.0 / dt
            elif dt > 0:
                self.rate_hz = 0.8 * self.rate_hz + 0.2 * (1.0 / dt)   # smoothed
        self.last_rx = now
        self.rows_ok += 1

    def bad_row(self, reason):
        self.rows_bad += 1
        self.last_bad = reason

    def age(self):
        if self.last_rx is None:
            return None
        return time.monotonic() - self.last_rx

    def status(self):
        """
        closed, waiting, receiving, stale, lost
        """
        if self.state != "open":
            return self.state
        age = self.age()
        if age is None:
            return "waiting"
        if age > STALE_AFTER_S:
            return "stale"
        return "receiving"


class RowMatcher:
    """
    matches USB and radio rows by their "time elapsed" value
    """

    WINDOW_S = 5.0    # unmatched after this long = missing
    RESTART_S = 10.0  # time jumps back more than this = restart

    def __init__(self):
        self.restarts = 0
        self.usb_pending = {}
        self.radio_pending = {}
        self.matched = 0
        self.differ = 0
        self.radio_missing = 0
        self.usb_missing = 0
        self.newest_t = 0.0

    def add(self, link_name, row):
        key = row["_raw"].split(",")[1]
        # time went backwards = feather restarted, old rows can't match anymore
        if row["time elapsed"] < self.newest_t - self.RESTART_S:
            self.usb_pending.clear()
            self.radio_pending.clear()
            self.newest_t = 0.0
            self.restarts += 1
        self.newest_t = max(self.newest_t, row["time elapsed"])

        if link_name == "USB":
            mine, other = self.usb_pending, self.radio_pending
        else:
            mine, other = self.radio_pending, self.usb_pending

        if key in other:
            if other.pop(key) == row["_raw"]:
                self.matched += 1
            else:
                self.differ += 1
        else:
            mine[key] = row["_raw"]

        self._expire()

    def _expire(self):
        cutoff = self.newest_t - self.WINDOW_S
        for key in [k for k in self.usb_pending if float(k) < cutoff]:
            del self.usb_pending[key]
            self.radio_missing += 1
        for key in [k for k in self.radio_pending if float(k) < cutoff]:
            del self.radio_pending[key]
            self.usb_missing += 1

    def match_percent(self):
        settled = self.matched + self.differ + self.radio_missing + self.usb_missing
        if settled == 0:
            return None
        return 100.0 * self.matched / settled
