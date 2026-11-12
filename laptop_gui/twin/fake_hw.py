
# fake circuitpython modules (board, busio, sdcardio, storage) for the twin

import sys
import types

current = None   # running Twin


class _Board(types.ModuleType):
    # any pin name returns a string
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        return f"board.{name}"


class I2C:
    def __init__(self, scl, sda, frequency=100000, **kwargs):
        self.pins = (scl, sda)


class SPI:
    def __init__(self, clock, MOSI=None, MISO=None, **kwargs):
        self.pins = (clock, MOSI, MISO)


class UART:
    # radio
    def __init__(self, tx, rx, baudrate=9600, timeout=1, **kwargs):
        self.baudrate = baudrate
        self.timeout = timeout

    def write(self, data):
        return current.on_radio_write(data)

    def read(self, nbytes=None):
        return current.on_radio_read(nbytes)

    @property
    def in_waiting(self):
        return current.radio_in_waiting()


class SDCard:
    def __init__(self, spi, cs, baudrate=8000000):
        if current.faults["sd_removed"]:
            raise OSError(19, "No SD card")


class VfsFat:
    def __init__(self, block_device):
        self.block_device = block_device


def mount(filesystem, mount_path, readonly=False):
    current.sd_mount_path = mount_path


def install():
    if "busio" in sys.modules and getattr(sys.modules["busio"], "IS_TWIN_FAKE", False):
        return

    board = _Board("board")

    busio = types.ModuleType("busio")
    busio.IS_TWIN_FAKE = True
    busio.I2C, busio.SPI, busio.UART = I2C, SPI, UART

    sdcardio = types.ModuleType("sdcardio")
    sdcardio.SDCard = SDCard

    storage = types.ModuleType("storage")
    storage.VfsFat, storage.mount = VfsFat, mount

    sys.modules.update({"board": board, "busio": busio, "sdcardio": sdcardio, "storage": storage})

    from twin import fake_sensors
    fake_sensors.install()
