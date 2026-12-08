"""New York local-time provider for the ESP32 RTC and NTP."""

from firmware.time_service import TimeUnavailable


class NewYorkClock:
    """Synchronize the RTC over Wi-Fi and expose America/New_York wall time."""

    SYNC_INTERVAL_MS = 6 * 60 * 60 * 1000
    RETRY_INTERVAL_MS = 10 * 1000
    UNIX_EPOCH_OFFSET = 946684800
    MIN_VALID_EPOCH = 1704067200 - UNIX_EPOCH_OFFSET
    NTP_HOSTS = ("time.google.com", "time.cloudflare.com", "time.nist.gov")

    def __init__(self, wifi, time_module, ntp_module, rtc=None):
        self.wifi = wifi
        self.time = time_module
        self.ntp = ntp_module
        self.rtc = rtc
        self.valid = False
        self.last_sync_ms = None
        self.last_attempt_ms = None
        self.last_error = None
        self._last_reported_valid = None
        self._host_index = 0
        self._sync_job = None

    def set_epoch(self, epoch):
        if self.rtc is None:
            raise RuntimeError("RTC setter is unavailable")
        device_epoch = epoch - self.UNIX_EPOCH_OFFSET
        gmtime = getattr(self.time, "gmtime", self.time.localtime)
        parts = gmtime(device_epoch)
        self.rtc.datetime((parts[0], parts[1], parts[2], parts[6], parts[3], parts[4], parts[5], 0))
        self.valid = True
        # Manual time is immediately usable, but must not suppress the next
        # automatic NTP synchronization attempt for the six-hour interval.
        self.last_sync_ms = None
        self.last_attempt_ms = None
        self.last_error = None
        return self.status()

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
        if self._sync_job is not None:
            if not self._sync_job["done"]:
                return
            job = self._sync_job
            self._sync_job = None
            if job["error"] is not None:
                self.valid = False
                self.last_error = job["host"] + ": " + job["error"]
            else:
                self._apply_sync_result(job["epoch"], job["attempt_ms"])
            return
        if self.last_sync_ms is not None and now_ms - self.last_sync_ms < self.SYNC_INTERVAL_MS:
            return
        if self.last_sync_ms is None and self.last_attempt_ms is not None and now_ms - self.last_attempt_ms < self.RETRY_INTERVAL_MS:
            return
        self.last_attempt_ms = now_ms
        host = self.NTP_HOSTS[self._host_index]
        self._host_index = (self._host_index + 1) % len(self.NTP_HOSTS)
        if self.rtc is not None:
            try:
                import _thread
                job = {"done": False, "error": None, "epoch": None, "host": host, "attempt_ms": now_ms}
                self._sync_job = job
                _thread.start_new_thread(self._sync_worker, (job,))
                return
            except (ImportError, AttributeError):
                self._sync_job = None
        try:
            self.ntp.host = host
            self.ntp.settime()
            sleep_ms = getattr(self.time, "sleep_ms", None)
            if sleep_ms is not None:
                for _ in range(10):
                    sleep_ms(100)
                    if self.time.time() >= self.MIN_VALID_EPOCH:
                        break
            epoch = self.time.time()
            self._apply_sync_result(epoch, now_ms)
        except Exception as error:
            self.valid = False
            self.last_error = host + ": " + str(error)

    def _sync_worker(self, job):
        try:
            self.ntp.host = job["host"]
            self.ntp.settime()
            sleep_ms = getattr(self.time, "sleep_ms", None)
            if sleep_ms is not None:
                sleep_ms(100)
            job["epoch"] = self.time.time()
        except Exception as error:
            job["error"] = str(error)
        job["done"] = True

    def _apply_sync_result(self, epoch, now_ms):
        self.valid = epoch >= self.MIN_VALID_EPOCH
        if self.valid:
            self.last_sync_ms = now_ms
            self.last_error = None
        else:
            self.last_error = "NTP returned an invalid clock"

    def is_valid(self):
        epoch = self.time.time()
        valid = epoch >= self.MIN_VALID_EPOCH
        self._last_reported_valid = valid
        return valid

    def status(self):
        return {
            "valid": self.is_valid(),
            "last_error": self.last_error,
            "last_sync_ms": self.last_sync_ms,
            "last_attempt_ms": self.last_attempt_ms,
        }

    def now(self):
        if not self.is_valid():
            raise TimeUnavailable("valid network time is unavailable")
        utc = self.time.time()
        utc_parts = self.time.localtime(utc)
        offset = -4 * 60 * 60 if self._dst_window(utc_parts[0], utc_parts[1], utc_parts[2], utc_parts[3]) else -5 * 60 * 60
        local = self.time.localtime(utc + offset)
        return {"date": "%04d-%02d-%02d" % (local[0], local[1], local[2]), "time": "%02d:%02d" % (local[3], local[4])}

