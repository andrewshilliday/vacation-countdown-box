from firmware import runtime_log


def test_runtime_log_tracks_boots_and_stays_bounded(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_log, "LOG_PATH", str(tmp_path / "runtime.log"))
    monkeypatch.setattr(runtime_log, "BOOT_COUNT_PATH", str(tmp_path / "boot_count"))
    monkeypatch.setattr(runtime_log, "MIN_PERSIST_INTERVAL_MS", 0)

    first = runtime_log.start_boot()
    assert first["boot_count"] == 1
    assert first["uptime_ms"] is not None
    assert runtime_log.write("ready") is True
    assert "boot=1" in (tmp_path / "runtime.log").read_text()
    assert runtime_log.write("x" * 9000) is True

    content = (tmp_path / "runtime.log").read_text()
    assert len(content.encode("utf-8")) <= runtime_log.MAX_BYTES

    second = runtime_log.start_boot()
    assert second["boot_count"] == 2


def test_runtime_log_throttles_persistent_writes(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime_log, "LOG_PATH", str(tmp_path / "runtime.log"))
    monkeypatch.setattr(runtime_log, "BOOT_COUNT_PATH", str(tmp_path / "boot_count"))
    monkeypatch.setattr(runtime_log, "MIN_PERSIST_INTERVAL_MS", 1000)

    runtime_log.start_boot()
    assert runtime_log.write("first") is True
    before = (tmp_path / "runtime.log").read_text()
    assert runtime_log.write("second") is False
    assert (tmp_path / "runtime.log").read_text() == before
