"""Local detection log (JSON lines). Nothing is uploaded."""

from __future__ import annotations

import json
import time
from collections import deque

from .config import DATA_DIR, LOG_FILE
from .models import Detection


class Logbook:
    def __init__(self, path=LOG_FILE, keep: int = 200):
        self.path = path
        self.recent: deque = deque(maxlen=keep)
        try:
            with open(self.path) as f:
                for line in f:
                    try:
                        self.recent.append(json.loads(line))
                    except ValueError:
                        pass
        except OSError:
            pass

    def add(self, d: Detection, place: str | None = None) -> None:
        entry = {"t": int(time.time()), "cat": d.category.value, "label": d.label,
                 "conf": round(d.confidence, 2), "addr": d.address, "rssi": int(d.rssi),
                 "following": d.following, "place": place, "evidence": d.evidence}
        self.recent.append(entry)
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a") as f:
                f.write(json.dumps(entry) + "\n")
        except OSError:
            pass

    def latest(self, n: int = 50) -> list[dict]:
        return list(self.recent)[-n:][::-1]
