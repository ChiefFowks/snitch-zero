"""Hunt mode: follow one device to its strongest signal point.

sweep   (standard model, has IMU): the user turns in a circle; we bin smoothed
        RSSI by heading and point an arrow at the strongest direction.
hotcold (Lite, or no IMU): no direction, just distance band + warmer/colder trend.
"""

from __future__ import annotations

import time
from collections import deque

from .rssi import Ema, Smoother, band, strength

BIN_DEG = 15
NBINS = 360 // BIN_DEG
SWEEP_DONE_BINS = NBINS - 2   # ~330° covered counts as a full sweep


class HuntSession:
    def __init__(self, key: str, label: str, mode: str, tx_power: int | None = None):
        self.key, self.label, self.mode, self.tx_power = key, label, mode, tx_power
        self.smooth = Smoother(q=1.0, r=8.0)
        self.fast, self.slow = Ema(0.35), Ema(0.06)
        self.rssi: float | None = None
        self.last_update = time.monotonic()
        self.history: deque = deque(maxlen=48)
        self.heading = 0.0
        self.reset_sweep()

    # --- state ---------------------------------------------------------------

    def reset_sweep(self) -> None:
        self.bins: list[float | None] = [None] * NBINS
        self.locked = False

    @property
    def covered(self) -> int:
        return sum(1 for b in self.bins if b is not None)

    @property
    def progress(self) -> float:
        return min(1.0, self.covered / SWEEP_DONE_BINS)

    @property
    def lost(self) -> bool:
        return time.monotonic() - self.last_update > 8

    def update(self, rssi: float | None, heading: float | None = None) -> None:
        if heading is not None:
            self.heading = heading
        if rssi is None:
            return
        self.last_update = time.monotonic()
        self.rssi = self.smooth.update(rssi)
        self.fast.update(self.rssi)
        self.slow.update(self.rssi)
        self.history.append(self.rssi)
        if self.mode == "sweep" and heading is not None:
            i = int(heading // BIN_DEG) % NBINS
            prev = self.bins[i]
            self.bins[i] = self.rssi if prev is None else prev + 0.4 * (self.rssi - prev)
            if not self.locked and self.covered >= SWEEP_DONE_BINS:
                self.locked = True

    # --- derived values for the UI -----------------------------------------------

    @property
    def band(self):
        return band(self.rssi if self.rssi is not None else -100, self.tx_power)

    @property
    def strength(self) -> float:
        return strength(self.rssi if self.rssi is not None else -100)

    @property
    def phase(self) -> str:
        if self.rssi is not None and self.band[0] == "VERY CLOSE":
            return "close"
        if self.mode == "sweep":
            return "locked" if self.locked else "sweep"
        return "tracking"

    @property
    def trend(self) -> str:
        if self.phase == "close":
            return "HOT"
        if self.fast.v is None or self.slow.v is None or len(self.history) < 6:
            return "WAIT"
        d = self.fast.v - self.slow.v
        if d > 1.5:
            return "WARMER"
        if d < -1.5:
            return "COLDER"
        return "STEADY"

    def bearing(self) -> float | None:
        """Absolute heading (deg) of the strongest smoothed bin."""
        vals = self.bins
        if self.covered < 4:
            return None
        floor = min(v for v in vals if v is not None)
        filled = [v if v is not None else floor for v in vals]
        best_i, best = 0, -1e9
        for i in range(NBINS):
            s = 0.25 * filled[i - 1] + 0.5 * filled[i] + 0.25 * filled[(i + 1) % NBINS]
            if s > best:
                best_i, best = i, s
        return best_i * BIN_DEG + BIN_DEG / 2

    def relative_bearing(self) -> float | None:
        """-180..180: where to turn from where the device points now."""
        b = self.bearing()
        if b is None:
            return None
        return (b - self.heading + 540) % 360 - 180

    def instruction(self) -> str:
        if self.lost:
            return "Signal lost: step back"
        ph = self.phase
        if ph == "close":
            return "Within arm's reach"
        if ph == "sweep":
            return f"Turn slowly {int(self.progress * 360)}/360"
        if ph == "locked":
            rel = self.relative_bearing() or 0
            if abs(rel) <= 15:
                return "Ahead: walk forward"
            side = "right" if rel > 0 else "left"
            return f"Turn {abs(int(rel))} {side}"
        return {"WARMER": "Warmer: keep going", "COLDER": "Colder: turn back",
                "STEADY": "Try another direction", "WAIT": "Hold still a moment"}[self.trend]

    def radar_samples(self) -> list[tuple[float, float, bool]]:
        """(heading relative to device, 0..1 strength, is_peak) per filled bin."""
        filled = [(i, v) for i, v in enumerate(self.bins) if v is not None]
        if not filled:
            return []
        lo = min(v for _, v in filled)
        hi = max(v for _, v in filled)
        span = max(4.0, hi - lo)
        b = self.bearing()
        out = []
        for i, v in filled:
            ang = i * BIN_DEG + BIN_DEG / 2
            rel = (ang - self.heading) % 360
            peak = self.locked and b is not None and abs((ang - b + 540) % 360 - 180) < BIN_DEG
            out.append((rel, (v - lo) / span, peak))
        return out

    def beep_strength(self) -> float:
        return self.strength
