"""Paths, screen size and tunable settings."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path

SCREEN_W = 320
SCREEN_H = 170
FPS = 20

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_SIGNATURES = PACKAGE_DIR / "signatures.json"

DATA_DIR = Path(os.environ.get("SNITCHZERO_HOME", Path.home() / ".local/share/snitchzero"))
SETTINGS_FILE = DATA_DIR / "settings.json"
LOG_FILE = DATA_DIR / "detections.jsonl"
USER_SIGNATURES = DATA_DIR / "signatures.json"  # downloaded updates override the bundled file

FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/Library/Fonts/DejaVuSansMono.ttf",
    str(PACKAGE_DIR / "fonts" / "DejaVuSansMono.ttf"),
]
FONT_BOLD_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono-Bold.ttf",
    "/Library/Fonts/DejaVuSansMono-Bold.ttf",
    str(PACKAGE_DIR / "fonts" / "DejaVuSansMono-Bold.ttf"),
]


def first_existing(paths: list[str]) -> str | None:
    for p in paths:
        if os.path.exists(p):
            return p
    return None


@dataclass
class Settings:
    scan_mode: str = "auto"        # auto | continuous | eco
    sound: bool = True
    hunt_mode: str = "auto"        # auto | sweep | hotcold
    alert_min_confidence: float = 0.5
    signature_url: str = ""        # optional raw GitHub URL for signature updates
    ignored: list[str] = field(default_factory=list)  # device keys the user marked as "mine"

    @classmethod
    def load(cls) -> "Settings":
        try:
            data = json.loads(SETTINGS_FILE.read_text())
            known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
            return cls(**known)
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self) -> None:
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(json.dumps(asdict(self), indent=2))
        except OSError:
            pass


def load_signatures() -> dict:
    """User-downloaded signatures win over the bundled file if they parse."""
    for path in (USER_SIGNATURES, DEFAULT_SIGNATURES):
        try:
            return json.loads(Path(path).read_text())
        except (OSError, ValueError):
            continue
    raise RuntimeError("No signatures.json found")
