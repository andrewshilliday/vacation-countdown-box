"""Build the static QR PBMs shown while the device hosts Wi-Fi setup."""

from pathlib import Path

import qrcode

from firmware.display import RECOVERY_AP_SSID, RECOVERY_AP_URL

MODULE_SCALE = 4


def write_qr(path, value, module_scale=MODULE_SCALE):
    # Keep both recovery codes visually identical in size even though the URL
    # and Wi-Fi payloads require different minimum QR versions.
    qr = qrcode.QRCode(version=3, error_correction=qrcode.constants.ERROR_CORRECT_L, border=4)
    qr.add_data(value)
    qr.make(fit=False)
    matrix = qr.get_matrix()
    scaled = [
        [cell for cell in row for _ in range(module_scale)]
        for row in matrix
        for _ in range(module_scale)
    ]
    with path.open("wb") as handle:
        handle.write(("P1\n%d %d\n" % (len(scaled), len(scaled))).encode("ascii"))
        for row in scaled:
            handle.write((" ".join("1" if cell else "0" for cell in row) + "\n").encode("ascii"))


def main():
    output = Path(__file__).parents[1] / "assets" / "recovery"
    output.mkdir(exist_ok=True)
    write_qr(output / "wifi.pbm", "WIFI:T:nopass;S:%s;;" % RECOVERY_AP_SSID)
    write_qr(output / "url.pbm", RECOVERY_AP_URL)
    write_qr(output / "plan.pbm", "http://vacation-countdown.local/", module_scale=3)


if __name__ == "__main__":
    main()
