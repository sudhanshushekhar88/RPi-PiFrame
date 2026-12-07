#!/usr/bin/env bash
# PiFrame installer for Raspberry Pi OS 64-bit (arm64).
# Usage: sudo ./install.sh
set -Eeuo pipefail

APP_USER="${SUDO_USER:-${USER}}"
APP_HOME="/home/${APP_USER}/piframe"
REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
VENV="${APP_HOME}/.venv"
SYSTEMD_DIR="/etc/systemd/system"

log() { printf '\n[%s] %s\n' "$(date '+%H:%M:%S')" "$*"; }
die() { echo "ERROR: $*" >&2; exit 1; }
need_root() { [[ $EUID -eq 0 ]] || die "Run with sudo: sudo ./install.sh"; }
ask_yes_no() {
  local prompt="$1" default="${2:-N}" answer
  [[ "$default" == "Y" ]] && prompt+=" [Y/n] " || prompt+=" [y/N] "
  read -r -p "$prompt" answer || true
  answer="${answer:-$default}"
  [[ "$answer" =~ ^[Yy]([Ee][Ss])?$ ]]
}

need_root
[[ -n "$APP_USER" && "$APP_USER" != "root" ]] || die "Run from the intended desktop user's account using sudo."
id "$APP_USER" >/dev/null 2>&1 || die "User $APP_USER does not exist."
[[ -d "/home/$APP_USER" ]] || die "Expected /home/$APP_USER not found."
[[ -f "$REPO_DIR/app/server.py" ]] || die "Application source missing: app/server.py. Import the tested app source before installing."
[[ -f "$REPO_DIR/requirements.txt" ]] || die "requirements.txt is missing."
grep -qE '^[[:space:]]*[A-Za-z0-9_.-]+([<=>!~].*)?$' "$REPO_DIR/requirements.txt" || die "requirements.txt appears empty. Populate it from the tested virtual environment before release."

ARCH="$(dpkg --print-architecture)"
[[ "$ARCH" == "arm64" ]] || die "This release targets Raspberry Pi OS 64-bit (arm64). Detected: $ARCH"
[[ -r /etc/os-release ]] || die "Cannot identify operating system."
. /etc/os-release
case "${ID:-}" in raspbian|debian) ;; *) die "Unsupported OS: ${PRETTY_NAME:-unknown}";; esac

log "PiFrame installer"
echo "User: $APP_USER"
echo "OS: ${PRETTY_NAME:-unknown} ($ARCH)"
echo "Source: $REPO_DIR"
echo "The installer will install packages, application files, a venv, systemd units and labwc kiosk autostart."
echo "It never installs OAuth secrets or uploads photos."
ask_yes_no "Continue?" Y || exit 0

log "Installing system dependencies"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  python3 python3-venv python3-pip python3-dev build-essential \
  git curl ca-certificates rsync chromium chromium-common util-linux

if ask_yes_no "Install labwc desktop utilities (only if you already use Raspberry Pi Desktop)?" Y; then
  apt-get install -y --no-install-recommends labwc pcmanfm wlr-randr
fi

log "Preparing application directory"
install -d -o "$APP_USER" -g "$APP_USER" -m 0750 "$APP_HOME"
if [[ "$REPO_DIR" != "$APP_HOME" ]]; then
  rsync -a \
    --exclude '.git/' --exclude '.venv/' --exclude 'credentials.json' \
    --exclude 'token.json' --exclude 'config.json' --exclude 'photos/' \
    --exclude 'cache/' --exclude '*.log' \
    "$REPO_DIR/" "$APP_HOME/"
fi
chown -R "$APP_USER:$APP_USER" "$APP_HOME"
[[ -f "$APP_HOME/app/server.py" ]] || die "Missing app/server.py after copy."
[[ -s "$APP_HOME/requirements.txt" ]] || die "requirements.txt is empty."

log "Creating isolated Python environment"
if [[ ! -x "$VENV/bin/python" ]]; then
  sudo -u "$APP_USER" python3 -m venv "$VENV"
fi
sudo -u "$APP_USER" "$VENV/bin/python" -m pip install --upgrade pip wheel
sudo -u "$APP_USER" "$VENV/bin/pip" install -r "$APP_HOME/requirements.txt"

log "Preparing runtime directories"
install -d -o "$APP_USER" -g "$APP_USER" -m 0700 "$APP_HOME/cache" "$APP_HOME/photos"
install -d -o "$APP_USER" -g "$APP_USER" -m 0750 "/etc/piframe"
# Preserve an existing config and its secrets. Do not invent an example config.
if [[ -e "$APP_HOME/config.json" ]]; then
  chown "$APP_USER:$APP_USER" "$APP_HOME/config.json"
  chmod 0600 "$APP_HOME/config.json"
fi

log "Installing backend systemd service"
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
UMask=0077

[Install]
WantedBy=multi-user.target
EOF

log "Installing passive memory monitor"
install -m 0755 "$APP_HOME/scripts/piframe-memory-watch" /usr/local/bin/piframe-memory-watch
install -m 0644 "$APP_HOME/systemd/piframe-memory-watch.service" "$SYSTEMD_DIR/piframe-memory-watch.service"
install -m 0644 "$APP_HOME/systemd/piframe-memory-watch.timer" "$SYSTEMD_DIR/piframe-memory-watch.timer"

log "Installing kiosk launcher"
install -d -o "$APP_USER" -g "$APP_USER" -m 0755 "/home/$APP_USER/.config/labwc"
AUTOSTART="/home/$APP_USER/.config/labwc/autostart"
touch "$AUTOSTART"
if ! grep -Fq "$APP_HOME/scripts/kiosk-launcher.sh" "$AUTOSTART"; then
  printf '\n# PiFrame kiosk\n%s/scripts/kiosk-launcher.sh &\n' "$APP_HOME" >> "$AUTOSTART"
fi
chown "$APP_USER:$APP_USER" "$AUTOSTART"
chmod 0644 "$AUTOSTART"
chmod 0755 "$APP_HOME/scripts/kiosk-launcher.sh"

log "Enabling services"
systemctl daemon-reload
systemctl enable piframe.service
systemctl enable piframe-memory-watch.timer

log "Optional swap"
if command -v rpi-swap >/dev/null 2>&1; then
  echo "rpi-swap detected; existing ZRAM/writeback configuration is preserved."
fi
if ask_yes_no "Create an additional 1 GiB low-priority /var/swap-extra file?" N; then
  if [[ ! -e /var/swap-extra ]]; then
    fallocate -l 1G /var/swap-extra
    chmod 600 /var/swap-extra
    mkswap /var/swap-extra
  fi
  if ! grep -qE '^[[:space:]]*/var/swap-extra[[:space:]]' /etc/fstab; then
    printf '/var/swap-extra none swap sw,pri=10 0 0\n' >> /etc/fstab
  fi
  systemctl daemon-reload
fi

log "Installer finished"
cat <<EOF

Next:
  1. Follow docs/GOOGLE_PHOTOS.md to configure your own OAuth client and token.
  2. Start backend: sudo systemctl enable --now piframe.service
  3. Verify: curl -i http://127.0.0.1:5000/health
  4. Log into the labwc desktop; kiosk starts from the user autostart file.
  5. Reboot once to verify persistent startup and swap.

Secrets/tokens are not created, copied or uploaded by this installer.
EOF
