"""Detect which CardputerZero we're on and pick the best features for it."""

from __future__ import annotations

import glob
import os
from dataclasses import dataclass, field

from .battery import Battery, FakeBattery
from .imu import FakeHeading, HeadingTracker, detect_imu


@dataclass
class Hardware:
    model: str                       # "standard", "lite" or "unknown"
    hunt_mode: str                   # "sweep" or "hotcold"
    heading: object | None           # HeadingTracker / FakeHeading / None
    battery: object                  # Battery / FakeBattery
    imu_name: str | None = None
    camera: bool = False
    bluetooth: bool = False
    notes: list[str] = field(default_factory=list)

    def summary_lines(self) -> list[str]:
        lines = [
            f"Model: {self.model}",
            f"Hunt mode: {'Sweep radar' if self.hunt_mode == 'sweep' else 'Hot/cold'}",
            f"IMU: {self.imu_name or 'none'}",
            f"Battery: {getattr(self.battery, 'source', 'none')}",
            f"Camera: {'yes' if self.camera else 'no'}",
            f"Bluetooth: {'yes' if self.bluetooth else 'NOT FOUND'}",
        ]
        return lines + self.notes


def _has_camera() -> bool:
    if glob.glob("/dev/video*"):
        return True
    return bool(glob.glob("/sys/firmware/devicetree/base/soc/*/*camera*"))


def _has_bluetooth() -> bool:
    return bool(glob.glob("/sys/class/bluetooth/hci*"))


def detect(hunt_override: str = "auto", demo: bool = False) -> Hardware:
    if demo:
        mode = "sweep" if hunt_override == "auto" else hunt_override
        return Hardware("demo", mode, FakeHeading(),
                        FakeBattery(), imu_name="simulated", camera=True, bluetooth=True,
                        notes=["Demo mode: simulated devices"])

    imu = None
    try:
        imu = detect_imu()
    except Exception:
        imu = None
    camera = _has_camera()
    battery = Battery.detect()
    notes: list[str] = []

    # The standard model ships with the IMU and camera; the Lite has neither.
    if imu is not None:
        model = "standard"
    elif camera:
        model = "standard"
        notes.append("Camera found but no IMU driver: see README")
    else:
        model = "lite" if os.path.exists("/proc/device-tree") else "unknown"

    heading = HeadingTracker(imu) if imu is not None else None
    mode = "sweep" if heading is not None else "hotcold"
    if hunt_override == "hotcold":
        mode = "hotcold"
    elif hunt_override == "sweep" and heading is None:
        notes.append("Sweep needs an IMU: using hot/cold")

    if not battery.available:
        notes.append("Fuel gauge not found")

    return Hardware(model, mode, heading, battery,
                    imu_name=getattr(imu, "name", None), camera=camera,
                    bluetooth=_has_bluetooth(), notes=notes)
