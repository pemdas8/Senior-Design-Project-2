
# fake GPS (PA1010D) and IMU (ICM-20948) drivers, same API as the adafruit libraries
# values returned get saved in twin.truth

import math
import random
import sys
import time
import types

from twin import fake_hw

GPS_ADDRESS = 0x10
IMU_ADDRESS = 0x69


class World:
    # device on a table near OSU, slowly turning

    def __init__(self, fix_after_s):
        self.start = time.monotonic()
        self.fix_after_s = fix_after_s

    def t(self):
        return time.monotonic() - self.start

    def gps(self):
        t = self.t()
        if t < self.fix_after_s:
            return {"has_fix": False, "satellites": int(t / 3) % 4,
                    "latitude": None, "longitude": None, "altitude_m": None}
        return {
            "has_fix": True,
            "satellites": 7 + int(t / 20) % 3,
            "latitude": round(36.122500 + 0.00002 * math.sin(t / 30), 6),
            "longitude": round(-97.069800 + 0.00002 * math.cos(t / 30), 6),
            "altitude_m": round(292.4 + random.gauss(0, 0.3), 1),
        }

    def acceleration(self):
        return (random.gauss(0, 0.05), random.gauss(0, 0.05), 9.81 + random.gauss(0, 0.05))

    def gyro(self):
        return (random.gauss(0, 0.01), random.gauss(0, 0.01), 0.1 * math.sin(self.t() / 5))

    def magnetic(self):
        heading = 0.1 * self.t()
        return (25 * math.cos(heading), 25 * math.sin(heading), -40 + random.gauss(0, 0.5))


def _check_address(name, address, expected):
    if address != expected:
        raise ValueError(f"No I2C device at address: 0x{address:x} ({name} is at 0x{expected:x})")


class GPS_GtopI2C:

    def __init__(self, i2c_bus, address=GPS_ADDRESS, debug=False, timeout=5.0):
        _check_address("GPS", address, GPS_ADDRESS)
        self.twin = fake_hw.current
        self.has_fix = False
        self.satellites = None
        self.latitude = None
        self.longitude = None
        self.altitude_m = None

    def update(self):
        twin = self.twin
        twin.gps_reads += 1
        g = twin.world.gps()
        if twin.faults["gps_no_fix"]:
            g.update(has_fix=False, latitude=None, longitude=None, altitude_m=None)
        self.has_fix = g["has_fix"]
        self.satellites = g["satellites"]
        self.latitude = g["latitude"]
        self.longitude = g["longitude"]
        self.altitude_m = g["altitude_m"]
        twin.truth["gps"] = g
        return True


class ICM20948:

    def __init__(self, i2c_bus, address=IMU_ADDRESS):
        _check_address("IMU", address, IMU_ADDRESS)
        self.twin = fake_hw.current

    def _read(self, name):
        twin = self.twin
        if twin.faults["imu_unplugged"]:
            raise OSError(19, "No such device")
        twin.imu_reads += 1
        value = getattr(twin.world, name)()
        twin.truth[name] = value
        return value

    @property
    def acceleration(self):
        return self._read("acceleration")

    @property
    def gyro(self):
        return self._read("gyro")

    @property
    def magnetic(self):
        return self._read("magnetic")


def install():
    gps_mod = types.ModuleType("firmware.adafruit_gps.adafruit_gps")
    gps_mod.GPS_GtopI2C = GPS_GtopI2C
    imu_mod = types.ModuleType("firmware.adafruit_imu.adafruit_icm20x")
    imu_mod.ICM20948 = ICM20948

    gps_pkg = types.ModuleType("firmware.adafruit_gps")
    gps_pkg.adafruit_gps = gps_mod
    imu_pkg = types.ModuleType("firmware.adafruit_imu")
    imu_pkg.adafruit_icm20x = imu_mod
    firmware = types.ModuleType("firmware")
    firmware.adafruit_gps, firmware.adafruit_imu = gps_pkg, imu_pkg

    sys.modules.update({
        "firmware": firmware,
        "firmware.adafruit_gps": gps_pkg,
        "firmware.adafruit_gps.adafruit_gps": gps_mod,
        "firmware.adafruit_imu": imu_pkg,
        "firmware.adafruit_imu.adafruit_icm20x": imu_mod,
    })
