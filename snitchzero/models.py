"""Shared data types."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum


class Category(str, Enum):
    SKIMMER = "skimmer"
    TRACKER = "tracker"
    GLASSES = "glasses"
    ALPR = "alpr"

    @property
    def title(self) -> str:
        return {"skimmer": "SKIMMER", "tracker": "TRACKER", "glasses": "GLASSES", "alpr": "ALPR"}[self.value]


@dataclass
class Advert:
    """One Bluetooth observation (BLE advertisement or Classic inquiry result)."""
    address: str
    rssi: int
    name: str | None = None
    manufacturer_data: dict[int, bytes] = field(default_factory=dict)
    service_uuids: list[str] = field(default_factory=list)
    service_data: dict[str, bytes] = field(default_factory=dict)
    device_class: int | None = None      # Bluetooth Classic Class of Device
    tx_power: int | None = None
    transport: str = "le"                # "le" or "classic"
    ts: float = field(default_factory=time.time)


@dataclass
class Detection:
    key: str
    category: Category
    label: str
    confidence: float
    evidence: list[str]
    address: str
    first_seen: float
    last_seen: float
    rssi: float
    raw_rssi: int
    tx_power: int | None = None
    places: set = field(default_factory=set)
    following: bool = False
    alerted: bool = False

    @property
    def level(self) -> str:
        if self.confidence >= 0.75:
            return "HIGH"
        if self.confidence >= 0.5:
            return "MED"
        return "LOW"

    def minutes_tracked(self, now: float | None = None) -> float:
        return ((now or time.time()) - self.first_seen) / 60.0
