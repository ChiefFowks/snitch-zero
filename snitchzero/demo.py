"""Simulated devices so SnitchZero can be tried on any computer (--demo)."""

from __future__ import annotations

import math
import random
import threading
import time

from .models import Advert

TAG_ADDR = "E8:4F:A2:31:7C:9C"
TAG_BEARING = 35.0


def _uuid16(u: str) -> str:
    return f"0000{u}-0000-1000-8000-00805f9b34fb"


class DemoScanner:
    def __init__(self, out, heading=None):
        self.out = out
        self.heading = heading        # FakeHeading or None
        self.mode = "continuous"
        self.error = None
        self.running = False
        self._stop = threading.Event()
        self._t0 = time.time()

    def set_mode(self, mode: str) -> None:
        self.mode = mode

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True, name="demo").start()

    def stop(self) -> None:
        self._stop.set()

    def tag_rssi(self, now: float) -> float:
        # Slow 90 s cycle: far -> near -> very close, so every hunt phase shows up.
        base = -68 + 23 * (0.5 - 0.5 * math.cos((now - self._t0) / 90 * 2 * math.pi))
        if self.heading is not None:
            diff = math.radians((self.heading.heading - TAG_BEARING + 540) % 360 - 180)
            base += 6 * math.cos(diff) - 3   # body-shield effect: weaker when facing away
        return base + random.gauss(0, 2.5)

    def snapshot(self, now: float) -> list[Advert]:
        ads = [
            Advert(TAG_ADDR, int(self.tag_rssi(now)), None, {}, [_uuid16("fd5a")], {}, None, -59, "le", now),
            Advert("C4:AB:12:66:0E:51", int(-63 + random.gauss(0, 3)), None, {0x01AB: b"\x02\x15\x00"},
                   [], {}, None, None, "le", now),
            Advert("98:D3:31:F5:2A:11", int(-57 + random.gauss(0, 2)), "HC-05", {}, [], {}, 0x001F00,
                   None, "classic", now),
            # An AirTag near its owner: normal, should NOT be flagged.
            Advert("F1:22:33:44:55:66", int(-75 + random.gauss(0, 3)), None, {0x004C: b"\x12\x02\x00\x01"},
                   [], {}, None, None, "le", now),
        ]
        for i in range(6):  # background noise: headphones, phones, etc.
            ads.append(Advert(f"5A:00:00:00:00:{i:02X}", int(-85 + random.gauss(0, 5)), None,
                              {0x0075: bytes([i])}, [], {}, None, None, "le", now))
        return ads

    def prime(self, engine) -> None:
        """Pretend the SmartTag has been with us for 38 min across 3 places."""
        now = time.time()
        for i, place in enumerate(("place-1", "place-2", "place-3")):
            ad = Advert(TAG_ADDR, -70, None, {}, [_uuid16("fd5a")], {}, None, -59, "le",
                        now - 38 * 60 + i * 60)
            engine.process(ad, place)

    def _run(self) -> None:
        self.running = True
        while not self._stop.is_set():
            for ad in self.snapshot(time.time()):
                self.out.put(ad)
            self._stop.wait(0.25)
        self.running = False
