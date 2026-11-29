import time

from snitchzero.config import load_signatures
from snitchzero.detectors import Engine, short_uuid
from snitchzero.hunt import HuntSession
from snitchzero.models import Advert, Category
from snitchzero.places import PlaceTracker
from snitchzero.rssi import Smoother, band

SIG = load_signatures()


def uuid16(u):
    return f"0000{u}-0000-1000-8000-00805f9b34fb"


def cats(engine, ad, place=None):
    return {d.category for d in engine.process(ad, place)}


def test_short_uuid():
    assert short_uuid(uuid16("FD5A")) == "fd5a"


def test_glasses_by_company_id():
    e = Engine(SIG)
    assert Category.GLASSES in cats(e, Advert("AA:BB:CC:00:00:01", -60, manufacturer_data={0x01AB: b"\x01"}))
    assert Category.GLASSES in cats(e, Advert("AA:BB:CC:00:00:02", -60, manufacturer_data={0x03C2: b"\x01"}))


def test_skimmer_hc05_classic():
    e = Engine(SIG)
    hits = e.process(Advert("98:D3:31:00:00:01", -55, name="HC-05", device_class=0x1F00, transport="classic"))
    d = next(h for h in hits if h.category == Category.SKIMMER)
    assert d.confidence >= 0.9
    assert any("Uncategorized" in x for x in d.evidence)


def test_skimmer_weak_signal_lower_confidence():
    e = Engine(SIG)
    d = e.process(Advert("11:22:33:00:00:01", -90, name="HC-05"))[0]
    assert d.confidence < 0.75


def test_normal_devices_not_flagged():
    e = Engine(SIG)
    assert not e.process(Advert("11:22:33:44:55:66", -50, name="JBL Flip 5", manufacturer_data={0x0057: b"\x00"}))
    # AirTag near its owner (short Find My payload) is normal
    assert not e.process(Advert("11:22:33:44:55:67", -50, manufacturer_data={0x004C: b"\x12\x02\x00\x01"}))


def test_airtag_separated_is_tracker():
    e = Engine(SIG)
    payload = bytes([0x12, 0x19]) + bytes(25)
    assert Category.TRACKER in cats(e, Advert("11:22:33:44:55:68", -60, manufacturer_data={0x004C: payload}))


def test_tracker_following_needs_time_and_places():
    e = Engine(SIG)
    now = time.time()
    addr = "E8:00:00:00:00:01"
    e.process(Advert(addr, -60, service_uuids=[uuid16("fd5a")], ts=now - 30 * 60), "place-1")
    d = e.process(Advert(addr, -60, service_uuids=[uuid16("fd5a")], ts=now - 29 * 60), "place-1")[0]
    assert not d.following  # only one place so far
    d = e.process(Advert(addr, -60, service_uuids=[uuid16("fd5a")], ts=now), "place-2")[0]
    assert d.following and d.confidence >= 0.8


def test_tracker_stationary_not_following_early():
    e = Engine(SIG)
    now = time.time()
    addr = "E8:00:00:00:00:02"
    e.process(Advert(addr, -60, service_uuids=[uuid16("feed")], ts=now - 10 * 60), "place-1")
    d = e.process(Advert(addr, -60, service_uuids=[uuid16("feed")], ts=now), "place-2")[0]
    assert not d.following


def test_ignore():
    e = Engine(SIG)
    d = e.process(Advert("AA:00:00:00:00:09", -60, service_uuids=[uuid16("fd5a")]))[0]
    e.ignore(d.key)
    assert not e.process(Advert("AA:00:00:00:00:09", -60, service_uuids=[uuid16("fd5a")]))


def test_alpr_name():
    e = Engine(SIG)
    assert Category.ALPR in cats(e, Advert("70:C9:4E:00:00:01", -70, name="Flock-AB12"))


def test_bands():
    assert band(-45)[0] == "VERY CLOSE"
    assert band(-60)[0] == "NEAR"
    assert band(-75)[0] == "SAME ROOM"
    assert band(-95)[0] == "FAR"


def test_smoother_reduces_noise():
    s = Smoother()
    vals = [s.update(v) for v in [-60, -70, -55, -68, -58, -66, -60, -64]]
    assert -66 < vals[-1] < -58


def test_sweep_finds_bearing():
    import math
    h = HuntSession("tracker:X", "Tag", "sweep")
    for step in range(80):
        heading = (step * 5) % 360
        diff = math.radians((heading - 120 + 540) % 360 - 180)
        h.update(-65 + 8 * math.cos(diff), heading)
    assert h.locked
    assert abs(((h.bearing() - 120) + 180) % 360 - 180) <= 15
    h.update(None, 120.0)
    assert h.instruction().startswith("Ahead")
    h.update(None, 60.0)
    assert "right" in h.instruction()


def test_hotcold_trend():
    h = HuntSession("tracker:X", "Tag", "hotcold")
    for v in range(-80, -58, 1):
        h.update(v)
    assert h.phase == "tracking"
    assert h.trend == "WARMER"


def test_very_close_phase():
    h = HuntSession("tracker:X", "Tag", "hotcold")
    for _ in range(20):
        h.update(-40)
    assert h.phase == "close"


def test_places_change():
    p = PlaceTracker()
    a = p.observe({"A", "B", "C", "D"})
    assert p.observe({"A", "B", "C", "E"}) == a
    assert p.observe({"X", "Y", "Z"}) != a
