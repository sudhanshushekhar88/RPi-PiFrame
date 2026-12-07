# Installation and Operations

## Supported target

- Raspberry Pi 3 Model B+
- Raspberry Pi OS 64-bit (arm64), tested reference OS: Trixie
- Wayland/labwc desktop session for kiosk autostart
- Chromium package available in the Raspberry Pi OS repositories
- Network connection for Google Photos and weather

The installer checks for arm64 and a Debian/Raspberry Pi OS family. It does not flash an SD card or install a desktop environment. The backend listens on IPv4 loopback (`127.0.0.1:5000`) only; IPv6 may be disabled without preventing service startup.

## Fresh OS preparation

1. Flash a current Raspberry Pi OS 64-bit image using Raspberry Pi Imager.
2. Set a non-default username and strong password.
3. Configure Wi-Fi, hostname, locale and timezone in Imager.
4. Boot and complete first-run updates.
5. Log into the desktop at least once to create the labwc user configuration directory.
6. Connect to the network.

## Run the installer

```bash
sudo apt update
sudo apt install -y git
git clone https://github.com/sudhanshushekhar88/RPi-PiFrame.git
cd RPi-PiFrame
chmod +x install.sh
sudo ./install.sh
```

Read the prompts. The installer installs packages, copies project code into `/home/<user>/piframe`, creates a virtual environment, deploys a Flask backend systemd unit and configures labwc autostart.

## Configure Google Photos

Follow [Google Photos setup](GOOGLE_PHOTOS.md). OAuth client secrets and tokens are user-specific and intentionally excluded from Git. Complete the authorization on the device or another trusted local workflow and protect the files with restrictive permissions.

## Start and verify the backend

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now piframe.service
systemctl status piframe.service --no-pager
curl -i --max-time 5 http://127.0.0.1:5000/health
```

A healthy endpoint should return HTTP 200 and JSON with an affirmative `ok` property. The exact response fields depend on the current app version.

Open `http://127.0.0.1:5000/` on the Pi to check the interface.

## Kiosk autostart

The installer appends the kiosk launcher to the target user's `~/.config/labwc/autostart`. Log out/in or reboot to test the fullscreen kiosk.

The kiosk launcher waits for the backend health endpoint before launching Chromium. The backend and Chromium are deliberately separate services/processes so the browser can be diagnosed without stopping the API.

To temporarily disable kiosk startup, comment out the PiFrame line in `~/.config/labwc/autostart` or use the stop flag supported by the launcher if present in the installed version. To restore, re-enable the line and log in again.

## Remote administration

Enable SSH or Raspberry Pi Connect according to your security requirements. Do not expose SSH or the Flask port directly to the public internet. Use a VPN or trusted remote-access service.

## Maintenance

```bash
sudo apt update
sudo apt full-upgrade
sudo systemctl restart piframe.service
journalctl -u piframe.service -n 100 --no-pager
free -h
swapon --show
vcgencmd measure_temp
vcgencmd get_throttled
```

Back up the application configuration and OAuth credentials securely, but never put the backup in the public repository.

## Uninstall

The current installer is deliberately conservative and does not ship an automatic destructive uninstaller. To remove PiFrame:
1. Stop and disable `piframe.service`.
2. Remove the PiFrame labwc autostart line.
3. Remove the memory monitor timer/service if installed.
4. Review and remove `/etc/systemd/system/piframe.service` and its drop-ins.
5. Remove the application directory only after securely backing up any required configuration/tokens.
6. Remove optional swap from `/etc/fstab` only after `swapoff /var/swap-extra`; then delete the swap file if desired.
