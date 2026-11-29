"""Gyro + accelerometer access and a heading tracker for sweep mode.

The CardputerZero standard model has a 6-axis IMU (no magnetometer), so heading
is *relative*: we integrate the gyro around the gravity axis. That works however
the user holds the device, because the accelerometer tells us which way is down.

Backends, tried in order:
  1. Linux IIO sysfs (/sys/bus/iio/devices/*) — kernel driver for BMI270, BMI160,
     MPU6050/6886, ICM42xxx, LSM6DS*, etc.
  2. MPU6886 / MPU6050 directly over I2C (smbus2), used on older M5 hardware.
The Lite model has no IMU, so detect() returns None and the app uses hot/cold mode.
"""

from __future__ import annotations

import glob
import math
import os
import time


def _read_float(path: str) -> float | None:
    try:
        with open(path) as f:
            return float(f.read().strip())
    except (OSError, ValueError):
        return None


class IioImu:
    def __init__(self, path: str):
        self.path = path
        self.name = (open(os.path.join(path, "name")).read().strip()
                     if os.path.exists(os.path.join(path, "name")) else os.path.basename(path))
        self.gscale = _read_float(os.path.join(path, "in_anglvel_scale")) or 1.0   # rad/s per LSB
        self.ascale = _read_float(os.path.join(path, "in_accel_scale")) or 1.0
        self.has_accel = os.path.exists(os.path.join(path, "in_accel_x_raw"))

    @classmethod
    def find(cls) -> "IioImu | None":
        for p in sorted(glob.glob("/sys/bus/iio/devices/iio:device*")):
            if os.path.exists(os.path.join(p, "in_anglvel_z_raw")):
                return cls(p)
        return None

    def gyro_dps(self) -> tuple[float, float, float] | None:
        vals = [_read_float(os.path.join(self.path, f"in_anglvel_{a}_raw")) for a in "xyz"]
        if None in vals:
            return None
        return tuple(math.degrees(v * self.gscale) for v in vals)  # type: ignore

    def accel(self) -> tuple[float, float, float] | None:
        if not self.has_accel:
            return None
        vals = [_read_float(os.path.join(self.path, f"in_accel_{a}_raw")) for a in "xyz"]
        if None in vals:
            return None
        return tuple(v * self.ascale for v in vals)  # type: ignore


class Mpu6886I2C:
    WHO_AM_I = 0x75
    IDS = {0x19: "MPU6886", 0x68: "MPU6050", 0x70: "MPU6500", 0x71: "MPU9250"}

    def __init__(self, bus_num: int, addr: int):
        from smbus2 import SMBus  # type: ignore
        self.bus = SMBus(bus_num)
        self.addr = addr
        who = self.bus.read_byte_data(addr, self.WHO_AM_I)
        if who not in self.IDS:
            raise OSError(f"unknown IMU id {who:#x}")
        self.name = self.IDS[who]
        self.bus.write_byte_data(addr, 0x6B, 0x00)  # wake
        time.sleep(0.05)
        self.bus.write_byte_data(addr, 0x1B, 0x18)  # gyro ±2000 dps
        self.bus.write_byte_data(addr, 0x1C, 0x10)  # accel ±8 g
        self.has_accel = True

    @classmethod
    def find(cls) -> "Mpu6886I2C | None":
        for bus in (1, 0, 10, 11):
            for addr in (0x68, 0x69):
                try:
                    return cls(bus, addr)
                except Exception:
                    continue
        return None

    def _vec(self, reg: int, scale: float) -> tuple[float, float, float]:
        raw = self.bus.read_i2c_block_data(self.addr, reg, 6)
        out = []
        for i in range(0, 6, 2):
            v = (raw[i] << 8) | raw[i + 1]
            if v >= 0x8000:
                v -= 0x10000
            out.append(v * scale)
        return tuple(out)  # type: ignore

    def gyro_dps(self):
        try:
            return self._vec(0x43, 2000 / 32768)
        except OSError:
            return None

    def accel(self):
        try:
            return self._vec(0x3B, 8 / 32768)
        except OSError:
            return None


def detect_imu():
    imu = IioImu.find()
    if imu is not None and imu.gyro_dps() is not None:
        return imu
    try:
        return Mpu6886I2C.find()
    except ImportError:
        return None


class HeadingTracker:
    """Integrates yaw rate around the gravity vector into a relative heading (deg)."""

    def __init__(self, imu):
        self.imu = imu
        self.heading = 0.0
        self.bias = (0.0, 0.0, 0.0)
        self.up = (0.0, 0.0, 1.0)
        self._t = time.monotonic()

    def calibrate(self, seconds: float = 0.8) -> None:
        """Average gyro while still to remove bias. Call when the user locks a target."""
        samples = []
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            g = self.imu.gyro_dps()
            if g:
                samples.append(g)
            time.sleep(0.01)
        if samples:
            n = len(samples)
            self.bias = tuple(sum(s[i] for s in samples) / n for i in range(3))  # type: ignore
        self.reset()

    def reset(self) -> None:
        self.heading = 0.0
        self._t = time.monotonic()

    def update(self) -> float:
        now = time.monotonic()
        dt = min(0.2, now - self._t)
        self._t = now
        g = self.imu.gyro_dps()
        if g is None:
            return self.heading
        a = self.imu.accel()
        if a:
            n = math.sqrt(sum(c * c for c in a)) or 1.0
            # At rest the accelerometer reads +1 g pointing UP. Low-pass it so hand shake doesn't wobble it.
            self.up = tuple(0.9 * d + 0.1 * (c / n) for d, c in zip(self.up, a))  # type: ignore
        dn = math.sqrt(sum(c * c for c in self.up)) or 1.0
        rate = sum((gi - bi) * (di / dn) for gi, bi, di in zip(g, self.bias, self.up))
        if abs(rate) < 0.8:   # deadband against drift
            rate = 0.0
        self.heading = (self.heading - rate * dt) % 360.0  # clockwise-positive
        return self.heading


class FakeHeading:
    """Demo heading: the 'user' turns slowly, like a real sweep."""

    def __init__(self, dps: float = 40.0):
        self.dps = dps
        self.heading = 0.0
        self._t = time.monotonic()

    def calibrate(self, seconds: float = 0.0) -> None:
        self.reset()

    def reset(self) -> None:
        self.heading = 0.0
        self._t = time.monotonic()

    def update(self) -> float:
        now = time.monotonic()
        self.heading = (self.heading + self.dps * (now - self._t)) % 360.0
        self._t = now
        return self.heading
