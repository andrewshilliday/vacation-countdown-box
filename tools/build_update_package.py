"""Build an HMAC-authenticated application package for the ESP updater."""

import argparse
import base64
import hashlib
import hmac
import json
import struct
from pathlib import Path


def signing_payload(files):
    output = bytearray(b"VACATION-UPDATE-1\0")
    for path, data in files:
        encoded_path = path.encode("utf-8")
        output.extend(struct.pack("!I", len(encoded_path)))
        output.extend(encoded_path)
        output.extend(struct.pack("!I", len(data)))
        output.extend(data)
    return bytes(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--key", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("files", nargs="+")
    args = parser.parse_args()
    entries = [(path, Path(path).read_bytes()) for path in args.files]
    key = args.key.read_bytes()
    payload = {
        "version": 1,
        "files": [{"path": path, "data": base64.b64encode(data).decode("ascii")} for path, data in entries],
        "signature": base64.b64encode(hmac.new(key, signing_payload(entries), hashlib.sha256).digest()).decode("ascii"),
    }
    args.output.write_text(json.dumps(payload), encoding="utf-8")


if __name__ == "__main__":
    main()
