# First Public Release Checklist

The repository includes the imported application source and deployment tooling. Do not tag a runnable release before completing every required validation item.

## Application content
- [ ] Confirm `app/server.py`, `app/wsgi.py`, `app/templates/` and `app/static/` match the validated device snapshot.
- [ ] Confirm `requirements.txt` matches the tested Raspberry Pi environment.
- [ ] Import required non-secret scripts and configuration examples.
- [ ] Remove personal names, LAN IPs, hostnames, OAuth data and local file paths.
- [ ] Confirm no photos, tokens, credentials, caches or logs are committed.

## Installer validation
- [ ] Run `bash -n install.sh`.
- [ ] Run shell linting and review every privileged operation.
- [ ] Verify the installer handles an existing `/home/<user>/piframe` without deleting user data.
- [ ] Verify it does not overwrite OAuth client or token files.
- [ ] Verify service hardening does not block required runtime file access.
- [ ] Verify labwc autostart is added once and doesn't duplicate entries.
- [ ] Confirm optional swap is opt-in and creates exactly one fstab entry.
- [ ] Confirm a failed dependency install leaves the previous working app intact.

## Clean-image test
- [ ] Flash a fresh Raspberry Pi OS 64-bit image on a spare microSD.
- [ ] Test on Raspberry Pi 3B+ and 7-inch 1024×600 HDMI screen.
- [ ] Verify boot target, display manager, touch input and automatic login.
- [ ] Verify OAuth selection and actual image stream.
- [ ] Verify automatic slideshow advance, portrait ambient backdrop, date/time and weather.
- [ ] Run a 24-hour stability test, with memory, swap, temperature and power logging.
- [ ] Test recovery after Wi-Fi loss, CDN timeout and Chromium exit.
- [ ] Test reboot and power restoration.
- [ ] Confirm no local photo archive is created.

## Release documentation
- [ ] Add a license chosen by repository owner.
- [ ] Confirm current Google Photos API product and OAuth policy.
- [ ] Add app version and supported OS release matrix.
- [ ] Add screenshots captured from a clean install.
- [ ] Create a tagged release only after all checks pass.
