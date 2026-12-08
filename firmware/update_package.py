"""HMAC-authenticated local application package validation and installation."""

try:
    import ubinascii as binascii
except ImportError:  # pragma: no cover
    import binascii

import os
import struct

try:
    import uhashlib as hashlib
except ImportError:  # pragma: no cover
    import hashlib

MAX_FILE_BYTES = 128 * 1024
MAX_PACKAGE_BYTES = 512 * 1024
KEY_PATH = "/update_key.bin"


def decode_package(payload):
    if not isinstance(payload, dict) or payload.get("version") != 1:
        raise ValueError("unsupported application package")
    files = payload.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("application package must contain files")
    decoded = []
    total = 0
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("path"), str):
            raise ValueError("application package contains an invalid path")
        path = item["path"]
        if not path or path.startswith("/") or "\\" in path or ".." in path:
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
        decoded.append((path, data))
    return decoded


def _signature_payload(files):
    output = bytearray(b"VACATION-UPDATE-1\0")
    for path, data in files:
        encoded_path = path.encode("utf-8")
        output.extend(struct.pack("!I", len(encoded_path)))
        output.extend(encoded_path)
        output.extend(struct.pack("!I", len(data)))
        output.extend(data)
    return bytes(output)


def _hmac_sha256(key, data):
    block_size = 64
    if len(key) > block_size:
        key = hashlib.sha256(key).digest()
    key = key + b"\0" * (block_size - len(key))
    inner = bytes((value ^ 0x36) for value in key)
    outer = bytes((value ^ 0x5C) for value in key)
    return hashlib.sha256(outer + hashlib.sha256(inner + data).digest()).digest()


def _constant_time_equal(left, right):
    if len(left) != len(right):
        return False
    difference = 0
    for index in range(len(left)):
        difference |= left[index] ^ right[index]
    return difference == 0


def install_package(payload, root="/"):
    files = decode_package(payload)
    try:
        with open(KEY_PATH, "rb") as handle:
            key = handle.read()
    except OSError:
        raise ValueError("update signing key is not configured")
    try:
        signature = binascii.a2b_base64(payload.get("signature", "").encode("ascii"))
    except Exception as error:
        raise ValueError("invalid update signature: " + str(error))
    expected = _hmac_sha256(key, _signature_payload(files))
    if not _constant_time_equal(signature, expected):
        raise ValueError("invalid update signature")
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
    return {"updated": [path for path, _ in files], "reboot_required": True, "signed": True}
