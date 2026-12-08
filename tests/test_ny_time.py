from firmware.ny_time import NewYorkClock
from firmware.time_service import TimeService
import time as real_time


class FakeWifi:
    def isconnected(self):
        return True


def test_wifi_service_connection_boundary_is_callable():
    from firmware.wifi_service import WifiService

    class Adapter:
        def isconnected(self):
            return True

    assert WifiService(Adapter()).isconnected()


class FakeTime:
    def __init__(self, epoch):
        self.epoch = epoch

    def time(self):
        return self.epoch

    def sleep_ms(self, value):
        pass

    def localtime(self, epoch):
        return real_time.localtime(epoch)

    def gmtime(self, epoch):
        return real_time.gmtime(epoch + 946684800)


class FakeNtp:
    def __init__(self, clock, epoch=None, error=None):
        self.clock = clock
        self.epoch = epoch
        self.error = error
        self.calls = 0
        self.host = None

    def settime(self):
        self.calls += 1
        if self.error:
            raise self.error
        self.clock.epoch = self.epoch


class FakeRtc:
    def __init__(self):
        self.value = None

    def datetime(self, value):
        self.value = value


def test_ntp_retries_after_invalid_result_without_waiting_six_hours():
    clock = FakeTime(0)
    ntp = FakeNtp(clock, epoch=0)
    service = NewYorkClock(FakeWifi(), clock, ntp)

    service.poll(0)
    service.poll(100)
    service.poll(NewYorkClock.RETRY_INTERVAL_MS)

    assert ntp.calls == 2
    assert not service.is_valid()
    assert service.status()["last_error"] == "NTP returned an invalid clock"


def test_ntp_success_becomes_valid_and_reports_no_error():
    clock = FakeTime(0)
    ntp = FakeNtp(clock, epoch=1704067200)
    service = NewYorkClock(FakeWifi(), clock, ntp)

    service.poll(0)

    assert service.is_valid()
    assert service.status()["valid"] is True
    assert service.status()["last_error"] is None
    assert service.status()["last_sync_ms"] == 0


def test_ntp_rotates_hosts_after_failure():
    clock = FakeTime(0)
    ntp = FakeNtp(clock, error=OSError("timeout"))
    service = NewYorkClock(FakeWifi(), clock, ntp)

    service.poll(0)
    service.poll(NewYorkClock.RETRY_INTERVAL_MS)

    assert ntp.host == "time.cloudflare.com"
    assert "time.cloudflare.com" in service.status()["last_error"]


def test_manual_epoch_sets_rtc_and_makes_clock_valid():
    clock = FakeTime(0)
    rtc = FakeRtc()
    service = NewYorkClock(FakeWifi(), clock, FakeNtp(clock), rtc=rtc)

    service.set_epoch(1704067200)

    assert rtc.value[:3] == real_time.gmtime(1704067200)[:3]
    assert service.valid
    assert service.last_sync_ms is None


def test_time_service_forwards_poll_to_network_clock():
    clock = FakeTime(0)
    ntp = FakeNtp(clock, epoch=1704067200)
    provider = NewYorkClock(FakeWifi(), clock, ntp)
    service = TimeService(provider.now, provider.is_valid)

    service.poll(123)

    assert ntp.calls == 1
    assert provider.is_valid()


def test_time_service_accepts_explicit_provider():
    clock = FakeTime(0)
    ntp = FakeNtp(clock, epoch=1704067200)
    provider = NewYorkClock(FakeWifi(), clock, ntp)
    service = TimeService(lambda: {"date": "2027-01-01", "time": "00:00"}, provider.is_valid, provider=provider)

    service.poll(456)

    assert ntp.calls == 1
