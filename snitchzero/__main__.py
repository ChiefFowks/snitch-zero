import argparse

from . import __version__


def main() -> None:
    p = argparse.ArgumentParser(prog="snitchzero", description="SnitchZero detector for the CardputerZero")
    p.add_argument("--demo", action="store_true", help="simulated devices (runs on any computer)")
    p.add_argument("--scale", type=int, default=3, help="window zoom when running on a desktop")
    p.add_argument("--hunt-mode", choices=["auto", "sweep", "hotcold"], help="override hunt mode")
    p.add_argument("--fullscreen", action="store_true", help="force fullscreen (the device LCD)")
    p.add_argument("--screenshot", metavar="DIR", help="render all screens to PNGs and exit")
    p.add_argument("--version", action="version", version=__version__)
    a = p.parse_args()

    if a.screenshot:
        from .app import screenshots
        for path in screenshots(a.screenshot):
            print(path)
        return
    from .app import run
    run(demo=a.demo, scale=a.scale, hunt_override=a.hunt_mode, fullscreen=True if a.fullscreen else None)


if __name__ == "__main__":
    main()
