"""Unsigned, locally-scoped application package validation and installation."""

try:
    import ubinascii as binascii
except ImportError:  # pragma: no cover
    import binascii

import os

MAX_FILE_BYTES = 128 * 1024
MAX_PACKAGE_BYTES = 512 * 1024
ALLOWED_ROOTS = ("firmware/", "web/", "bitmap/", "artwork/", "recovery/")
ALLOWED_FILES = ("main.py",)


def _valid_path(path):
    if not isinstance(path, str) or not path or path.startswith("/") or "\\" in path or ".." in path:
        return False
    return path in ALLOWED_FILES or any(path.startswith(root) for root in ALLOWED_ROOTS)


def decode_package(payload):
    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise ValueError("unsupported application package")
    files = payload.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("application package must contain files")
    decoded = []
    total = 0
    for item in files:
        if not isinstance(item, dict) or not _valid_path(item.get("path")):
            raise ValueError("application package contains an invalid path")
        encoded = item.get("data")
        if not isinstance(encoded, str):
            raise ValueError("application package file data must be base64 text")
        try:
            data = binascii.a2b_base64(encoded.encode("ascii"))
        except Exception as error:
            raise ValueError("invalid application package base64: " + str(error))
        if len(data) > MAX_FILE_BYTES:
            raise ValueError("application package file is too large")
        total += len(data)
        if total > MAX_PACKAGE_BYTES:
            raise ValueError("application package is too large")
        decoded.append((item["path"], data))
    return decoded


def install_package(payload, root="/"):
    files = decode_package(payload)
    for relative_path, data in files:
        target = root.rstrip("/") + "/" + relative_path
        temporary = target + ".update"
        with open(temporary, "wb") as handle:
            handle.write(data)
        if hasattr(os, "replace"):
            os.replace(temporary, target)
        else:
            try:
                os.remove(target)
            except OSError:
                pass
            os.rename(temporary, target)
    return {"updated": [path for path, _ in files], "reboot_required": True, "signed": False}
