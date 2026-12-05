"""New York local-time provider for the ESP32 RTC and NTP."""

from firmware.time_service import TimeUnavailable


class NewYorkClock:
    """Synchronize the RTC over Wi-Fi and expose America/New_York wall time."""

    SYNC_INTERVAL_MS = 6 * 60 * 60 * 1000
    MIN_VALID_EPOCH = 1704067200

    def __init__(self, wifi, time_module, ntp_module):
        self.wifi = wifi
        self.time = time_module
        self.ntp = ntp_module
        self.valid = False
        self.last_sync_ms = None
        self.last_error = None

    @staticmethod
    def _weekday(year, month, day):
        month_shift = (14 - month) // 12
        adjusted_year = year - month_shift
        adjusted_month = month + 12 * month_shift - 2
        return (day + adjusted_year + adjusted_year // 4 - adjusted_year // 100 + adjusted_year // 400 + (31 * adjusted_month) // 12) % 7

    @classmethod
    def _dst_window(cls, year, month, day, hour):
        march_first = cls._weekday(year, 3, 1)
        november_first = cls._weekday(year, 11, 1)
        spring_day = 1 + ((7 - march_first) % 7) + 7
        fall_day = 1 + ((7 - november_first) % 7)
        after_spring = (month, day, hour) >= (3, spring_day, 7)
        before_fall = (month, day, hour) < (11, fall_day, 6)
        return after_spring and before_fall

    def poll(self, now_ms):
        if not self.wifi.isconnected():
            return
        if self.last_sync_ms is not None and now_ms - self.last_sync_ms < self.SYNC_INTERVAL_MS:
            return
        try:
            self.ntp.settime()
            self.valid = self.time.time() >= self.MIN_VALID_EPOCH
            self.last_sync_ms = now_ms
            self.last_error = None
        except Exception as error:
            self.valid = False
            self.last_error = str(error)

    def is_valid(self):
        return self.valid and self.time.time() >= self.MIN_VALID_EPOCH

    def now(self):
        if not self.is_valid():
            raise TimeUnavailable("valid network time is unavailable")
        utc = self.time.time()
        utc_parts = self.time.localtime(utc)
        offset = -4 * 60 * 60 if self._dst_window(utc_parts[0], utc_parts[1], utc_parts[2], utc_parts[3]) else -5 * 60 * 60
        local = self.time.localtime(utc + offset)
        return {"date": "%04d-%02d-%02d" % (local[0], local[1], local[2]), "time": "%02d:%02d" % (local[3], local[4])}

