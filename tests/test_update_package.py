import base64
import hashlib
import hmac

import pytest

from firmware.update_package import _signature_payload, decode_package, install_package


def package(path="firmware/example.py", data=b"print(1)", key=b"test-key"):
    files = [(path, data)]
    signature = hmac.new(key, _signature_payload(files), hashlib.sha256).digest()
    return {"version": 1, "files": [{"path": path, "data": base64.b64encode(data).decode("ascii")}], "signature": base64.b64encode(signature).decode("ascii")}


def test_update_package_rejects_traversal_paths_but_allows_new_files():
    with pytest.raises(ValueError):
        decode_package(package("../config.json"))
    assert decode_package(package("new_module.py"))[0][0] == "new_module.py"


def test_update_package_installs_allowed_files_atomically(tmp_path):
    (tmp_path / "firmware").mkdir()
    from firmware import update_package
    update_package.KEY_PATH = str(tmp_path / "update_key.bin")
    (tmp_path / "update_key.bin").write_bytes(b"test-key")
    result = install_package(package("firmware/example.py"), str(tmp_path))

    assert result["reboot_required"] is True
    assert (tmp_path / "firmware" / "example.py").read_bytes() == b"print(1)"
