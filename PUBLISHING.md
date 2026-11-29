# Publishing SnitchZero to the CardputerZero AppStore

The store takes a `.deb` plus the listing in `app-builder.json`. AppBuilder's online
build only compiles LVGL/SCons apps, so this Python app is packaged with `build-deb.sh`
using the same layout as the official Python and SDL examples.

## 1. One-time setup

```bash
python3 tools/set_author.py --github YOUR_GITHUB --name "Name shown in store"
```

This fills in the maintainer, author and source repo. The store auto-rejects packages
that still have placeholders.

## 2. Build

```bash
python3 tools/make_store_assets.py   # icon + 320x170 screenshots (already generated)
./build-deb.sh                       # -> dist/snitchzero_<ver>-<rev>_arm64.deb
```

## 3. Test-install on a real CardputerZero

```bash
sudo apt install ./snitchzero_0.1.0-1_arm64.deb   # pulls python3-pygame, python3-bleak, bluez
sudo reboot                                       # group changes for user pi
```

Open **SnitchZero** from the launcher. If it doesn't start, check `/tmp/snitchzero.log`.
Record a short video of it running: **the first release needs one**, posted on the
store pull request before a maintainer merges it.

## 4. Publish

**Easiest (any OS, including Windows):** go to https://dev.cardputer.cc, sign in with
GitHub, drag in the `.deb`, fill in the listing (copy from `app-builder.json`), upload
`store/icon.png` and the `store/screenshots/` images, and submit.

**Command line (Linux/macOS/WSL):**

```bash
git clone https://github.com/CardputerZero/CardputerZero-AppBuilder.git
cd /path/to/SnitchZero
/path/to/CardputerZero-AppBuilder/czdev login
/path/to/CardputerZero-AppBuilder/czdev publish --deb dist/snitchzero_0.1.0-1_arm64.deb
```

Then add the device video as a comment on the pull request it opens.

## Updating later

Bump `PKG_VERSION` in `packaging/meta.env` and `version` in `app-builder.json`, rebuild,
and publish again. Updates merge automatically once validation passes.

## Store rules this package already meets

- `.desktop` entry, launcher icon, no root service (it has no service at all; APPLaunch starts it as user `pi`)
- Listing: summary ≤ 80 chars, categories `Security` + `Radio & Comms`, 6 screenshots at 320×170, 256 px icon, MIT license, share code `SNTZ`
- Permissions declared: `imu` (sweep radar) and `network` (Wi-Fi scan for the "following you" check). Everything else is false.
