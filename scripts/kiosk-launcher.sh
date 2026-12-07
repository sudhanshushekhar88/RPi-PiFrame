#!/usr/bin/env bash
# Supervise Chromium only. Never reboot the Pi or restart the Flask service.
set -Eeuo pipefail

APP_URL="${PIFRAME_URL:-http://localhost:5000/}"
HEALTH_URL="${PIFRAME_HEALTH_URL:-http://127.0.0.1:5000/health}"
STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/piframe"
LOG_FILE="$STATE_DIR/kiosk.log"
STOP_FILE="$STATE_DIR/disable-kiosk"
LOCK_FILE="$STATE_DIR/kiosk.lock"
PROFILE_DIR="$HOME/.config/piframe/chromium-profile"
mkdir -p "$STATE_DIR" "$PROFILE_DIR"
exec >>"$LOG_FILE" 2>&1

if [[ -e "$STOP_FILE" ]]; then
  echo "[$(date -Is)] Kiosk disabled by stop flag: $STOP_FILE"
  exit 0
fi

exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  echo "[$(date -Is)] Another PiFrame kiosk supervisor is already running."
  exit 0
fi

BROWSER="$(command -v chromium || command -v chromium-browser || true)"
if [[ -z "$BROWSER" ]]; then
  echo "[$(date -Is)] ERROR: Chromium executable not found."
  exit 1
fi

until curl -fsS --max-time 3 "$HEALTH_URL" >/dev/null 2>&1; do
  [[ -e "$STOP_FILE" ]] && exit 0
  echo "[$(date -Is)] Waiting for local PiFrame health endpoint."
  sleep 5
done

backoff=5
while [[ ! -e "$STOP_FILE" ]]; do
  echo "[$(date -Is)] Launching PiFrame kiosk."
  "$BROWSER" \
    --user-data-dir="$PROFILE_DIR" \
    --kiosk --start-fullscreen \
    --noerrdialogs --disable-infobars \
    --disable-session-crashed-bubble \
    --no-first-run --no-default-browser-check \
    --disable-background-mode --disable-sync \
    --disable-extensions --disable-component-update \
    --disable-background-networking --password-store=basic \
    "$APP_URL"
  status=$?
  echo "[$(date -Is)] Chromium exited with status $status; retrying in ${backoff}s."
  sleep "$backoff"
  backoff=$((backoff < 60 ? backoff * 2 : 60))
  until curl -fsS --max-time 3 "$HEALTH_URL" >/dev/null 2>&1; do
    [[ -e "$STOP_FILE" ]] && exit 0
    sleep 5
  done
done

echo "[$(date -Is)] Kiosk supervisor stopped."
