# Troubleshooting

## Backend service

```bash
systemctl status piframe.service --no-pager
journalctl -u piframe.service -b -n 100 --no-pager
curl -i --max-time 5 http://127.0.0.1:5000/health
```

Check that the service user can read the app directory and write only to expected runtime/config locations. Do not paste OAuth token contents into a bug report.

## Black screen or kiosk does not appear

1. Verify the desktop session and display:
   ```bash
   systemctl status display-manager --no-pager
   echo "$XDG_SESSION_TYPE $WAYLAND_DISPLAY $DISPLAY"
   wlr-randr
   ```
2. Verify the backend health endpoint.
3. Check whether the kiosk launcher is running:
   ```bash
   pgrep -af 'kiosk-launcher|chromium'
   tail -100 ~/.local/state/piframe/kiosk.log
   ```
4. Check the user's labwc autostart file.
5. Test the local URL in Chromium before diagnosing Google APIs.

## Google Photos images fail

- Confirm internet access and DNS resolution.
- Check the app's connection and selected-item state.
- Check the actual media stream endpoint, not only the metadata API.
- Distinguish OAuth expiry/permission failures from DNS, route, CDN and proxy failures.
- Do not publish image URLs if they contain short-lived access tokens or identifiers.

## Weather missing

Weather requires outbound internet access. Check location detection, provider availability and rate limits. Weather is not essential to the slideshow.

## Reboots, power and temperature

```bash
vcgencmd get_throttled
vcgencmd measure_temp
journalctl -k -b -1 --no-pager | grep -Ei 'under.?voltage|thermal|oom|out of memory'
```

A historical undervoltage or thermal bit may remain set during the current boot after the condition clears. Interpret the status bitfield; do not infer an active fault from a non-zero value alone. Test with a known-good 5.1 V supply and short cable.

## Memory or OOM events

```bash
free -h
swapon --show
zramctl
ps -eo pid,comm,rss,%mem --sort=-rss | head -20
journalctl -k -b --no-pager | grep -Ei 'oom|out of memory|killed process'
```

Reduce browser complexity or move to a board with more RAM if OOM events persist. Increasing swap can prevent some abrupt failures but does not make slow storage equivalent to RAM.

## Chromium graphics warnings

EGL/OpenGL warnings in the kiosk log do not necessarily mean the page failed to render; Chromium may use a fallback. Confirm the actual panel output, test video/photo transitions and inspect Chromium logs before changing GPU flags. Avoid forcing unsupported GLES versions or disabling acceleration without evidence.

## Remote access

Use Raspberry Pi Connect or an SSH connection on a trusted network. A successful SSH connection does not prove the Wayland screen-sharing session is available; test screen sharing separately.
