"""Colors from the radar mockup. No alpha on the device, so blend with mix()."""

from ..models import Category

BG = (6, 9, 10)
PANEL = (15, 25, 21)
PANEL_EDGE = (28, 46, 39)
LINE = (22, 35, 30)
MINT = (92, 242, 176)
AMBER = (255, 181, 71)
AMBER_LIGHT = (255, 209, 138)
TEXT = (221, 231, 226)
BRIGHT = (242, 246, 244)
DIM = (143, 163, 154)
MUTED = (94, 110, 103)
RED = (255, 107, 94)
RADAR_BG = (10, 22, 17)

CAT_COLOR = {
    Category.SKIMMER: (255, 122, 99),
    Category.TRACKER: AMBER,
    Category.GLASSES: (196, 160, 255),
    Category.ALPR: (115, 185, 255),
}

LEVEL_COLOR = {"HIGH": RED, "MED": AMBER, "LOW": DIM}


def mix(a, b, t: float):
    """Blend color a toward b by t (0..1)."""
    t = max(0.0, min(1.0, t))
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
