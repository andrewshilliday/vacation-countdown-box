import json

import pytest

from firmware.storage import ConfigurationStore, StorageError, load_controller
from firmware.time_service import TimeService, TimeUnavailable


def vacation():
    return {
        "destination": "Rome",
        "departure_date": "2027-06-18",
        "departure_time": "16:30",
        "duration_days": 7,
    }


def test_configuration_store_round_trips_validated_state(tmp_path):
    store = ConfigurationStore(str(tmp_path / "config.json"))
    saved = store.save(vacation(), {})

    assert saved["vacation"]["destination"] == "Rome"
    assert store.load() == saved
    assert load_controller(store, {"date": "2027-06-17", "time": "16:29"}).snapshot()["state"] == "scheduled"


def test_configuration_store_uses_defaults_when_missing(tmp_path):
    value = ConfigurationStore(str(tmp_path / "missing.json")).load()
    assert value["vacation"] is None
    assert value["settings"]["timezone"] == "America/New_York"


def test_configuration_store_rejects_corrupt_or_wrong_version(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"version": 99}))
    with pytest.raises(StorageError):
        ConfigurationStore(str(path)).load()


def test_time_service_validates_local_time_and_validity():
    service = TimeService(lambda: {"date": "2027-06-17", "time": "16:29"})
    assert service.now() == {"date": "2027-06-17", "time": "16:29"}

    unavailable = TimeService(lambda: {"date": "2027-06-17", "time": "16:29"}, lambda: False)
    with pytest.raises(TimeUnavailable):
        unavailable.now()


def test_time_service_rejects_invalid_provider_value():
    service = TimeService(lambda: {"date": "not-a-date", "time": "16:29"})
    with pytest.raises(TimeUnavailable):
        service.now()
