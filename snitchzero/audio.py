"""Beeps through the built-in speaker (pygame.mixer). Silent no-op if unavailable."""

from __future__ import annotations

import math
import time
from array import array

RATE = 22050


def _tone(freq: float, ms: int, vol: float = 0.35) -> bytes:
    n = int(RATE * ms / 1000)
    fade = max(1, int(RATE * 0.004))
    buf = array("h")
    for i in range(n):
        env = min(1.0, i / fade, (n - i) / fade)
        buf.append(int(32767 * vol * env * math.sin(2 * math.pi * freq * i / RATE)))
    return buf.tobytes()


class Beeper:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self.ok = False
        self._next = 0.0
        try:
            import pygame  # type: ignore
            pygame.mixer.init(frequency=RATE, size=-16, channels=1)
            self.tick = pygame.mixer.Sound(buffer=_tone(1800, 30))
            self.alert = pygame.mixer.Sound(buffer=_tone(1200, 120) + _tone(1600, 160))
            self.ok = True
        except Exception:
            pass

    def play_alert(self) -> None:
        if self.ok and self.enabled:
            self.alert.play()

    def geiger(self, strength01: float) -> None:
        """Call every frame while hunting. Clicks faster as the signal gets stronger."""
        if not (self.ok and self.enabled):
            return
        now = time.monotonic()
        if now >= self._next:
            self.tick.play()
            interval = 1.4 - 1.28 * max(0.0, min(1.0, strength01))  # 1.4 s .. 0.12 s
            self._next = now + interval
