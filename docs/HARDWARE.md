# Hardware Guide — Raspberry Pi 3B+

## Validated reference build

| Item | Reference specification | Notes |
|---|---|---|
| Single-board computer | Raspberry Pi 3 Model B+ | 1 GB LPDDR2 RAM; 64-bit-capable BCM2837B0 |
| Operating system | Raspberry Pi OS 64-bit, Trixie | Debian 13 base; use current Raspberry Pi image |
| Display | 7-inch HDMI touchscreen | 1024×600, landscape |
| Display connection | HDMI | Confirm the panel accepts the Pi's HDMI output |
| Display power | Separate regulated supply | Recommended when the panel has a separate power input |
| Network | 2.4 GHz Wi-Fi or Ethernet | Reliable internet required for cloud photos/weather |
| Storage | microSD, 32 GB recommended | High-endurance card preferred for 24/7 operation |
| Power for Pi | Regulated 5.1 V, 2.5 A micro-USB supply | Use a short, low-resistance cable |
| Cooling | Passive heatsink / ventilated enclosure | Small 5 V fan for warm or enclosed installations |

## Recommended purchasing specification

These are selection criteria, not endorsements of a particular seller or part number.

### Essential

1. **Raspberry Pi 3B+** — the installer targets the 64-bit OS and this board's resource limits.
2. **Power supply** — regulated 5.1 V supply capable of at least 2.5 A at the Pi, with a short, good-quality micro-USB cable. Avoid relying on a generic phone charger or an underspecified power bank.
3. **microSD card** — 32 GB or larger, reputable brand, A1/A2-class where compatible, preferably high-endurance for write-heavy environments.
4. **HDMI screen** — 7-inch 1024×600 HDMI panel is the tested reference. Confirm HDMI connector, supported timing, touch interface and power requirements before purchase.
5. **Touch USB connection** — many HDMI touchscreens use a separate USB cable for touch input. HDMI alone normally carries video, not USB touch data.
6. **Enclosure and mounting** — allow airflow and strain relief for HDMI, USB and power cables.

### Recommended reliability upgrades

- A ventilated case with a SoC heatsink; add a quiet 5 V fan only if measured temperatures justify it.
- A separate, correctly rated display supply if the screen draws significant current.
- A small UPS/HAT or regulated DC backup if power interruptions are common. Verify that it supplies a stable voltage and sufficient current.
- A USB SSD for future persistent data or swap-intensive use. The Pi 3B+ USB 2.0 interface limits throughput; it is still generally preferable to heavy swap writes on a microSD card.
- Ethernet where Wi-Fi coverage is unreliable.

## Power and thermal guidance

- The Raspberry Pi 3B+ is sensitive to voltage drop across poor cables and undersized supplies.
- Investigate any non-zero undervoltage/throttling flags with `vcgencmd get_throttled`; interpret the bit flags rather than assuming every non-zero value means a current fault.
- Measure temperature under sustained load using `vcgencmd measure_temp`.
- Do not raise the firmware thermal limit to mask cooling problems.
- A reboot loop is not a normal memory-management remedy. Check power, temperature, kernel logs and OOM events first.

## Display compatibility checklist

Before buying a different panel, verify:

- HDMI input and the target resolution/refresh rate.
- Whether 1024×600 is natively supported.
- Touch controller interface (USB is simplest for generic HDMI displays).
- Touch orientation/rotation support in the OS.
- Panel power voltage/current and whether its supply is independent of the Pi.
- Mounting dimensions and cable exit direction.

## Reference build topology

```text
Regulated 5.1 V / 2.5 A supply
             |
       Raspberry Pi 3B+
        |      |      |
       HDMI   USB    Wi-Fi/Ethernet
        |      |      |
   HDMI panel  Touch  Internet
        |
 Separate display power (when required)
```

## Performance expectations

The Pi 3B+ has 1 GB physical RAM and is a constrained kiosk platform. Chromium, the Wayland compositor, remote support and the Flask service share that memory. Keep the UI lightweight, avoid unnecessary browser extensions and tabs, and monitor available memory during real slideshow operation.

See [Memory and swap](MEMORY.md) for the tested ZRAM-plus-fallback strategy.
