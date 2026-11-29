"""Turn raw Bluetooth observations into scored detections.

Every detector returns (label, confidence 0..1, evidence lines) or None, so the
UI can always show *why* something was flagged.
"""

from __future__ import annotations

import re
import time

from .models import Advert, Category, Detection
from .rssi import Smoother

BASE_UUID_SUFFIX = "-0000-1000-8000-00805f9b34fb"


def short_uuid(uuid: str) -> str:
    u = uuid.lower()
    if u.endswith(BASE_UUID_SUFFIX) and u.startswith("0000"):
        return u[4:8]
    return u


def _hex(s: str) -> int:
    return int(s, 16)


def is_uncategorized_cod(cod: int | None) -> bool:
    return cod is not None and ((cod >> 8) & 0x1F) == 0x1F


class Detectors:
    def __init__(self, sig: dict):
        self.sig = sig
        g = sig["glasses"]
        self.glasses_ids = {_hex(k): v for k, v in g["company_ids"].items()}
        self.glasses_names = [re.compile(p, re.I) for p in g["name_patterns"]]
        s = sig["skimmer"]
        self.skim_names = [re.compile(p, re.I) for p in s["name_patterns"]]
        self.skim_prefixes = tuple(p.upper() for p in s["mac_prefixes"])
        self.skim_strong = s["strong_rssi"]
        t = sig["tracker"]
        self.apple_id = _hex(t["apple_company_id"])
        self.apple_type = _hex(t["apple_findmy_type"])
        self.apple_sep_len = _hex(t["apple_separated_len"])
        self.tracker_uuids = {k.lower(): v for k, v in t["service_uuids"].items()}
        self.fmdn = t.get("google_fmdn")
        a = sig["alpr"]
        self.alpr_names = [re.compile(p, re.I) for p in a["ble_name_patterns"]]
        self.alpr_prefixes = tuple(p.upper() for p in a["mac_prefixes"])

    # --- individual detectors -------------------------------------------------

    def glasses(self, ad: Advert):
        ev, conf, label = [], 0.0, "Smart glasses"
        for cid in ad.manufacturer_data:
            if cid in self.glasses_ids:
                maker = self.glasses_ids[cid]
                ev.append(f"Maker ID {cid:#06x}: {maker}")
                conf = max(conf, 0.6)
                label = "Snap Spectacles?" if cid == 0x03C2 else "Meta glasses?"
        if ad.name and any(p.search(ad.name) for p in self.glasses_names):
            ev.append(f"Name '{ad.name}'")
            conf = min(0.95, conf + 0.3) if conf else 0.55
        if not ev:
            return None
        if ad.rssi > -60:
            ev.append("Strong signal: within a few meters")
        return label, conf, ev

    def skimmer(self, ad: Advert):
        ev, score = [], 0.0
        if ad.name and any(p.search(ad.name.strip()) for p in self.skim_names):
            ev.append(f"Serial module name '{ad.name}'")
            score += 0.5
        if ad.address.upper().startswith(self.skim_prefixes):
            ev.append(f"Module maker prefix {ad.address[:8].upper()}")
            score += 0.2
        if ad.transport == "classic" and is_uncategorized_cod(ad.device_class):
            ev.append("Device class: Uncategorized")
            score += 0.15
        if score == 0:
            return None
        if ad.rssi >= self.skim_strong:
            ev.append(f"Strong signal ({ad.rssi} dBm): very close")
            score += 0.15
        else:
            ev.append(f"Weak signal ({ad.rssi} dBm): may be elsewhere")
        return "Possible card skimmer", min(0.95, score), ev

    def tracker(self, ad: Advert):
        apple = ad.manufacturer_data.get(self.apple_id)
        if apple and len(apple) >= 2 and apple[0] == self.apple_type:
            if apple[1] == self.apple_sep_len:
                return "Find My tracker", 0.45, ["Apple Find My broadcast", "Away from its owner"]
            return None  # owner is nearby: normal, not suspicious
        for u in ad.service_uuids + list(ad.service_data):
            name = self.tracker_uuids.get(short_uuid(u))
            if name:
                return name, 0.4, [f"Service {short_uuid(u).upper()}: {name}"]
        if self.fmdn:
            data = ad.service_data.get(self.fmdn["service"]) or next(
                (v for k, v in ad.service_data.items() if short_uuid(k) == self.fmdn["service"]), None)
            if data and data[:1] and data[0] in {_hex(x) for x in self.fmdn["frame_types"]}:
                return self.fmdn["label"], 0.4, ["Google Find Hub network broadcast"]
        return None

    def alpr(self, ad: Advert):
        ev, conf = [], 0.0
        if ad.name and any(p.search(ad.name) for p in self.alpr_names):
            ev.append(f"Name '{ad.name}'")
            conf = 0.7
        if ad.address.upper().startswith(self.alpr_prefixes):
            ev.append(f"Known camera maker prefix {ad.address[:8].upper()}")
            conf = max(conf, 0.35) + (0.15 if conf else 0)
        if not ev:
            return None
        return "Possible ALPR camera", min(conf, 0.9), ev


class Engine:
    """Keeps the live list of detections."""

    STALE_S = 600  # drop from the live list after 10 min unseen

    def __init__(self, sig: dict, ignored: list[str] | None = None, on_new=None):
        self.det = Detectors(sig)
        t = sig["tracker"]
        self.follow_min = t["following_minutes"]
        self.follow_places = t["following_places"]
        self.follow_min_noplace = t["following_minutes_no_places"]
        self.items: dict[str, Detection] = {}
        self.smoothers: dict[str, Smoother] = {}
        self.ignored = set(ignored or [])
        self.on_new = on_new
        self.devices_seen: dict[str, float] = {}

    def process(self, ad: Advert, place: str | None = None) -> list[Detection]:
        self.devices_seen[ad.address] = ad.ts
        hits = []
        for cat, fn in ((Category.SKIMMER, self.det.skimmer), (Category.GLASSES, self.det.glasses),
                        (Category.TRACKER, self.det.tracker), (Category.ALPR, self.det.alpr)):
            res = fn(ad)
            if not res:
                continue
            label, conf, ev = res
            key = f"{cat.value}:{ad.address.upper()}"
            if key in self.ignored:
                continue
            sm = self.smoothers.setdefault(key, Smoother())
            rssi = sm.update(ad.rssi)
            d = self.items.get(key)
            if d is None:
                d = Detection(key, cat, label, conf, ev, ad.address.upper(), ad.ts, ad.ts,
                              rssi, ad.rssi, ad.tx_power)
                self.items[key] = d
                is_new = True
            else:
                d.last_seen, d.rssi, d.raw_rssi = ad.ts, rssi, ad.rssi
                d.confidence = max(d.confidence, conf) if cat != Category.TRACKER else d.confidence
                d.evidence = ev + [e for e in d.evidence if e.startswith(("Following", "Seen"))]
                is_new = False
            if place:
                d.places.add(place)
            if cat == Category.TRACKER:
                self._update_following(d, ad.ts)
            hits.append(d)
            if (is_new or (d.following and not d.alerted)) and self.on_new:
                self.on_new(d)
        return hits

    def _update_following(self, d: Detection, now: float) -> None:
        mins = d.minutes_tracked(now)
        moved = len(d.places) >= self.follow_places
        following = (mins >= self.follow_min and moved) or mins >= self.follow_min_noplace
        d.evidence = [e for e in d.evidence if not e.startswith(("Following", "Seen"))]
        if following:
            d.following = True
            d.confidence = 0.85
            where = f" across {len(d.places)} places" if d.places else ""
            d.evidence.append(f"Following you {int(mins)} min{where}")
        else:
            d.evidence.append(f"Seen {int(mins)} min (watching)")

    def ignore(self, key: str) -> None:
        self.ignored.add(key)
        self.items.pop(key, None)

    def prune(self, now: float | None = None) -> None:
        now = now or time.time()
        for k in [k for k, d in self.items.items() if now - d.last_seen > self.STALE_S]:
            del self.items[k]
            self.smoothers.pop(k, None)
        for a in [a for a, t in self.devices_seen.items() if now - t > 120]:
            del self.devices_seen[a]

    def active(self, max_age: float = 90) -> list[Detection]:
        now = time.time()
        live = [d for d in self.items.values() if now - d.last_seen <= max_age]
        return sorted(live, key=lambda d: (-d.confidence, -d.rssi))

    def by_category(self, max_age: float = 90) -> dict[Category, list[Detection]]:
        out = {c: [] for c in Category}
        for d in self.active(max_age):
            out[d.category].append(d)
        return out
