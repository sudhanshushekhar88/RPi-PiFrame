# PiFrame — Raspberry Pi Digital Photo Frame

PiFrame is a fullscreen, online-first photo frame for Raspberry Pi 3B+ and Raspberry Pi OS 64-bit (Trixie). It uses Google Photos Picker to let the user select media, streams images on demand, and presents a clock, date, weather and portrait-friendly ambient background.

## Features

- Google Photos Picker integration (requires each user to configure their own Google Cloud OAuth client).
- Online-first photo streaming; the application does not intentionally archive photo originals on the Pi.
- Fullscreen Chromium kiosk with automatic browser recovery.
- Portrait photos with ambient blurred background, date/time and weather.
- One-worker/four-thread Gunicorn WSGI backend, bound to localhost only.
- Systemd service and optional passive memory monitor; monitor logs but never restarts or kills processes.
- Native Raspberry Pi ZRAM management is preserved; optional 1 GiB low-priority swap file can be enabled at install time.

## Quick installation

Use Raspberry Pi OS **64-bit Desktop** on a Raspberry Pi 3B+. The installer does not flash the SD card or install a complete desktop environment. First boot the desktop, connect Wi-Fi/Ethernet, then run:

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/sudhanshushekhar88/RPi-PiFrame.git
cd RPi-PiFrame
chmod +x install.sh
sudo ./install.sh
```

The application source is tracked under `app/`. A matching versioned snapshot is also stored at `release/piframe-app-source.tar.gz` for source-only packaging; the installer prefers the tracked `app/` tree and uses the archive only as a fallback. The installer creates a local session secret and config, but does not include Google OAuth credentials or tokens. Configure your own OAuth client using [Google Photos setup](docs/GOOGLE_PHOTOS.md).

The kiosk opens `http://localhost:5000/`. Gunicorn binds only to IPv4 loopback (`127.0.0.1:5000`); IPv6 loopback is deliberately not required, so systems with IPv6 disabled can start normally. Do not expose port 5000 to your LAN or the internet. Use SSH or Raspberry Pi Connect for remote administration.

## Hardware

See [Hardware guide](docs/HARDWARE.md). Reference hardware:

- Raspberry Pi 3 Model B+ (1 GB RAM).
- 7-inch HDMI touchscreen, 1024×600, landscape; USB connection for touch if required.
- Reliable 5.1 V / 2.5 A micro-USB power supply and short, good-quality cable.
- 32 GB or larger high-endurance microSD card.
- Wi-Fi or Ethernet and internet access.
- Separate regulated display power where required.
- Ventilated case/heatsink; optional quiet 5 V fan if temperatures justify it.

## Documentation

- [Installation and operations](docs/INSTALLATION.md)
- [Hardware and suggested upgrades](docs/HARDWARE.md)
- [Google Photos OAuth setup](docs/GOOGLE_PHOTOS.md)
- [Memory and swap](docs/MEMORY.md)
- [Network security and WSGI](docs/NETWORK_SECURITY.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Security policy](SECURITY.md)
- [First public release checklist](docs/RELEASE_CHECKLIST.md)

## Security notes

- OAuth credentials, refresh tokens, local config and photos must never be committed.
- The Flask app has settings/Google Photos endpoints and therefore runs on loopback only by default.
- Every state-changing request must carry a same-origin `Origin` header; missing or mismatched origins are rejected.
- The production service uses Gunicorn, not Flask's development server.
- The reference OAuth callback uses localhost HTTP. The installer enables OAuthlib's local HTTP exception only for the loopback-only service. Never reuse that exception for a LAN/public service.
- Disk swap is an emergency fallback, not extra RAM; frequent writes are slow and increase microSD wear.

## Status

The source payload is the tested app snapshot imported from the Raspberry Pi reference deployment. The project still requires a clean-image test on each release and review of Google Photos API/OAuth policy changes. See `docs/RELEASE_CHECKLIST.md`.

## License

A license must be selected and added by the repository owner before accepting third-party code or granting reuse rights.
