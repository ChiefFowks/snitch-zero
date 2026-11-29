"""Battery level from the BQ27220 fuel gauge.

Tries the Linux power_supply class first (bq27xxx kernel driver), then talks
to the BQ27220 directly over I2C with smbus2. Returns None if neither works.
"""

from __future__ import annotations

import glob
import os
import time
from dataclasses import dataclass


@dataclass
class BatteryState:
    percent: int
    charging: bool
    minutes_left: int | None   # time to empty at the current draw, if known
    source: str


def _read(path: str) -> str | None:
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


class SysfsBattery:
    def __init__(self, path: str):
        self.path = path
        self.name = os.path.basename(path)

    @classmethod
    def find(cls) -> "SysfsBattery | None":
        for p in sorted(glob.glob("/sys/class/power_supply/*")):
            if _read(os.path.join(p, "type")) == "Battery" and _read(os.path.join(p, "capacity")) is not None:
                return cls(p)
        return None

    def read(self) -> BatteryState | None:
        cap = _read(os.path.join(self.path, "capacity"))
        if cap is None:
            return None
        status = (_read(os.path.join(self.path, "status")) or "").lower()
        minutes = None
        tte = _read(os.path.join(self.path, "time_to_empty_now"))
        if tte and tte.lstrip("-").isdigit() and int(tte) > 0:
            minutes = int(tte) // 60
        else:
            # Estimate from charge/current if the driver exposes them (µAh / µA).
            charge = _read(os.path.join(self.path, "charge_now"))
            current = _read(os.path.join(self.path, "current_now"))
            try:
                c, i = abs(int(charge)), abs(int(current))
                if i > 0:
                    minutes = int(c / i * 60)
            except (TypeError, ValueError):
                pass
        return BatteryState(int(cap), status in ("charging", "full"), minutes, f"sysfs:{self.name}")


class Bq27220I2C:
    """Direct register reads. Standard commands from the BQ27220 datasheet."""
    ADDR = 0x55
    REG_BATTERY_STATUS = 0x0A
    REG_CURRENT = 0x0C
    REG_TIME_TO_EMPTY = 0x16
    REG_SOC = 0x2C

    def __init__(self, bus_num: int = 1):
        from smbus2 import SMBus  # type: ignore
        self.bus = SMBus(bus_num)
        self.bus_num = bus_num
        self.bus.read_word_data(self.ADDR, self.REG_SOC)  # raises if absent

    @classmethod
    def find(cls) -> "Bq27220I2C | None":
        for bus in (1, 0, 10, 11):
            try:
                return cls(bus)
            except Exception:
                continue
        return None

    def read(self) -> BatteryState | None:
        try:
            soc = self.bus.read_word_data(self.ADDR, self.REG_SOC)
            cur = self.bus.read_word_data(self.ADDR, self.REG_CURRENT)
            tte = self.bus.read_word_data(self.ADDR, self.REG_TIME_TO_EMPTY)
        except OSError:
            return None
        if cur >= 0x8000:
            cur -= 0x10000  # signed mA, positive = charging
        minutes = None if tte in (0, 0xFFFF) else tte
        return BatteryState(max(0, min(100, soc)), cur > 0, minutes, f"i2c-{self.bus_num}:0x55")


class Battery:
    """Facade with caching so the UI can call read() every frame."""

    def __init__(self, backend=None, poll_s: float = 10.0):
        self.backend = backend
        self.poll_s = poll_s
        self._last = 0.0
        self._state: BatteryState | None = None

    @classmethod
    def detect(cls) -> "Battery":
        backend = SysfsBattery.find()
        if backend is None:
            backend = Bq27220I2C.find()
        return cls(backend)

    @property
    def available(self) -> bool:
        return self.backend is not None

    @property
    def source(self) -> str:
        if self.backend is None:
            return "none"
        return getattr(self.backend, "name", None) or type(self.backend).__name__

    def read(self) -> BatteryState | None:
        now = time.monotonic()
        if self.backend and (now - self._last > self.poll_s or self._state is None):
            self._last = now
            self._state = self.backend.read()
        return self._state


class FakeBattery:
    """Used by --demo: slowly drains."""

    def __init__(self, start: int = 72):
        self.t0 = time.time()
        self.start = start
        self.available = True
        self.source = "demo"

    def read(self) -> BatteryState:
        pct = max(5, self.start - int((time.time() - self.t0) / 60))
        return BatteryState(pct, False, pct * 3, "demo")
