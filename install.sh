#!/usr/bin/env bash
# SnitchZero installer for the M5Stack CardputerZero (Raspberry Pi OS / Debian).
# Usage:  ./install.sh            install dependencies
#         ./install.sh --service  also start SnitchZero automatically at boot
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
USER_NAME="${SUDO_USER:-$USER}"

echo "==> Installing system packages"
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pygame python3-smbus2 bluez fonts-dejavu-core network-manager

echo "==> Creating virtualenv (uses system pygame)"
python3 -m venv --system-site-packages "$APP_DIR/.venv"
"$APP_DIR/.venv/bin/pip" install --upgrade pip
"$APP_DIR/.venv/bin/pip" install "bleak>=0.21" "smbus2>=0.4"

echo "==> Permissions: bluetooth, I2C, display and keyboard"
for g in bluetooth i2c video input render; do
  if getent group "$g" >/dev/null; then sudo usermod -aG "$g" "$USER_NAME"; fi
done
sudo systemctl enable --now bluetooth

if [[ "${1:-}" == "--service" ]]; then
  echo "==> Installing systemd service"
  sed -e "s|@APP_DIR@|$APP_DIR|g" -e "s|@USER@|$USER_NAME|g" "$APP_DIR/snitchzero.service" \
    | sudo tee /etc/systemd/system/snitchzero.service >/dev/null
  sudo systemctl daemon-reload
  sudo systemctl enable snitchzero
  echo "SnitchZero will start on boot. Start now: sudo systemctl start snitchzero"
fi

echo
echo "Done. Log out and back in (for group changes), then run:"
echo "  $APP_DIR/run.sh"
