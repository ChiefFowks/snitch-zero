"""'Have I moved?' without GPS.

We fingerprint the nearby Wi-Fi access points. When the set changes a lot, you're
somewhere new. A tracker seen in several different places over time is following you.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import time


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / max(1, len(a | b))


class PlaceTracker:
    def __init__(self, interval_s: float = 60.0, threshold: float = 0.25):
        self.interval_s = interval_s
        self.threshold = threshold
        self.available = shutil.which("nmcli") is not None
        self.current: str | None = None
        self._fp: set = set()
        self._count = 0
        self._stop = threading.Event()

    def observe(self, bssids: set) -> str | None:
        """Feed a Wi-Fi scan. Returns the current place id."""
        if not bssids:
            return self.current
        if self.current is None or jaccard(bssids, self._fp) < self.threshold:
            self._count += 1
            self.current = f"place-{self._count}"
            self._fp = set(bssids)
        else:
            self._fp = self._fp | bssids  # learn the area as we see more of it
        return self.current

    def _scan(self) -> set:
        try:
            out = subprocess.run(["nmcli", "-t", "-f", "BSSID", "dev", "wifi", "list", "--rescan", "auto"],
                                 capture_output=True, text=True, timeout=15).stdout
        except (OSError, subprocess.SubprocessError):
            return set()
        return {line.replace("\\:", ":").strip().upper() for line in out.splitlines() if line.strip()}

    def start(self) -> None:
        if not self.available:
            return

        def loop():
            while not self._stop.is_set():
                self.observe(self._scan())
                self._stop.wait(self.interval_s)

        threading.Thread(target=loop, daemon=True, name="places").start()

    def stop(self) -> None:
        self._stop.set()
