# Memory, Swap and Performance

## Target device

The validated reference device is a Raspberry Pi 3B+ with approximately 904 MiB reported usable RAM under the tested firmware configuration. Chromium is the largest consumer in the reference stack.

Example observed workload (one session, not a benchmark):
- Chromium browser and renderer/GPU processes: multiple processes, each with its own RSS.
- labwc compositor, desktop panel/file manager and remote desktop services.
- Flask/Python backend.
- Kernel buffers/cache.

Do not sum process RSS values as if all pages were unique: shared libraries and shared memory can be counted more than once.

## Swap design used in the reference setup

- ZRAM: 904 MiB logical capacity, priority 100.
- Optional fallback file: 1 GiB at `/var/swap-extra`, priority 10.
- ZRAM is preferred over the file-backed swap device.
- Raspberry Pi OS Trixie includes `rpi-swap` on supported images; its `zram+file` mode uses a backing file for ZRAM writeback, which is distinct from a traditional swap device.

The observed reference configuration used:
```text
/dev/zram0       partition  904M  priority 100
/var/swap-extra  file       1G    priority 10
```

The 1 GiB disk swap is emergency capacity, **not additional physical RAM**. It is much slower than RAM/ZRAM and may increase microSD writes. It should normally remain mostly unused.

## Recommended policy

1. Keep ZRAM at or near the default capacity of physical RAM.
2. Keep ZRAM priority higher than disk swap.
3. Add a 1 GiB low-priority fallback only if the device has sufficient free space and the operator accepts the SD-card wear/performance trade-off.
4. Prefer a USB SSD for workloads that frequently need disk-backed swap. Pi 3B+ USB throughput is limited, but SSD storage is generally more suitable than a microSD card for sustained writes.
5. Do not increase ZRAM capacity excessively. Large virtual capacity is not equivalent to physical memory; poor compression can consume valuable RAM.
6. Do not configure several independent swap managers. Use the installed `rpi-swap` manager for ZRAM/writeback and a single clearly documented fallback file if desired.
7. Do not use swap usage alone as a trigger to restart Chromium or reboot the Pi.

## Create optional 1 GiB fallback swap

First check whether the file already exists:
```bash
if sudo test -e /var/swap-extra; then
  echo "Existing /var/swap-extra found; inspect it before proceeding."
else
  echo "File path available."
fi
```

Only when it does not exist:
```bash
sudo fallocate -l 1G /var/swap-extra
sudo chmod 600 /var/swap-extra
sudo mkswap /var/swap-extra
sudo swapon --priority 10 /var/swap-extra
```

Verify:
```bash
swapon --show
free -h
stat -c '%a %U:%G %s bytes' /var/swap-extra
```

Make it persistent by adding exactly one line to `/etc/fstab`:
```text
/var/swap-extra none swap sw,pri=10 0 0
```

Then reload systemd:
```bash
sudo systemctl daemon-reload
```

Do not add a duplicate fstab entry. Do not run `mkswap` on a swap file while it is active; use `swapoff` first.

## Monitor memory

```bash
free -h
swapon --show
zramctl
ps -eo pid,comm,rss,%mem --sort=-rss | head -20
```

Useful kernel events:
```bash
journalctl -k -b --no-pager | grep -Ei 'oom|out of memory|killed process|thermal|under.?voltage'
```

The included memory monitor is observation-only. Its thresholds are configurable in its script and should be treated as coarse alerts, not hard guarantees. It logs threshold changes and does not kill or restart processes.

## Performance recommendations

- Use one Chromium tab and one dedicated profile.
- Avoid extra desktop panels, file managers and terminals in the production session when not needed.
- Keep images at a reasonable display resolution; avoid unnecessary full-resolution decode/animation work on every frame.
- Avoid frequent polling and unnecessary refreshes.
- Keep logs bounded/rotated.
- Measure memory and temperature after the full system has been running for several hours.
- If OOM events occur, reduce workload or move to a board with more RAM rather than trying to solve the issue with increasingly large swap.

## Important

Swap is not a substitute for adequate power, cooling or memory. Historical undervoltage, thermal throttling or reboot events must be diagnosed independently. Never raise thermal limits to conceal cooling problems.
