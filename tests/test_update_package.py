import base64

import pytest

from firmware.update_package import decode_package, install_package


def package(path="firmware/example.py", data=b"print(1)"):
    return {"version": 1, "files": [{"path": path, "data": base64.b64encode(data).decode("ascii")}]}


def test_update_package_rejects_paths_outside_application_roots():
    with pytest.raises(ValueError):
        decode_package(package("config.json"))


def test_update_package_installs_allowed_files_atomically(tmp_path):
    (tmp_path / "firmware").mkdir()
    result = install_package(package("firmware/example.py"), str(tmp_path))

    assert result["reboot_required"] is True
    assert (tmp_path / "firmware" / "example.py").read_bytes() == b"print(1)"
