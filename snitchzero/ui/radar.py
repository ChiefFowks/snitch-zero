"""The hunt radar, drawn with plain primitives so it runs fast on a Pi Zero-class CPU."""

from __future__ import annotations

import math
import time

from . import theme as T

RING_FRACS = [(0.25, "1m"), (0.57, "3m"), (0.86, "10m")]


def _pt(cx, cy, ang_deg, r):
    a = math.radians(ang_deg)
    return cx + r * math.sin(a), cy - r * math.cos(a)


def _fan(cv, cx, cy, r, a0, a1, color_fn, steps=10):
    """Filled wedge from a0 to a1 degrees; color_fn(t) gives the color for slice t (0..1)."""
    for i in range(steps):
        t0 = a0 + (a1 - a0) * i / steps
        t1 = a0 + (a1 - a0) * (i + 1) / steps
        cv.polygon([(cx, cy), _pt(cx, cy, t0, r), _pt(cx, cy, t1, r)], color_fn((i + 0.5) / steps))


def _dashed(cv, x1, y1, x2, y2, c, dash=4, gap=3, width=1):
    length = math.hypot(x2 - x1, y2 - y1)
    if length == 0:
        return
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    d = 0.0
    while d < length:
        e = min(length, d + dash)
        cv.line(x1 + ux * d, y1 + uy * d, x1 + ux * e, y1 + uy * e, c, width)
        d = e + gap


def draw_radar(cv, cx, cy, R, hunt, now: float | None = None):
    now = now if now is not None else time.monotonic()
    phase = hunt.phase if hunt else "sweep"
    ring_c = T.mix(T.RADAR_BG, T.MINT, 0.22)

    # Base
    cv.circle(cx, cy, R + 2, T.BG)
    cv.circle(cx, cy, R, T.RADAR_BG)
    cv.line(cx, cy - R, cx, cy + R, T.mix(T.RADAR_BG, T.MINT, 0.10))
    cv.line(cx - R, cy, cx + R, cy, T.mix(T.RADAR_BG, T.MINT, 0.10))
    for frac, _ in RING_FRACS:
        cv.circle(cx, cy, R * frac, ring_c, 1)

    # Rotating beam (decorative scan feel) while sweeping / tracking
    if phase in ("sweep", "tracking"):
        beam = (now * 150) % 360
        _fan(cv, cx, cy, R - 1, beam - 60, beam,
             lambda t: T.mix(T.RADAR_BG, T.MINT, 0.42 * t * t), steps=12)

    # Locked cone toward the strongest direction
    rel = hunt.relative_bearing() if hunt else None
    if phase == "locked" and rel is not None:
        _fan(cv, cx, cy, R - 1, rel - 14, rel + 14, lambda t: T.mix(T.RADAR_BG, T.AMBER, 0.22), steps=6)

    # Signal samples per heading (the "lobe" bulges toward the target)
    if hunt:
        for ang, s, peak in hunt.radar_samples():
            x, y = _pt(cx, cy, ang, R * (0.18 + 0.72 * s))
            if peak:
                cv.circle(x, y, 2.5, T.AMBER)
            else:
                cv.circle(x, y, 1.5, T.mix(T.RADAR_BG, T.MINT, 0.3 + 0.7 * s))

    # Outer ring + ticks + forward marker
    edge = T.mix(T.RADAR_BG, T.MINT, 0.55)
    if phase == "close":
        pulse = 0.5 + 0.5 * math.sin(now * 7)
        edge = T.mix(T.mix(T.RADAR_BG, T.AMBER, 0.5), T.AMBER, pulse)
    cv.circle(cx, cy, R, edge, 2 if phase == "close" else 1)
    for a in range(0, 360, 10):
        major = a % 30 == 0
        x1, y1 = _pt(cx, cy, a, R - 1)
        x2, y2 = _pt(cx, cy, a, R - (5 if major else 3))
        cv.line(x1, y1, x2, y2, T.mix(T.RADAR_BG, T.MINT, 0.7 if major else 0.3))
    cv.polygon([(cx, cy - R - 1), (cx - 4, cy - R + 6), (cx + 4, cy - R + 6)], T.MINT)
    for frac, lab in RING_FRACS:
        cv.text(lab, cx + R * frac - cv.tw(lab, 8) - 2, cy - 11, 8, T.mix(T.RADAR_BG, T.MINT, 0.6))

    if not hunt or hunt.rssi is None:
        cv.circle(cx, cy, 2, T.TEXT)
        return

    name, _sub, frac = hunt.band
    # Arrow toward target
    if phase == "locked" and rel is not None:
        ex, ey = _pt(cx, cy, rel, R - 10)
        _dashed(cv, cx, cy, ex, ey, T.AMBER, width=2)
        tip = _pt(cx, cy, rel, R - 4)
        l = _pt(cx, cy, rel - 7, R - 13)
        r = _pt(cx, cy, rel + 7, R - 13)
        cv.polygon([tip, l, r], T.AMBER)

    # Target blip
    if phase == "close":
        bx, by = cx, cy
    elif phase == "hotcold" or phase == "tracking":
        bx = by = None
    elif rel is not None:
        bx, by = _pt(cx, cy, rel, R * frac)
    else:
        bx = by = None

    pulse_t = (now * (2.0 if phase == "close" else 0.9)) % 1.0
    if bx is not None:
        cv.circle(bx, by, 4 + 10 * pulse_t, T.mix(T.RADAR_BG, T.AMBER, 1 - pulse_t), 1)
        cv.circle(bx, by, 3.5, T.AMBER)
    elif phase == "tracking":
        # No direction on the Lite: show a pulsing ring at the estimated distance.
        rr = R * frac
        cv.circle(cx, cy, rr, T.mix(T.RADAR_BG, T.AMBER, 0.85 - 0.5 * pulse_t), 2)
        cv.text(hunt.trend, cx, cy + 6, 9, T.AMBER if hunt.trend == "WARMER" else T.DIM, bold=True, anchor="c")
    cv.circle(cx, cy, 2, T.TEXT)
