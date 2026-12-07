#!/usr/bin/env bash
# PiFrame installer for Raspberry Pi OS 64-bit on Raspberry Pi 3B+.
# Run from a normal desktop-user shell: sudo ./install.sh
set -Eeuo pipefail

APP_USER="${SUDO_USER:-${USER:-}}"
REPO_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_STAGE=""
SOURCE_DIR="$REPO_DIR"
APP_HOME="/home/${APP_USER}/piframe"
VENV="${APP_HOME}/.venv"
SYSTEMD_DIR="/etc/systemd/system"
ENV_FILE="/etc/piframe/piframe.env"

log() { printf '\n[%s] %s\n' "$(date '+%H:%M:%S')" "$*"; }
die() { echo "ERROR: $*" >&2; exit 1; }
ask_yes_no() {
  local prompt="$1" default="${2:-N}" answer
  [[ "$default" == "Y" ]] && prompt+=" [Y/n] " || prompt+=" [y/N] "
  read -r -p "$prompt" answer || true
  answer="${answer:-$default}"
  [[ "$answer" =~ ^[Yy]([Ee][Ss])?$ ]]
}
[[ $EUID -eq 0 ]] || die "Run with sudo: sudo ./install.sh"
[[ -n "$APP_USER" && "$APP_USER" != root ]] || die "Run from the intended non-root desktop account."
id "$APP_USER" >/dev/null 2>&1 || die "User $APP_USER does not exist."
[[ -d "/home/$APP_USER" ]] || die "Expected /home/$APP_USER not found."
# Source is kept as a versioned release archive in Git so the installer can
# fetch a single, deterministic application payload. A checked-out source tree
# also works, which is useful for developers.
if [[ ! -f "$SOURCE_DIR/app/server.py" && -f "$REPO_DIR/release/piframe-app-source.tar.gz" ]]; then
  SOURCE_STAGE="$(mktemp -d)"
  trap '[[ -n "$SOURCE_STAGE" ]] && rm -rf "$SOURCE_STAGE"' EXIT
  tar -tzf "$REPO_DIR/release/piframe-app-source.tar.gz" >/dev/null || die "Application source archive is corrupt."
  tar --no-same-owner -xzf "$REPO_DIR/release/piframe-app-source.tar.gz" -C "$SOURCE_STAGE"
  SOURCE_DIR="$SOURCE_STAGE"
fi
[[ -f "$SOURCE_DIR/app/server.py" && -f "$SOURCE_DIR/app/wsgi.py" ]] || die "Application source missing. Expected app/server.py and app/wsgi.py."
[[ -f "$SOURCE_DIR/app/templates/index.html" && -f "$SOURCE_DIR/app/static/frame.js" ]] || die "Application templates/static assets are incomplete."
[[ -s "$SOURCE_DIR/requirements.txt" ]] || die "requirements.txt is empty."

ARCH="$(dpkg --print-architecture)"
[[ "$ARCH" == arm64 ]] || die "This installer requires Raspberry Pi OS 64-bit (arm64); detected $ARCH."
[[ -r /etc/os-release ]] || die "Cannot identify operating system."
. /etc/os-release
[[ "${ID:-}" == debian || "${ID:-}" == raspbian ]] || die "Unsupported OS: ${PRETTY_NAME:-unknown}."

log "PiFrame installer"
echo "User: $APP_USER"
echo "OS: ${PRETTY_NAME:-unknown} / $ARCH"
echo "Target: Raspberry Pi 3B+ reference build"
echo "Web service will bind to loopback only (127.0.0.1 and ::1)."
echo "Google OAuth credentials and tokens are not included."
ask_yes_no "Install PiFrame and required packages?" Y || exit 0

log "Installing system dependencies"
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  python3 python3-venv python3-pip python3-dev build-essential \
  git curl ca-certificates rsync openssl chromium chromium-common util-linux

if ask_yes_no "Install labwc desktop utilities (skip only for an already-configured Pi desktop)?" Y; then
  apt-get install -y --no-install-recommends labwc pcmanfm wlr-randr
fi

log "Copying application source while preserving local secrets and runtime data"
install -d -o "$APP_USER" -g "$APP_USER" -m 0750 "$APP_HOME"
if [[ "$REPO_DIR" != "$APP_HOME" ]]; then
  rsync -a \
    --exclude '.git/' --exclude '.venv/' --exclude 'credentials.json' \
    --exclude 'token.json' --exclude 'config.json' --exclude 'photos/' \
    --exclude 'cache/' --exclude '*.log' --exclude '__pycache__/' \
    "$REPO_DIR/" "$APP_HOME/"
fi
# Overlay the application payload after repository scaffolding so the marker
# file in app/ does not replace the runnable source.
if [[ "$SOURCE_DIR" != "$REPO_DIR" ]]; then
  rsync -a "$SOURCE_DIR/" "$APP_HOME/"
fi
chown -R "$APP_USER:$APP_USER" "$APP_HOME"

log "Creating Python virtual environment"
if [[ ! -x "$VENV/bin/python" ]]; then
  sudo -u "$APP_USER" python3 -m venv "$VENV"
fi
sudo -u "$APP_USER" "$VENV/bin/python" -m pip install --upgrade pip wheel
sudo -u "$APP_USER" "$VENV/bin/pip" install -r "$APP_HOME/requirements.txt"

log "Preparing application state and configuration"
install -d -o "$APP_USER" -g "$APP_USER" -m 0700 "$APP_HOME/cache" "$APP_HOME/photos"
if [[ ! -e "$APP_HOME/config.json" ]]; then
  install -o "$APP_USER" -g "$APP_USER" -m 0600 "$APP_HOME/config.example.json" "$APP_HOME/config.json"
else
  chown "$APP_USER:$APP_USER" "$APP_HOME/config.json"
  chmod 0600 "$APP_HOME/config.json"
fi

log "Creating persistent local-only session secret"
install -d -m 0700 /etc/piframe
touch "$ENV_FILE"
chmod 0600 "$ENV_FILE"
if ! grep -q '^PIFRAME_SECRET_KEY=' "$ENV_FILE"; then
  printf 'PIFRAME_SECRET_KEY=%s\n' "$(openssl rand -hex 32)" >> "$ENV_FILE"
fi
if ! grep -q '^OAUTHLIB_INSECURE_TRANSPORT=' "$ENV_FILE"; then
  # OAuth callback remains HTTP localhost only. Never expose this app on the LAN.
  printf 'OAUTHLIB_INSECURE_TRANSPORT=1\n' >> "$ENV_FILE"
fi
if ! grep -q '^PIFRAME_ALLOWED_HOSTS=' "$ENV_FILE"; then
  printf 'PIFRAME_ALLOWED_HOSTS=localhost,127.0.0.1,::1\n' >> "$ENV_FILE"
fi

log "Installing production Gunicorn systemd service"
cat > "$SYSTEMD_DIR/piframe.service" <<EOF
[Unit]
Description=PiFrame online-first photo frame backend (Gunicorn)
Wants=network-online.target
After=network-online.target
StartLimitIntervalSec=300
StartLimitBurst=5

[Service]
Type=simple
User=$APP_USER
Group=$APP_USER
WorkingDirectory=$APP_HOME/app
Environment=PYTHONUNBUFFERED=1
EnvironmentFile=$ENV_FILE
ExecStart=$VENV/bin/gunicorn --chdir $APP_HOME/app --workers 1 --threads 4 --bind 127.0.0.1:5000 --bind [::1]:5000 --timeout 120 --graceful-timeout 15 --access-logfile - --error-logfile - --capture-output wsgi:app
Restart=on-failure
RestartSec=10
TimeoutStopSec=20
KillSignal=SIGTERM
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=read-only
ReadWritePaths=$APP_HOME
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictSUIDSGID=true
LockPersonality=true

[Install]
WantedBy=multi-user.target
EOF

log "Installing passive memory monitor"
install -m 0755 "$APP_HOME/scripts/piframe-memory-watch" /usr/local/bin/piframe-memory-watch
install -m 0644 "$APP_HOME/systemd/piframe-memory-watch.service" "$SYSTEMD_DIR/piframe-memory-watch.service"
install -m 0644 "$APP_HOME/systemd/piframe-memory-watch.timer" "$SYSTEMD_DIR/piframe-memory-watch.timer"

log "Installing kiosk launcher"
install -d -o "$APP_USER" -g "$APP_USER" -m 0755 "/home/$APP_USER/.config/labwc"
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
systemctl enable piframe.service piframe-memory-watch.timer

log "Optional 1 GiB fallback swap"
if command -v rpi-swap >/dev/null 2>&1; then
  echo "rpi-swap detected; leaving native ZRAM/writeback management unchanged."
fi
if ask_yes_no "Create optional /var/swap-extra (1 GiB, priority 10)?" N; then
  if [[ ! -e /var/swap-extra ]]; then
    fallocate -l 1G /var/swap-extra
    chmod 600 /var/swap-extra
    mkswap /var/swap-extra
  else
    echo "Existing /var/swap-extra found; preserving it."
  fi
  if ! grep -qE '^[[:space:]]*/var/swap-extra[[:space:]]' /etc/fstab; then
    printf '/var/swap-extra none swap sw,pri=10 0 0\n' >> /etc/fstab
  fi
  systemctl daemon-reload
fi

log "Installation complete"
cat <<EOF

Next steps:
  1. Follow docs/GOOGLE_PHOTOS.md and install your own credentials.json.
  2. Protect credentials.json and token.json (chmod 600; owned by $APP_USER).
  3. Start backend: sudo systemctl enable --now piframe.service
  4. Verify: curl -i http://127.0.0.1:5000/health
  5. Log into the labwc desktop; kiosk starts from the user's autostart file.
  6. Reboot once to verify service, timer and kiosk startup.

Security: app binds only to localhost/loopback. Remote administration should use
SSH or Raspberry Pi Connect. Do not expose port 5000 to a LAN or the internet.
EOF
