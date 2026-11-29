"""All SnitchZero screens. Each has draw(cv, app) and key(k, app)."""

from __future__ import annotations

import time

from ..hunt import HuntSession
from ..models import Category
from ..tips import HUNT_HOWTO_HOTCOLD, HUNT_HOWTO_SWEEP, TIPS
from . import theme as T
from .radar import draw_radar

TOP = 16          # top bar height
SMALL, BODY, BIG = 9, 11, 18
CATS = [Category.SKIMMER, Category.TRACKER, Category.GLASSES, Category.ALPR]
CAT_NAMES = {Category.SKIMMER: "Skimmers", Category.TRACKER: "Trackers",
             Category.GLASSES: "Smart glasses", Category.ALPR: "ALPR cameras"}


# ---------------------------------------------------------------- shared parts

def battery_icon(cv, x, y, state):
    """Draws a 17x8 battery with fill + percent text to its right. Returns width."""
    if state is None:
        cv.rect(x, y, 15, 8, T.MUTED, width=1, radius=2)
        cv.rect(x + 15, y + 2, 2, 4, T.MUTED)
        return 18 + cv.text("--", x + 20, y - 2, SMALL, T.MUTED)
    pct = state.percent
    col = T.MINT if pct > 20 else (T.AMBER if pct > 10 else T.RED)
    cv.rect(x, y, 15, 8, T.DIM, width=1, radius=2)
    cv.rect(x + 15, y + 2, 2, 4, T.DIM)
    fill = max(1, int(11 * pct / 100))
    cv.rect(x + 2, y + 2, fill, 4, col)
    w = 20
    if state.charging:
        cv.polygon([(x + 8, y - 1), (x + 5, y + 4), (x + 8, y + 4), (x + 7, y + 9), (x + 11, y + 3), (x + 8, y + 3)], T.BRIGHT)
    w += cv.text(f"{pct}%", x + w, y - 2, SMALL, col if pct <= 20 else T.DIM)
    return w


def top_bar(cv, app, title: str):
    cv.rect(0, 0, cv.W, TOP, T.BG)
    cv.line(0, TOP - 1, cv.W, TOP - 1, T.LINE)
    w = cv.text("SNITCHZERO", 5, 3, SMALL, T.MINT, bold=True)
    cv.text(f"· {title}", 5 + w + 4, 3, SMALL, T.MUTED)
    state = app.battery.read() if app.battery else None
    bw = 18 + cv.tw(f"{state.percent if state else '--'}%", SMALL) + 2
    bx = cv.W - 5 - bw
    battery_icon(cv, bx, 4, state)
    sc = app.scanner
    if sc.error:
        cv.text("BT ERR", bx - 6, 3, SMALL, T.RED, anchor="r")
    else:
        lab = "ECO" if sc.mode == "eco" else "BLE"
        on = sc.running and int(time.monotonic() * 2) % 2 == 0
        x = bx - 6 - cv.tw(lab, SMALL)
        cv.text(lab, x, 3, SMALL, T.DIM)
        cv.circle(x - 6, 8, 2.5, T.MINT if on else T.mix(T.BG, T.MINT, 0.35))


def keys_hint(cv, items: list[tuple[str, str]], y=None):
    y = cv.H - 13 if y is None else y
    x = 5
    for k, label in items:
        x += cv.text(k, x, y, SMALL, T.DIM, bold=True) + 3
        x += cv.text(label, x, y, SMALL, T.MUTED) + 9


def chip(cv, x, y, cat: Category, size=SMALL):
    label = cat.title
    w = cv.tw(label, size - 1, bold=True) + 6
    cv.rect(x, y, w, size + 3, T.CAT_COLOR[cat], radius=2)
    cv.text(label, x + 3, y + 1, size - 1, T.BG, bold=True)
    return w


def banner(cv, app):
    msg, until, cat = app.banner
    if not msg or time.monotonic() > until:
        return
    col = T.CAT_COLOR.get(cat, T.AMBER)
    cv.rect(0, TOP, cv.W, 15, col)
    cv.text(cv.fit(msg, cv.W - 10, SMALL, True), cv.W / 2, TOP + 2, SMALL, T.BG, bold=True, anchor="c")


# ---------------------------------------------------------------- screens

class Home:
    title = "SCAN"

    def __init__(self):
        self.sel = 0

    def draw(self, cv, app):
        groups = app.engine.by_category()
        tw_, th = 151, 56
        for i, cat in enumerate(CATS):
            x = 6 + (i % 2) * (tw_ + 6)
            y = TOP + 5 + (i // 2) * (th + 5)
            items = groups[cat]
            selected = i == self.sel
            cv.rect(x, y, tw_, th, T.PANEL, radius=5)
            cv.rect(x, y, tw_, th, T.MINT if selected else T.PANEL_EDGE, width=1, radius=5)
            cv.circle(x + 9, y + 10, 3, T.CAT_COLOR[cat])
            cv.text(CAT_NAMES[cat].upper(), x + 16, y + 5, SMALL, T.CAT_COLOR[cat], bold=True)
            if not items:
                status, col, sub = "CLEAR", T.mix(T.DIM, T.MINT, 0.3), "nothing nearby"
            else:
                top = items[0]
                if top.following or top.level == "HIGH":
                    status, col = ("FOLLOWING" if top.following else "ALERT"), T.RED
                else:
                    status, col = (f"{len(items)} POSSIBLE" if len(items) > 1 else "POSSIBLE"), T.AMBER
                sub = f"{top.label} · {app.band_name(top)}"
            cv.text(status, x + 9, y + 19, 14, col, bold=True)
            cv.text(cv.fit(sub, tw_ - 18, SMALL), x + 9, y + 39, SMALL, T.DIM)
        n = len(app.engine.devices_seen)
        cv.text(f"{n} devices nearby · scan {app.settings.scan_mode}", 6, cv.H - 26, SMALL, T.MUTED)
        keys_hint(cv, [("ENT", "open"), ("H", "hunt"), ("L", "log"), ("S", "set"), ("ESC", "exit")])

    def key(self, k, app):
        moves = {"left": -1, "right": 1, "up": -2, "down": 2}
        if k in moves:
            self.sel = (self.sel + moves[k]) % 4
        elif k == "enter":
            app.push(DetectionList(CATS[self.sel]))
        elif k == "h":
            items = app.engine.by_category()[CATS[self.sel]] or app.engine.active()
            if items:
                app.start_hunt(items[0])
        elif k == "l":
            app.push(LogScreen())
        elif k == "s":
            app.push(SettingsScreen())
        elif k == "back":
            app.quit = True  # back to the CardputerZero launcher


class DetectionList:
    def __init__(self, cat: Category | None):
        self.cat = cat
        self.sel = 0
        self.title = cat.title if cat else "ALL"

    def items(self, app):
        return app.engine.by_category()[self.cat] if self.cat else app.engine.active()

    def draw(self, cv, app):
        items = self.items(app)
        self.sel = min(self.sel, max(0, len(items) - 1))
        if not items:
            cv.text("Nothing detected right now.", 10, TOP + 30, BODY, T.DIM)
            cv.text("SnitchZero keeps scanning in the", 10, TOP + 52, SMALL, T.MUTED)
            cv.text("background and will alert you.", 10, TOP + 64, SMALL, T.MUTED)
            keys_hint(cv, [("ESC", "back"), ("T", "tips")])
            return
        row_h, top = 22, TOP + 4
        start = max(0, self.sel - 4)
        for idx, d in enumerate(items[start:start + 5]):
            i = start + idx
            y = top + idx * row_h
            if i == self.sel:
                cv.rect(3, y, cv.W - 6, row_h - 2, T.PANEL, radius=4)
                cv.rect(3, y, cv.W - 6, row_h - 2, T.MINT, width=1, radius=4)
            cw = chip(cv, 8, y + 4, d.category)
            right = f"{app.band_name(d)} {int(d.rssi)}"
            rw = cv.tw(right, SMALL)
            cv.text(right, cv.W - 9, y + 5, SMALL, T.DIM, anchor="r")
            lab = d.label + (" · FOLLOWING" if d.following else "")
            cv.text(cv.fit(lab, cv.W - 30 - cw - rw, BODY - 1), 14 + cw, y + 4, BODY - 1,
                    T.RED if d.following else T.BRIGHT)
        keys_hint(cv, [("ENT", "details"), ("H", "hunt"), ("ESC", "back")])

    def key(self, k, app):
        items = self.items(app)
        if k == "up":
            self.sel = max(0, self.sel - 1)
        elif k == "down":
            self.sel = min(len(items) - 1, self.sel + 1)
        elif k == "enter" and items:
            app.push(DetailScreen(items[self.sel].key))
        elif k == "h" and items:
            app.start_hunt(items[self.sel])
        elif k == "t" and self.cat:
            app.push(TipsScreen(self.cat))
        elif k == "back":
            app.pop()


class DetailScreen:
    title = "DETAIL"

    def __init__(self, key: str):
        self.key_ = key
        self.tip_i = 0

    def draw(self, cv, app):
        d = app.engine.items.get(self.key_)
        if d is None:
            cv.text("Device out of range.", 10, TOP + 30, BODY, T.DIM)
            keys_hint(cv, [("ESC", "back")])
            return
        y = TOP + 5
        cw = chip(cv, 6, y, d.category)
        lvl = f"{d.level} {int(d.confidence * 100)}%"
        cv.text(lvl, cv.W - 6, y + 1, SMALL, T.LEVEL_COLOR[d.level], bold=True, anchor="r")
        cv.text(cv.fit(d.label, cv.W - 20 - cw - cv.tw(lvl, SMALL, True), BODY, True), 12 + cw, y, BODY, T.BRIGHT, bold=True)
        y += 16
        name, sub, _ = app.band(d)
        cv.text(f"{d.address} · {name} {sub} · {int(d.rssi)} dBm", 6, y, SMALL, T.MUTED)
        y += 14
        for e in d.evidence[:4]:
            cv.circle(9, y + 5, 1.5, T.MINT)
            for line in cv.wrap(e, cv.W - 22, SMALL, max_lines=1):
                cv.text(line, 15, y, SMALL, T.TEXT)
            y += 12
        tips = TIPS[d.category]["short"]
        tip = tips[self.tip_i % len(tips)]
        y = max(y + 3, cv.H - 44)
        cv.rect(4, y, cv.W - 8, 26, T.PANEL, radius=4)
        lines = cv.wrap(tip, cv.W - 46, SMALL, max_lines=2)
        cv.text("TIP", 9, y + 3, SMALL, T.AMBER, bold=True)
        for i, line in enumerate(lines):
            cv.text(line, 33, y + 3 + i * 11, SMALL, T.TEXT)
        keys_hint(cv, [("H", "hunt"), ("T", "tips"), ("I", "ignore"), ("ESC", "back")])

    def key(self, k, app):
        d = app.engine.items.get(self.key_)
        if k == "back":
            app.pop()
        elif d is None:
            return
        elif k == "h":
            app.start_hunt(d)
        elif k == "t":
            app.push(TipsScreen(d.category))
        elif k in ("right", "down"):
            self.tip_i += 1
        elif k == "i":
            app.ignore(d)
            app.pop()


class HuntScreen:
    title = "HUNT"

    def __init__(self, session: HuntSession, category: Category):
        self.s = session
        self.cat = category
        self.tip_i = 0
        self.tip_t = time.monotonic()

    def draw(self, cv, app):
        s = self.s
        R = 70
        cx, cy = 6 + R + 2, TOP + 3 + R + 2
        draw_radar(cv, cx, cy, R, s)

        x0 = cx + R + 10
        w = cv.W - x0 - 4
        y = TOP + 4
        cw = chip(cv, x0, y, self.cat)
        cv.text(cv.fit(s.label, w - cw - 4, SMALL, True), x0 + cw + 4, y, SMALL, T.BRIGHT, bold=True)
        y += 15
        name, sub, _ = s.band if s.rssi is not None else ("NO SIGNAL", "", 0)
        dist_col = T.AMBER_LIGHT if s.phase == "close" else (T.AMBER if s.rssi is not None else T.MUTED)
        size = BIG if cv.tw(name, BIG, True) <= w else 14
        cv.text(name, x0, y, size, dist_col, bold=True)
        y += 22
        cv.text(sub, x0, y, SMALL, T.DIM)
        y += 13
        # signal meter
        on = int(round(s.strength * 10)) if s.rssi is not None else 0
        for i in range(10):
            h = 4 + i * 0.7
            col = (T.AMBER if i >= 7 else T.MINT) if i < on else T.LINE
            cv.rect(x0 + i * 7, y + 10 - h, 5, h, col, radius=1)
        cv.text(f"{int(s.rssi) if s.rssi is not None else '--'} dBm", x0 + 74, y, SMALL, T.DIM)
        y += 15
        cv.text(cv.fit(s.instruction(), w, BODY - 1, True), x0, y, BODY - 1, T.BRIGHT, bold=True)
        y += 14
        if s.phase == "sweep":
            cv.rect(x0, y + 3, w, 4, T.LINE, radius=2)
            cv.rect(x0, y + 3, max(2, int(w * s.progress)), 4, T.MINT, radius=2)
        else:
            tr = s.trend
            arrow = {"WARMER": "▲ ", "HOT": "▲▲ ", "COLDER": "▼ "}.get(tr, "")
            col = {"WARMER": T.MINT, "HOT": T.AMBER, "COLDER": T.RED}.get(tr, T.DIM)
            cv.text(arrow + tr, x0, y, SMALL, col, bold=True)
        y += 13
        # Tip (rotates every 6 s); first shows how to hunt
        if time.monotonic() - self.tip_t > 6:
            self.tip_i += 1
            self.tip_t = time.monotonic()
        howto = HUNT_HOWTO_SWEEP if s.mode == "sweep" else HUNT_HOWTO_HOTCOLD
        pool = [howto] + TIPS[self.cat]["short"]
        tip = pool[self.tip_i % len(pool)]
        cv.rect(x0 - 3, y, w + 5, 27, T.PANEL, radius=3)
        lines = cv.wrap("TIP " + tip, w - 2, SMALL, max_lines=2)
        for i, line in enumerate(lines):
            if i == 0 and line.startswith("TIP "):
                tw_ = cv.text("TIP", x0, y + 3, SMALL, T.AMBER, bold=True)
                cv.text(line[4:], x0 + tw_ + 5, y + 3, SMALL, T.TEXT)
            else:
                cv.text(line, x0, y + 3 + i * 11, SMALL, T.TEXT)
        hints = [("S", "sweep"), ("M", "mute"), ("ESC", "")] if s.mode == "sweep" else [("T", "tips"), ("M", "mute"), ("ESC", "")]
        x = x0
        for k_, lab in hints:
            x += cv.text(k_, x, cv.H - 12, 8, T.DIM, bold=True) + 2
            if lab:
                x += cv.text(lab, x, cv.H - 12, 8, T.MUTED) + 6
        if not app.beeper.enabled:
            cv.text("MUTED", cv.W - 5, cv.H - 12, 8, T.AMBER, anchor="r")

    def key(self, k, app):
        if k == "back":
            app.stop_hunt()
        elif k == "s" and self.s.mode == "sweep":
            self.s.reset_sweep()
            if app.hw.heading:
                app.hw.heading.reset()
        elif k == "m":
            app.beeper.enabled = not app.beeper.enabled
        elif k == "t":
            app.push(TipsScreen(self.cat))


class TipsScreen:
    def __init__(self, cat: Category):
        self.cat = cat
        self.i = 0
        self.title = f"TIPS · {cat.title}"

    def draw(self, cv, app):
        tips = TIPS[self.cat]["full"]
        self.i %= len(tips)
        y = TOP + 8
        chip(cv, 6, y, self.cat)
        cv.text(f"{self.i + 1}/{len(tips)}", cv.W - 6, y, SMALL, T.DIM, anchor="r")
        y += 20
        for line in cv.wrap(tips[self.i], cv.W - 16, BODY, max_lines=7):
            cv.text(line, 8, y, BODY, T.BRIGHT)
            y += 14
        keys_hint(cv, [("Z/C", "more tips"), ("ESC", "back")])

    def key(self, k, app):
        if k in ("right", "down", "enter"):
            self.i += 1
        elif k in ("left", "up"):
            self.i -= 1
        elif k == "back":
            app.pop()


class LogScreen:
    title = "LOG"

    def __init__(self):
        self.off = 0

    def draw(self, cv, app):
        entries = app.logbook.latest(100)
        if not entries:
            cv.text("No detections logged yet.", 10, TOP + 30, BODY, T.DIM)
            keys_hint(cv, [("ESC", "back")])
            return
        self.off = max(0, min(self.off, len(entries) - 1))
        y = TOP + 4
        for e in entries[self.off:self.off + 9]:
            t = time.strftime("%m/%d %H:%M", time.localtime(e["t"]))
            cv.text(t, 5, y, SMALL, T.MUTED)
            try:
                cat = Category(e["cat"])
                col = T.CAT_COLOR[cat]
            except ValueError:
                col = T.DIM
            cv.circle(78, y + 5, 2.5, col)
            lab = e["label"] + (" · FOLLOWING" if e.get("following") else "")
            cv.text(cv.fit(lab, cv.W - 120, SMALL), 85, y, SMALL, T.TEXT)
            cv.text(f"{int(e['conf'] * 100)}%", cv.W - 5, y, SMALL, T.DIM, anchor="r")
            y += 12
        keys_hint(cv, [("F/X", "scroll"), ("ESC", "back")])

    def key(self, k, app):
        if k == "up":
            self.off = max(0, self.off - 1)
        elif k == "down":
            self.off += 1
        elif k == "back":
            app.pop()


class SettingsScreen:
    title = "SETTINGS"
    ROWS = ["scan_mode", "sound", "hunt_mode", "hardware"]

    def __init__(self):
        self.sel = 0
        self.show_hw = False

    def draw(self, cv, app):
        if self.show_hw:
            y = TOP + 6
            cv.text("HARDWARE DETECTED", 8, y, SMALL, T.MINT, bold=True)
            y += 14
            for line in app.hw.summary_lines()[:9]:
                cv.text(cv.fit(line, cv.W - 16, SMALL), 8, y, SMALL, T.TEXT)
                y += 12
            keys_hint(cv, [("ESC", "back")])
            return
        st = app.settings
        sweep_ok = app.hw_has_imu
        vals = {
            "scan_mode": ("Scanning", {"auto": "Auto (eco on low battery)", "continuous": "Continuous", "eco": "Eco (saves battery)"}[st.scan_mode]),
            "sound": ("Sound", "On" if st.sound else "Off"),
            "hunt_mode": ("Hunt mode", {"auto": f"Auto ({'sweep' if sweep_ok else 'hot/cold'})",
                                         "sweep": "Sweep radar" + ("" if sweep_ok else " (no IMU)"),
                                         "hotcold": "Hot/cold"}[st.hunt_mode]),
            "hardware": ("Hardware", f"{app.hw.model} · view"),
        }
        y = TOP + 6
        for i, key in enumerate(self.ROWS):
            label, val = vals[key]
            if i == self.sel:
                cv.rect(3, y - 2, cv.W - 6, 22, T.PANEL, radius=4)
                cv.rect(3, y - 2, cv.W - 6, 22, T.MINT, width=1, radius=4)
            cv.text(label, 10, y + 3, BODY - 1, T.DIM)
            cv.text(cv.fit(val, cv.W - 110, BODY - 1, True), cv.W - 10, y + 3, BODY - 1, T.BRIGHT, bold=True, anchor="r")
            y += 26
        keys_hint(cv, [("ENT", "change"), ("ESC", "back")])

    def key(self, k, app):
        if self.show_hw:
            if k == "back":
                self.show_hw = False
            return
        st = app.settings
        if k == "up":
            self.sel = (self.sel - 1) % len(self.ROWS)
        elif k == "down":
            self.sel = (self.sel + 1) % len(self.ROWS)
        elif k in ("enter", "right", "left"):
            row = self.ROWS[self.sel]
            step = -1 if k == "left" else 1
            if row == "scan_mode":
                opts = ["auto", "continuous", "eco"]
                st.scan_mode = opts[(opts.index(st.scan_mode) + step) % 3]
            elif row == "sound":
                st.sound = not st.sound
                app.beeper.enabled = st.sound
            elif row == "hunt_mode":
                opts = ["auto", "sweep", "hotcold"]
                st.hunt_mode = opts[(opts.index(st.hunt_mode) + step) % 3]
            elif row == "hardware":
                self.show_hw = True
            st.save()
        elif k == "back":
            app.pop()
