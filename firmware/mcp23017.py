"""Small MCP23017 register adapter with no MicroPython imports."""


class MCP23017:
    IODIRA = 0x00
    IODIRB = 0x01
    GPIOA = 0x12
    GPIOB = 0x13
    GPPUA = 0x0C
    GPPUB = 0x0D

    def __init__(self, i2c, address=0x27):
        self.i2c = i2c
        self.address = address
        self._output_shadow = {"A": 0, "B": 0}

    def read_register(self, register):
        return self.i2c.readfrom_mem(self.address, register, 1)[0]

    def write_register(self, register, value):
        self.i2c.writeto_mem(self.address, register, bytes((value & 0xFF,)))

    def read_port(self, port):
        return self.read_register(self.GPIOA if port == "A" else self.GPIOB)

    def write_port(self, port, value):
        value &= 0xFF
        self._output_shadow[port] = value
        self.write_register(self.GPIOA if port == "A" else self.GPIOB, value)

    def configure(self, port, output_mask=0, pullup_mask=0):
        """Configure selected output bits and pull-ups on the remaining inputs."""
        if port not in ("A", "B"):
            raise ValueError("MCP23017 port must be A or B")
        iodir = 0xFF & ~output_mask
        iodir_register = self.IODIRA if port == "A" else self.IODIRB
        pullup_register = self.GPPUA if port == "A" else self.GPPUB
        self.write_register(iodir_register, iodir)
        self.write_register(pullup_register, pullup_mask & ~output_mask)

    def set_mask(self, port, mask, value):
        current = self._output_shadow[port]
        current = (current & ~mask) | (value & mask)
        self.write_port(port, current)

    def release_mask(self, port, mask):
        self.set_mask(port, mask, 0)

