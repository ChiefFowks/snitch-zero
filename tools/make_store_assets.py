"""Generate store assets: icons and 320x170 screenshots.

    python3 tools/make_store_assets.py

Writes packaging/icon.png (48 px launcher icon), store/icon.png (256 px store icon)
and store/screenshots/*.png (native 320x170, as the store requires).
"""

import math
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PIL import Image, ImageDraw  # noqa: E402

BG = (6, 9, 10)
RADAR = (10, 22, 17)
MINT = (92, 242, 176)
AMBER = (255, 181, 71)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def make_icon(size: int = 1024) -> Image.Image:
    s = size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=int(s * 0.22), fill=BG)
    cx = cy = s / 2
    R = s * 0.38
    d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=RADAR)
    # sweep wedge (fades toward its trailing edge)
    lead = 45
    for i in range(60):
        a0, a1 = lead - 70 + i * 70 / 60, lead - 70 + (i + 1) * 70 / 60
        t = (i + 1) / 60
        col = mix(RADAR, MINT, 0.55 * t * t)
        pts = [(cx, cy)]
        for a in (a0, a1 + 0.3):
            r = math.radians(a)
            pts.append((cx + R * math.sin(r), cy - R * math.cos(r)))
        d.polygon(pts, fill=col)
    ring = mix(RADAR, MINT, 0.45)
    w = max(2, int(s * 0.012))
    for f in (0.33, 0.66):
        d.ellipse([cx - R * f, cy - R * f, cx + R * f, cy + R * f], outline=ring, width=w)
    d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=MINT, width=max(3, int(s * 0.02)))
    # forward marker
    t = s * 0.05
    d.polygon([(cx, cy - R - t * 0.9), (cx - t * 0.8, cy - R + t * 0.6), (cx + t * 0.8, cy - R + t * 0.6)], fill=MINT)
    # target blip with ping ring
    br = math.radians(lead - 4)
    bx, by = cx + R * 0.58 * math.sin(br), cy - R * 0.58 * math.cos(br)
    pr = s * 0.085
    d.ellipse([bx - pr, by - pr, bx + pr, by + pr], outline=AMBER, width=max(2, int(s * 0.014)))
    br_ = s * 0.045
    d.ellipse([bx - br_, by - br_, bx + br_, by + br_], fill=AMBER)
    c = s * 0.022
    d.ellipse([cx - c, cy - c, cx + c, cy + c], fill=(221, 231, 226))
    return img


def main():
    big = make_icon(1024)
    os.makedirs(os.path.join(ROOT, "store", "screenshots"), exist_ok=True)
    big.resize((256, 256), Image.LANCZOS).save(os.path.join(ROOT, "store", "icon.png"))
    big.resize((48, 48), Image.LANCZOS).save(os.path.join(ROOT, "packaging", "icon.png"))

    os.environ.setdefault("SNITCHZERO_HOME", tempfile.mkdtemp())
    from snitchzero.app import screenshots
    tmp = tempfile.mkdtemp()
    shots = screenshots(tmp, scale=1)
    keep = {
        "01_home.png": "1_home.png",
        "06_hunt_locked.png": "2_hunt_radar.png",
        "04_detail.png": "3_detail.png",
        "07_hunt_very_close.png": "4_very_close.png",
        "08_hunt_hotcold_lite.png": "5_lite_hotcold.png",
        "03_list.png": "6_list.png",
    }
    out = os.path.join(ROOT, "store", "screenshots")
    for p in shots:
        name = os.path.basename(p)
        if name in keep:
            shutil.copy(p, os.path.join(out, keep[name]))
    print("icons + screenshots written")


if __name__ == "__main__":
    main()
