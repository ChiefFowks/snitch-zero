"""A tiny drawing API with two backends:

PygameCanvas: the real screen (SDL on the LCD framebuffer, or a window on a PC).
PilCanvas:    renders to a PNG, for --screenshot and tests (no display needed).
"""

from __future__ import annotations

from ..config import FONT_BOLD_CANDIDATES, FONT_CANDIDATES, SCREEN_H, SCREEN_W, first_existing

FONT = first_existing(FONT_CANDIDATES)
FONT_BOLD = first_existing(FONT_BOLD_CANDIDATES) or FONT


class Canvas:
    W, H = SCREEN_W, SCREEN_H

    def tw(self, s: str, size: int, bold: bool = False) -> int:  # pragma: no cover
        raise NotImplementedError

    def wrap(self, s: str, width: int, size: int, bold: bool = False, max_lines: int = 99) -> list[str]:
        words, lines, cur = s.split(), [], ""
        for w in words:
            trial = f"{cur} {w}".strip()
            if self.tw(trial, size, bold) <= width or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = w
        if cur:
            lines.append(cur)
        if len(lines) > max_lines:
            lines = lines[:max_lines]
            last = lines[-1]
            while last and self.tw(last + "…", size, bold) > width:
                last = last[:-1]
            lines[-1] = last.rstrip() + "…"
        return lines

    def fit(self, s: str, width: int, size: int, bold: bool = False) -> str:
        if self.tw(s, size, bold) <= width:
            return s
        while s and self.tw(s + "…", size, bold) > width:
            s = s[:-1]
        return s + "…"


class PygameCanvas(Canvas):
    def __init__(self, surface):
        import pygame  # type: ignore
        self.pg = pygame
        self.surface = surface
        self._fonts: dict = {}

    def _font(self, size: int, bold: bool):
        k = (size, bold)
        if k not in self._fonts:
            path = FONT_BOLD if bold else FONT
            self._fonts[k] = self.pg.font.Font(path, size) if path else self.pg.font.SysFont("monospace", size, bold)
        return self._fonts[k]

    def clear(self, c):
        self.surface.fill(c)

    def rect(self, x, y, w, h, c, width=0, radius=0):
        self.pg.draw.rect(self.surface, c, (int(x), int(y), int(w), int(h)), int(width), border_radius=int(radius))

    def circle(self, cx, cy, r, c, width=0):
        self.pg.draw.circle(self.surface, c, (int(round(cx)), int(round(cy))), max(1, int(round(r))), int(width))

    def line(self, x1, y1, x2, y2, c, width=1):
        if width <= 1:
            self.pg.draw.aaline(self.surface, c, (x1, y1), (x2, y2))
        else:
            self.pg.draw.line(self.surface, c, (x1, y1), (x2, y2), int(width))

    def polygon(self, pts, c):
        self.pg.draw.polygon(self.surface, c, [(int(round(x)), int(round(y))) for x, y in pts])

    def tw(self, s, size, bold=False):
        return self._font(size, bold).size(s)[0]

    def text(self, s, x, y, size=11, c=(255, 255, 255), bold=False, anchor="l"):
        img = self._font(size, bold).render(s, True, c)
        w = img.get_width()
        if anchor == "c":
            x -= w / 2
        elif anchor == "r":
            x -= w
        self.surface.blit(img, (int(x), int(y)))
        return w


class PilCanvas(Canvas):
    def __init__(self, scale: int = 1):
        from PIL import Image, ImageDraw, ImageFont  # type: ignore
        self.Image, self.ImageFont = Image, ImageFont
        self.img = Image.new("RGB", (self.W, self.H))
        self.d = ImageDraw.Draw(self.img)
        self._fonts: dict = {}
        self.scale = scale

    def _font(self, size, bold):
        k = (size, bold)
        if k not in self._fonts:
            path = FONT_BOLD if bold else FONT
            self._fonts[k] = self.ImageFont.truetype(path, size) if path else self.ImageFont.load_default()
        return self._fonts[k]

    def clear(self, c):
        self.d.rectangle([0, 0, self.W, self.H], fill=c)

    def rect(self, x, y, w, h, c, width=0, radius=0):
        box = [x, y, x + w - 1, y + h - 1]
        if radius:
            self.d.rounded_rectangle(box, radius=radius, fill=None if width else c,
                                     outline=c if width else None, width=int(width) or 1)
        else:
            self.d.rectangle(box, fill=None if width else c, outline=c if width else None, width=int(width) or 1)

    def circle(self, cx, cy, r, c, width=0):
        box = [cx - r, cy - r, cx + r, cy + r]
        if width:
            self.d.ellipse(box, outline=c, width=int(width))
        else:
            self.d.ellipse(box, fill=c)

    def line(self, x1, y1, x2, y2, c, width=1):
        self.d.line([x1, y1, x2, y2], fill=c, width=int(width))

    def polygon(self, pts, c):
        self.d.polygon([(x, y) for x, y in pts], fill=c)

    def tw(self, s, size, bold=False):
        return int(self.d.textlength(s, font=self._font(size, bold)))

    def text(self, s, x, y, size=11, c=(255, 255, 255), bold=False, anchor="l"):
        w = self.tw(s, size, bold)
        if anchor == "c":
            x -= w / 2
        elif anchor == "r":
            x -= w
        self.d.text((x, y), s, font=self._font(size, bold), fill=c)
        return w

    def save(self, path: str):
        img = self.img
        if self.scale > 1:
            img = img.resize((self.W * self.scale, self.H * self.scale), self.Image.NEAREST)
        img.save(path)
