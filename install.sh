#!/usr/bin/env bash
# PiFrame installer for Raspberry Pi OS 64-bit (Debian 13 Trixie / Bookworm).
# Usage: sudo ./install.sh
set -Eeuo pipefail

APP_NAME="piframe"
APP_USER="${SUDO_USER:-${USER}}"
APP_HOME="/home/${APP_USER}/piframe"
REPO_URL="https://github.com/sudhanshushekhar88/RPi-PiFrame.git"
REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PYTHON_BIN="/usr/bin/python3"
VENV="${APP_HOME}/.venv"
CONFIG_DIR="/etc/piframe"
SYSTEMD_DIR="/etc/systemd/system"

log() { printf '\n[%s] %s\n' "$(date '+%H:%M:%S')" "$*"; }
die() { echo "ERROR: $*" >&2; exit 1; }
need_root() { [[ $EUID -eq 0 ]] || die "Run with sudo: sudo ./install.sh"; }
ask_yes_no() {
  local prompt="$1" default="${2:-N}" answer
  if [[ "$default" == "Y" ]]; then prompt+=" [Y/n] "; else prompt+=" [y/N] "; fi
  read -r -p "$prompt" answer || true
  answer="${answer:-$default}"
  [[ "$answer" =~ ^[Yy]([Ee][Ss])?$ ]]
}
need_root
[[ -n "$APP_USER" && "$APP_USER" != "root" ]] || die "Run from the intended desktop user's account using sudo."
id "$APP_USER" >/dev/null 2>&1 || die "User $APP_USER does not exist."
[[ -d "/home/$APP_USER" ]] || die "Expected home directory /home/$APP_USER not found."

ARCH="$(dpkg --print-architecture)"
[[ "$ARCH" == "arm64" ]] || die "This release targets Raspberry Pi OS 64-bit (arm64). Detected: $ARCH"
[[ -r /etc/os-release ]] || die "Cannot identify operating system."
. /etc/os-release
case "${ID:-}" in raspbian|debian) ;; *) die "Unsupported OS: ${PRETTY_NAME:-unknown}. Use Raspberry Pi OS.";; esac

log "PiFrame installer"
echo "User: $APP_USER"
echo "Home: /home/$APP_USER"
echo "OS: ${PRETTY_NAME:-unknown} ($ARCH)"
echo "Repository: $REPO_DIR"
echo
echo "This installer installs system packages, a Python venv, systemd service, and a labwc kiosk autostart entry."
echo "It does not create or install Google OAuth credentials, nor upload any photos."
ask_yes_no "Continue?" Y || exit 0

log "Installing operating-system dependencies"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  python3 python3-venv python3-pip python3-dev build-essential \
  git curl ca-certificates chromium chromium-common \
  unclutter x11-xserver-utils

# Optional desktop tools used by diagnostics/remote operation. Do not make
# the installer install a desktop environment on a headless/minimal image.
if ask_yes_no "Install Raspberry Pi desktop utilities (labwc, pcmanfm, wlr-randr)?" Y; then
  apt-get install -y --no-install-recommends labwc pcmanfm wlr-randr
fi

log "Preparing application directory"
install -d -o "$APP_USER" -g "$APP_USER" -m 0750 "$APP_HOME"
if [[ "$REPO_DIR" != "$APP_HOME" ]]; then
  # Copy source but exclude VCS and local/secret/runtime material.
  rsync -a --delete \
    --exclude '.git/' --exclude '.venv/' --exclude 'credentials.json' \
    --exclude 'token.json' --exclude 'config.json' --exclude 'photos/' \
    --exclude 'cache/' --exclude '*.log' \
    "$REPO_DIR/" "$APP_HOME/"
  chown -R "$APP_USER:$APP_USER" "$APP_HOME"
fi

[[ -f "$APP_HOME/app/server.py" ]] || die "Missing app/server.py. Run installer from repository root."
[[ -f "$APP_HOME/requirements.txt" ]] || die "Missing requirements.txt."

log "Creating isolated Python environment"
sudo -u "$APP_USER" "$PYTHON_BIN" -m venv "$VENV"
sudo -u "$APP_USER" "$VENV/bin/python" -m pip install --upgrade pip wheel
sudo -u "$APP_USER" "$VENV/bin/pip" install -r "$APP_HOME/requirements.txt"

log "Creating configuration and runtime directories"
install -d -o "$APP_USER" -g "$APP_USER" -m 0700 "$CONFIG_DIR"
install -d -o "$APP_USER" -g "$APP_USER" -m 0750 "$APP_HOME/cache" "$APP_HOME/photos"
if [[ ! -e "$APP_HOME/config.json" && -f "$APP_HOME/config.example.json" ]]; then
  install -o "$APP_USER" -g "$APP_USER" -m 0600 "$APP_HOME/config.example.json" "$APP_HOME/config.json"
fi

log "Installing systemd backend service"
cat > "$SYSTEMD_DIR/piframe.service" <<EOF
[Unit]
Description=PiFrame online-first digital photo frame backend
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=simple
User=$APP_USER
Group=$APP_USER
WorkingDirectory=$APP_HOME
Environment=PYTHONUNBUFFERED=1
EnvironmentFile=-/etc/piframe/piframe.env
ExecStart=$VENV/bin/python $APP_HOME/app/server.py
Restart=on-failure
RestartSec=10
TimeoutStopSec=15
KillSignal=SIGINT
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=read-only
ReadWritePaths=$APP_HOME
UMask=0077

[Install]
WantedBy=multi-user.target
EOF
# ProtectHome=read-only blocks writes under the app home; ReadWritePaths makes
# only the app directory writable. The service does not need the user's desktop.

log "Installing passive memory monitor"
install -m 0755 "$APP_HOME/scripts/piframe-memory-watch" /usr/local/bin/piframe-memory-watch 2>/dev/null || true
if [[ -f "$APP_HOME/scripts/piframe-memory-watch" ]]; then
  install -m 0644 "$APP_HOME/systemd/piframe-memory-watch.service" "$SYSTEMD_DIR/piframe-memory-watch.service"
  install -m 0644 "$APP_HOME/systemd/piframe-memory-watch.timer" "$SYSTEMD_DIR/piframe-memory-watch.timer"
fi

log "Installing kiosk launcher"
install -d -o "$APP_USER" -g "$APP_USER" -m 0755 "/home/$APP_USER/.config/labwc"
touch "$APP_HOME/scripts/kiosk-launcher.sh"
chmod 0755 "$APP_HOME/scripts/kiosk-launcher.sh"
AUTOSTART="/home/$APP_USER/.config/labwc/autostart"
touch "$AUTOSTART"
if ! grep -Fq "$APP_HOME/scripts/kiosk-launcher.sh" "$AUTOSTART"; then
  printf '\n# PiFrame kiosk\n%s/scripts/kiosk-launcher.sh &\n' "$APP_HOME" >> "$AUTOSTART"
fi
chown "$APP_USER:$APP_USER" "$AUTOSTART"
chmod 0644 "$AUTOSTART"

log "Enabling services"
systemctl daemon-reload
systemctl enable piframe.service
if [[ -f "$SYSTEMD_DIR/piframe-memory-watch.timer" ]]; then
  systemctl enable piframe-memory-watch.timer
fi

log "Optional swap configuration"
if command -v rpi-swap >/dev/null 2>&1; then
  echo "Detected Raspberry Pi rpi-swap. Existing ZRAM configuration is preserved."
fi
if ask_yes_no "Create an additional 1 GiB low-priority swap file at /var/swap-extra?" N; then
  if [[ ! -e /var/swap-extra ]]; then
    fallocate -l 1G /var/swap-extra
    chmod 600 /var/swap-extra
    mkswap /var/swap-extra
  else
    echo "/var/swap-extra already exists; leaving it untouched."
  fi
  if ! grep -qE '^[[:space:]]*/var/swap-extra[[:space:]]' /etc/fstab; then
    printf '/var/swap-extra none swap sw,pri=10 0 0\n' >> /etc/fstab
  fi
  systemctl daemon-reload
fi

log "Installation files are in place"
echo
echo "NEXT STEPS:"
echo "1. Configure Google Photos OAuth using docs/GOOGLE_PHOTOS.md."
echo "2. Review /etc/piframe/piframe.env if provider/environment settings are needed."
echo "3. Start backend: sudo systemctl start piframe.service"
echo "4. Check backend: systemctl status piframe.service"
echo "5. Open http://127.0.0.1:5000/ from the Pi."
echo "6. Reboot to start the fullscreen kiosk from the labwc session."
echo
echo "The kiosk autostart entry was installed. It will launch at the next labwc login."
echo "No credentials or tokens were generated or copied."
