# PiFrame — Raspberry Pi Digital Photo Frame

PiFrame is a fullscreen, online-first digital photo frame designed and validated on a Raspberry Pi 3 Model B+ running Raspberry Pi OS (64-bit) Trixie.

It displays selected Google Photos through the Google Photos Picker API, without maintaining a local photo library. The web UI includes a fullscreen slideshow, portrait-friendly ambient background treatment, clock, date and weather.

> **Hardware-specific note:** The reference build uses a Raspberry Pi 3B+, a 7-inch HDMI touchscreen at 1024×600, Wi-Fi and a separately powered display. Other Raspberry Pi models and displays may work, but are not the validated target.

## Features

- Google Photos Picker API integration (user selects albums/photos in Google's consent flow).
- Online-only image delivery: photographs are streamed through the PiFrame backend; images are not intentionally archived on the Pi.
- Fullscreen Chromium kiosk, launched separately from the Flask backend.
- Portrait photograph presentation with ambient blurred backdrop.
- Clock, date and IP-geolocated weather panel.
- Systemd-managed backend with restart-on-failure.
- Labwc desktop autostart for the kiosk launcher.
- Optional passive memory monitor (logs thresholds; never kills/restarts applications).
- Raspberry Pi native `rpi-swap` support; optional extra low-priority swap file.

## Quick install

Start with a fresh Raspberry Pi OS **64-bit** installation. Connect to the network, open a terminal, then:

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/sudhanshushekhar88/RPi-PiFrame.git
cd RPi-PiFrame
chmod +x install.sh
sudo ./install.sh
```

The repository currently contains the installer and documentation scaffold. **The validated application source is not yet committed**, so the installer intentionally stops until `app/server.py`, its templates/static assets, and the tested dependency manifest are added. See [Application source import](#application-source-import) below. The installer does not include or create Google OAuth client secrets. Follow [Google Photos setup](docs/GOOGLE_PHOTOS.md) after the app source is published.

After setup, reboot when prompted. The frame UI is served locally at:

`http://127.0.0.1:5000/`

## Hardware

See [Hardware guide](docs/HARDWARE.md) for the validated parts and suggested upgrades.

Minimum reference hardware:
- Raspberry Pi 3 Model B+ (1 GB RAM)
- Reliable 5.1 V / 2.5 A micro-USB power supply and short, good-quality cable
- microSD card, 32 GB or larger recommended
- HDMI display; reference screen is 7-inch, 1024×600, landscape
- Wi-Fi network
- Optional USB keyboard/mouse for initial setup

A display with its own stable power supply is recommended. Do not power the Pi and a high-current display from an underspecified supply.

## Documentation

- [Installation and operations](docs/INSTALLATION.md)
- [Hardware guide and BOM](docs/HARDWARE.md)
- [Google Photos OAuth/Pick­er setup](docs/GOOGLE_PHOTOS.md)
- [Memory, swap and performance](docs/MEMORY.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Security and privacy](SECURITY.md)

## Important deployment notes

1. **Google API access changes:** Google Photos API policies and OAuth verification requirements can change. Review Google's current documentation and the project guide before creating credentials.
2. **OAuth transport:** The reference development build used a localhost OAuth callback. Never expose the OAuth callback endpoint to an untrusted network. Do not enable insecure OAuth transport globally on a public-facing service.
3. **Weather:** Weather is best-effort and requires internet access and a geolocation/weather provider. Provider availability, rate limits and terms may change.
4. **No secrets in Git:** Never commit OAuth client secrets, refresh tokens, API keys, personal photos, local configuration or logs.
5. **Power matters:** Historical undervoltage can cause unstable boots and application failures. Use an adequate power supply before diagnosing software.
6. **microSD swap:** Disk swap is slow and increases writes. Prefer ZRAM; use additional file-backed swap only as an emergency fallback.

## Installation model

`install.sh` installs dependencies, creates an isolated Python virtual environment, installs Python requirements, deploys systemd units and configures the kiosk startup entry for the logged-in user. It preserves existing application data and refuses to overwrite OAuth secrets.

The app source in `app/` is intentionally separate from operating-system setup. Review the code and configuration before running the installer on a device.

## Application source import

Before using the one-command installation on a fresh device, import the complete tested application from the working Raspberry Pi deployment:

- `app/server.py`
- `app/templates/`
- `app/static/`
- the exact `requirements.txt` from the device
- required app scripts/config templates, after removing local paths and secrets

For example, from the Pi, review and copy the source into a clean clone of this repository. Do not copy `.venv/`, `credentials.json`, `token.json`, personal config, logs, caches or local photos. Compare the app source to the currently working version, then commit and test the complete tree on a fresh microSD card. The repository's `app/PLACEHOLDER.txt` is an explicit marker, not runnable code.

## License

Choose and add the license appropriate for your intended distribution before accepting external contributions. Until a license file is added, standard copyright applies and reuse is not automatically granted.
