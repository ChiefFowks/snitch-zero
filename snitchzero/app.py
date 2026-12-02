"""SnitchZero main application: wires hardware, scanning, detection and UI together."""

from __future__ import annotations

import os
import queue
import time

from . import rssi as rssi_mod
from .audio import Beeper
from .config import FPS, SCREEN_H, SCREEN_W, Settings, load_signatures
from .demo import DemoScanner
from .detectors import Engine
from .hardware import detect
from .hunt import HuntSession
from .logbook import Logbook
from .models import Category, Detection
from .places import PlaceTracker
from .scanner import BleScanner
from .ui import theme as T
from .ui.screens import DetailScreen, Home, HuntScreen, banner, top_bar


class App:
    def __init__(self, demo: bool = False, hunt_override: str | None = None, start_threads: bool = True):
        self.demo = demo
        self.settings = Settings.load() if not demo else Settings()
        if hunt_override:
            self.settings.hunt_mode = hunt_override
        self.hw = detect(self.settings.hunt_mode, demo)
        self.hw_has_imu = self.hw.heading is not None
        self.battery = self.hw.battery
        self.queue: "queue.Queue" = queue.Queue()
        self.engine = Engine(load_signatures(), self.settings.ignored, on_new=self._on_new)
        self.logbook = Logbook(path=os.devnull) if demo else Logbook()
        self.places = PlaceTracker()
        self.beeper = Beeper(self.settings.sound)
        self.scanner = DemoScanner(self.queue, self.hw.heading) if demo else BleScanner(self.queue)
        self.stack: list = [Home()]
        self.banner: tuple = ("", 0.0, None)
        self.banner_key: str | None = None
        self.hunt: HuntSession | None = None
        self._last_prune = 0.0
        self.quit = False
        if demo:
            self.scanner.prime(self.engine)
        if start_threads:
            self.scanner.start()
            self.places.start()

    # ------------------------------------------------------------ navigation

    @property
    def screen(self):
        return self.stack[-1]

    def push(self, s) -> None:
        self.stack.append(s)

    def pop(self) -> None:
        if len(self.stack) > 1:
            self.stack.pop()

    # ------------------------------------------------------------ helpers for screens

    def band(self, d: Detection):
        return rssi_mod.band(d.rssi, d.tx_power)

    def band_name(self, d: Detection) -> str:
        return self.band(d)[0]

    def hunt_mode(self) -> str:
        if self.settings.hunt_mode == "hotcold" or self.hw.heading is None:
            return "hotcold"
        return "sweep"

    def start_hunt(self, d: Detection) -> None:
        mode = self.hunt_mode()
        if mode == "sweep":
            self.hw.heading.calibrate(0.5)
        self.hunt = HuntSession(d.key, d.label, mode, d.tx_power)
        self.hunt.update(d.rssi, self.hw.heading.heading if mode == "sweep" else None)
        self.push(HuntScreen(self.hunt, d.category))

    def stop_hunt(self) -> None:
        self.hunt = None
        while len(self.stack) > 1 and isinstance(self.screen, HuntScreen):
            self.stack.pop()
        if isinstance(self.screen, HuntScreen):
            self.stack = [Home()]

    def ignore(self, d: Detection) -> None:
        self.engine.ignore(d.key)
        if d.key not in self.settings.ignored:
            self.settings.ignored.append(d.key)
            self.settings.save()

    # ------------------------------------------------------------ events

    def _on_new(self, d: Detection) -> None:
        important = d.following or d.confidence >= self.settings.alert_min_confidence
        if not important:
            return
        if d.following:
            d.alerted = True
            msg = f"TRACKER FOLLOWING YOU · {d.label} · ENTER"
        else:
            msg = f"{d.category.title}: {d.label} nearby · ENTER"
        self.banner = (msg, time.monotonic() + 8, d.category)
        self.banner_key = d.key
        self.logbook.add(d, self.places.current)
        self.beeper.play_alert()

    def key(self, k: str) -> None:
        if k == "enter" and self.banner_key and time.monotonic() < self.banner[1] and not isinstance(self.screen, HuntScreen):
            self.banner = ("", 0.0, None)
            self.push(DetailScreen(self.banner_key))
            return
        self.screen.key(k, self)

    def tick(self) -> None:
        heading = None
        if self.hunt and self.hunt.mode == "sweep" and self.hw.heading:
            heading = self.hw.heading.update()
            self.hunt.update(None, heading)
        target = self.hunt.key.split(":", 1)[1] if self.hunt else None
        place = self.places.current
        for _ in range(800):
            try:
                ad = self.queue.get_nowait()
            except queue.Empty:
                break
            self.engine.process(ad, place)
            if target and ad.address.upper() == target:
                self.hunt.update(ad.rssi, heading)
        if self.hunt and not self.hunt.lost:
            self.beeper.geiger(self.hunt.beep_strength())
        now = time.monotonic()
        if now - self._last_prune > 10:
            self._last_prune = now
            self.engine.prune()
        self.scanner.set_mode(self._scan_mode())

    def _scan_mode(self) -> str:
        if self.hunt:
            return "continuous"
        m = self.settings.scan_mode
        if m == "auto":
            b = self.battery.read() if self.battery else None
            return "eco" if (b and b.percent <= 25 and not b.charging) else "continuous"
        return m

    def draw(self, cv) -> None:
        cv.clear(T.BG)
        self.screen.draw(cv, self)
        top_bar(cv, self, getattr(self.screen, "title", ""))
        if not isinstance(self.screen, HuntScreen):
            banner(cv, self)


# ---------------------------------------------------------------- runners

# CardputerZero navigation: F up, X down, Z left, C right. ` is Esc.
KEYMAP_CHARS = {"f": "up", "x": "down", "z": "left", "c": "right", "`": "back"}


def _open_fullscreen(pygame):
    """Open the device window, falling back to KMS/DRM when the chosen video driver
    isn't compiled in. Debian's python3-pygame has no Wayland support, yet the CM0
    image runs labwc, so the launcher picks "wayland" and set_mode() fails."""
    try:
        return pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.FULLSCREEN)
    except pygame.error:
        if os.environ.get("SDL_VIDEODRIVER") == "kmsdrm":
            raise
        os.environ["SDL_VIDEODRIVER"] = "kmsdrm"
        pygame.display.quit()
        pygame.display.init()
        return pygame.display.set_mode((SCREEN_W, SCREEN_H), pygame.FULLSCREEN)


def run(demo: bool = False, scale: int = 1, hunt_override: str | None = None, fullscreen: bool | None = None):
    import pygame  # type: ignore

    from .ui.canvas import PygameCanvas

    on_device = fullscreen if fullscreen is not None else not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    pygame.init()
    if on_device:
        window = _open_fullscreen(pygame)
        scale = 1
    else:
        window = pygame.display.set_mode((SCREEN_W * scale, SCREEN_H * scale))
        pygame.display.set_caption("SnitchZero" + (" (demo)" if demo else ""))
    pygame.mouse.set_visible(False)
    surface = window if scale == 1 else pygame.Surface((SCREEN_W, SCREEN_H))
    cv = PygameCanvas(surface)
    app = App(demo=demo, hunt_override=hunt_override)
    clock = pygame.time.Clock()
    special = {pygame.K_UP: "up", pygame.K_DOWN: "down", pygame.K_LEFT: "left", pygame.K_RIGHT: "right",
               pygame.K_RETURN: "enter", pygame.K_KP_ENTER: "enter", pygame.K_ESCAPE: "back",
               pygame.K_BACKSPACE: "back"}
    running = True
    while running and not app.quit:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_q and (ev.mod & pygame.KMOD_CTRL):
                    running = False
                    continue
                ch = (ev.unicode or "").lower()
                k = special.get(ev.key) or KEYMAP_CHARS.get(ch) or ch
                if k:
                    app.key(k)
        app.tick()
        app.draw(cv)
        if scale != 1:
            pygame.transform.scale(surface, window.get_size(), window)
        pygame.display.flip()
        clock.tick(FPS)
    app.scanner.stop()
    app.places.stop()
    app.settings.save()
    pygame.quit()


def screenshots(outdir: str, scale: int = 3) -> list[str]:
    """Render every screen with demo data to PNGs (no display needed)."""
    from .demo import TAG_BEARING
    from .ui.canvas import PilCanvas
    from .ui.screens import DetectionList, LogScreen, SettingsScreen, TipsScreen

    os.makedirs(outdir, exist_ok=True)
    app = App(demo=True, start_threads=False)
    app.beeper.enabled = False
    now = time.time()
    for ad in app.scanner.snapshot(now):
        app.engine.process(ad, "place-3")
    for d in app.engine.active():
        app.logbook.add(d)
    app.scanner.running = True
    paths = []

    def shot(name):
        cv = PilCanvas(scale)
        app.draw(cv)
        p = os.path.join(outdir, f"{name}.png")
        cv.save(p)
        paths.append(p)

    app.banner = ("", 0.0, None)
    shot("01_home")
    app.banner = ("TRACKER FOLLOWING YOU · Samsung SmartTag · ENTER", time.monotonic() + 60, Category.TRACKER)
    shot("02_home_alert")
    app.banner = ("", 0.0, None)
    app.push(DetectionList(None))
    shot("03_list")
    tag = next(d for d in app.engine.active() if d.category == Category.TRACKER)
    app.push(DetailScreen(tag.key))
    shot("04_detail")
    app.stack = [Home()]

    import math
    import random
    random.seed(4)

    def sweep_session(mode, upto, base):
        app.stack = [Home()]
        app.hunt = HuntSession(tag.key, tag.label, mode, tag.tx_power)
        app.push(HuntScreen(app.hunt, Category.TRACKER))
        for step in range(upto):
            h = (step * 5) % 360
            diff = math.radians((h - TAG_BEARING + 540) % 360 - 180)
            val = base + 7 * math.cos(diff) + random.gauss(0, 1)
            app.hunt.update(val, h if mode == "sweep" else None)
        return app.hunt

    sweep_session("sweep", 44, -66)
    shot("05_hunt_sweeping")
    s = sweep_session("sweep", 80, -64)
    s.update(None, 10.0)
    shot("06_hunt_locked")
    s = sweep_session("sweep", 80, -64)
    for _ in range(40):
        s.update(-42, 30.0)
    shot("07_hunt_very_close")
    s = sweep_session("hotcold", 0, -70)
    for v in [-74, -73, -72, -70, -69, -67, -66, -64, -63, -62, -61, -60]:
        s.update(v)
    shot("08_hunt_hotcold_lite")
    app.hunt = None
    app.stack = [Home(), TipsScreen(Category.TRACKER)]
    app.screen.i = 3
    shot("09_tips")
    app.stack = [Home(), LogScreen()]
    shot("10_log")
    app.stack = [Home(), SettingsScreen()]
    shot("11_settings")
    st = SettingsScreen()
    st.show_hw = True
    app.stack = [Home(), st]
    shot("12_hardware")
    return paths
