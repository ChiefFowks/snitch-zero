"""Signal smoothing and distance bands.

Bluetooth RSSI jumps around by 5-10 dB from one packet to the next, so we use a
small 1-D Kalman filter, then map to rough distance bands instead of meters.
"""

from __future__ import annotations


class Smoother:
    def __init__(self, q: float = 0.6, r: float = 9.0):
        self.q, self.r = q, r      # process / measurement noise
        self.x: float | None = None
        self.p = 10.0

    def update(self, z: float) -> float:
        if self.x is None:
            self.x = float(z)
            return self.x
        self.p += self.q
        k = self.p / (self.p + self.r)
        self.x += k * (z - self.x)
        self.p *= (1 - k)
        return self.x


class Ema:
    def __init__(self, alpha: float):
        self.alpha = alpha
        self.v: float | None = None

    def update(self, z: float) -> float:
        self.v = z if self.v is None else self.v + self.alpha * (z - self.v)
        return self.v


# (min rssi, name, subtitle, radar radius fraction)
BANDS = [
    (-52, "VERY CLOSE", "< 1 m", 0.08),
    (-66, "NEAR", "~1-3 m", 0.42),
    (-80, "SAME ROOM", "~3-10 m", 0.72),
    (-200, "FAR", "10 m +", 0.95),
]


def band(rssi: float, tx_power: int | None = None):
    """Return (name, subtitle, radius fraction). tx_power shifts thresholds if known."""
    adj = 0.0
    if tx_power is not None and -30 <= tx_power <= 10:
        # Typical BLE tags advertise ~-59 dBm @ 1 m. Normalize toward that.
        adj = (-59 - tx_power) * 0.5 if tx_power < -20 else 0.0
    r = rssi + adj
    for lo, name, sub, frac in BANDS:
        if r >= lo:
            return name, sub, frac
    return BANDS[-1][1:]


def strength(rssi: float) -> float:
    """0..1 for meters and bars."""
    return max(0.0, min(1.0, (rssi + 95) / 55))
