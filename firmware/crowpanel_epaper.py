"""MicroPython adapter for the CrowPanel 5.79-inch E Ink panel.

This module is intentionally board-specific. It targets the received
DIS08792E-style panel: 792x272 monochrome, dual SSD1683 controllers, and the
verified CrowPanel pin map. It is not imported by desktop tests.

The panel command sequences are adapted from the MIT-licensed
CrowPanel-5.79-WeatherPlace driver by Ignas Bukys:
https://github.com/otmb/CrowPanel-5.79-WeatherPlace
"""

from micropython import const
from time import sleep_ms
from io import BytesIO
import framebuf
from machine import SPI, Pin


class CrowPanelEpaper(framebuf.FrameBuffer):
    WIDTH = const(792)
    HEIGHT = const(272)
    SPI_ID = const(1)
    SPI_BAUDRATE = const(4_000_000)

    POWER_PIN = const(7)
    RESET_PIN = const(47)
    BUSY_PIN = const(48)
    DC_PIN = const(46)
    CS_PIN = const(45)
    MOSI_PIN = const(11)
    SCK_PIN = const(12)

    SET_DATA_MODE = const(0x11)
    SET_DATA_MODE_SLAVE = const(0x91)
    SET_SW_RESET = const(0x12)
    SET_TEMP_CONTROL = const(0x18)
    SET_TEMP_WRITE = const(0x1A)
    SET_DISP_CTRL2 = const(0x22)
    SET_MASTER_ACTIVATE = const(0x20)
    SET_WRITE_BORDER = const(0x3C)
    SET_WRITE_RAM = const(0x24)
    SET_WRITE_ALTRAM = const(0x26)
    SET_RAMXPOS = const(0x44)
    SET_RAMYPOS = const(0x45)
    SET_RAMXCOUNT = const(0x4E)
    SET_RAMYCOUNT = const(0x4F)
    SET_WRITE_RAM_SLAVE = const(0xA4)
    SET_WRITE_ALTRAM_SLAVE = const(0xA6)
    SET_RAMXPOS_SLAVE = const(0xC4)
    SET_RAMYPOS_SLAVE = const(0xC5)
    SET_RAMXCOUNT_SLAVE = const(0xCE)
    SET_RAMYCOUNT_SLAVE = const(0xCF)

    def __init__(self):
        buffer = bytearray(self.WIDTH * self.HEIGHT // 8)
        self.buffer = buffer
        super().__init__(buffer, self.WIDTH, self.HEIGHT, framebuf.MONO_HLSB)

        Pin(self.POWER_PIN, Pin.OUT, value=1)
        self.cs = Pin(self.CS_PIN, Pin.OUT, value=1)
        self.dc = Pin(self.DC_PIN, Pin.OUT, value=1)
        self.reset = Pin(self.RESET_PIN, Pin.OUT, value=1)
        self.busy = Pin(self.BUSY_PIN, Pin.IN)
        self.spi = SPI(
            self.SPI_ID,
            baudrate=self.SPI_BAUDRATE,
            sck=Pin(self.SCK_PIN),
            mosi=Pin(self.MOSI_PIN),
            polarity=0,
            phase=0,
            firstbit=SPI.MSB,
        )

        self._initialize()
        self._prepare_ram((self.WIDTH + 8) * self.HEIGHT // 8)

    def _command(self, command, data=None):
        self.cs(1)
        self.dc(0)
        self.cs(0)
        self.spi.write(bytes((command,)))
        self.cs(1)
        if data is not None:
            self._data(data)

    def _data(self, data):
        self.cs(1)
        self.dc(1)
        self.cs(0)
        self.spi.write(bytes((data,)))
        self.cs(1)

    def _stream(self, data):
        self.cs(1)
        self.dc(1)
        self.cs(0)
        self.spi.write(data)
        self.cs(1)

    def _wait_idle(self):
        while self.busy.value() == 1:
            sleep_ms(10)

    def _hardware_reset(self):
        sleep_ms(10)
        self.reset(0)
        sleep_ms(10)
        self.reset(1)
        sleep_ms(10)
        self._wait_idle()

    def _initialize(self):
        self._hardware_reset()
        self._command(self.SET_SW_RESET)
        self._wait_idle()
        self._command(self.SET_TEMP_CONTROL, 0x80)
        self._command(self.SET_DISP_CTRL2, 0xB1)
        self._command(self.SET_MASTER_ACTIVATE)
        self._wait_idle()
        self._command(self.SET_TEMP_WRITE, 0x64)
        self._data(0x00)
        self._command(self.SET_DISP_CTRL2, 0x91)
        self._command(self.SET_MASTER_ACTIVATE)
        self._wait_idle()
        self._command(self.SET_WRITE_BORDER, 0x01)

    def _set_primary_ram(self):
        self._command(self.SET_DATA_MODE, 0x02)
        self._command(self.SET_RAMXPOS)
        self._data(0x31)
        self._data(0x00)
        self._command(self.SET_RAMYPOS)
        for value in (0x00, 0x00, 0x0F, 0x01):
            self._data(value)

    def _set_primary_alt_ram(self):
        self._command(self.SET_RAMXCOUNT, 0x31)
        self._command(self.SET_RAMYCOUNT, 0x00)
        self._data(0x00)

    def _set_slave_ram(self):
        self._command(self.SET_DATA_MODE_SLAVE, 0x03)
        self._command(self.SET_RAMXPOS_SLAVE)
        self._data(0x00)
        self._data(0x31)
        self._command(self.SET_RAMYPOS_SLAVE)
        for value in (0x00, 0x00, 0x0F, 0x01):
            self._data(value)

    def _set_slave_alt_ram(self):
        self._command(self.SET_RAMXCOUNT_SLAVE, 0x00)
        self._command(self.SET_RAMYCOUNT_SLAVE, 0x00)
        self._data(0x00)

    def _prepare_ram(self, count):
        self._set_primary_ram()
        self._set_primary_alt_ram()
        self._command(self.SET_WRITE_RAM)
        self._stream(b"\xFF" * count)
        self._set_primary_alt_ram()
        self._command(self.SET_WRITE_ALTRAM)
        self._stream(b"\x00" * count)
        self._set_slave_ram()
        self._set_slave_alt_ram()
        self._command(self.SET_WRITE_RAM_SLAVE)
        self._stream(b"\xFF" * count)
        self._set_slave_alt_ram()
        self._command(self.SET_WRITE_ALTRAM_SLAVE)
        self._stream(b"\x00" * count)

    def _update(self, mode):
        self._command(self.SET_DISP_CTRL2, mode)
        self._command(self.SET_MASTER_ACTIVATE)
        self._wait_idle()

    def update(self, data=None, mode=0xF7):
        """Load renderer bytes and refresh; 0xF7 is the full refresh mode."""
        if data is not None:
            if len(data) != len(self.buffer):
                raise ValueError("framebuffer has the wrong size")
            self.buffer[:] = data
        stream = BytesIO(self.buffer)
        while True:
            chunk = stream.read(50)
            if not chunk:
                break
            # The portable renderer uses set bits for black pixels. The
            # CrowPanel's SSD1683 RAM uses set bits for white pixels, as
            # verified by the direct panel smoke test, so invert only at this
            # board-specific boundary.
            chunk = bytes((value ^ 0xFF) for value in chunk)
            self._command(self.SET_WRITE_RAM_SLAVE)
            self._stream(chunk)
            stream.seek(-1, 1)
            chunk = stream.read(50)
            if not chunk:
                break
            chunk = bytes((value ^ 0xFF) for value in chunk)
            self._command(self.SET_WRITE_RAM)
            self._stream(chunk)
        stream.close()
        self._update(mode)

    def force_full_refresh(self):
        self.update(mode=0xF7)
