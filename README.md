# party-in-the-bathroom

A push-button bathroom disco for brick-and-mortar shops. Someone presses a button on
the bathroom wall, and for 15 seconds the main lights go out, a disco ball spins, and
a random song plays. Then everything goes back to normal.

Each bathroom has its own Raspberry Pi in the back office, running the program in
[`bathroom-disco/`](bathroom-disco/). Music lives on a swappable USB stick, so the
playlist can change with the seasons.

## How it works

```
 [wall button] ──low-voltage wire──▶ Raspberry Pi ──▶ amp ──▶ ceiling speaker
                                          │
                                          ├──▶ power relay ──▶ disco ball + spotlight
                                          │
                                          └──▶ Shelly relay (Wi-Fi) ──▶ main lights off
```

- **Button press:** the Pi waits for a real press (not wire noise), then starts the show.
  Presses during the show or a short cooldown after it are ignored.
- **Music:** a random track from the USB stick named `DISCO`, never the same one twice
  in a row, cut at 15 seconds with a fade-out.
- **Lights:** a Shelly smart relay behind the existing light switch turns the lights
  off, and turns them back on *by itself* after about 20 seconds, even if the Pi
  crashes mid-show.
- **Fail-safe:** if anything goes wrong, the program defaults to lights on and disco
  ball off.

## Getting started

Everything you need is in [`bathroom-disco/README.md`](bathroom-disco/README.md): setup on
each Pi, wiring, music, and the options for cutting the lights.

For the full wiring drawing, pin and terminal tables, and parts list, open
[`docs/wiring-schematic.html`](docs/wiring-schematic.html) in a browser.

Quick version, on each Pi:

```bash
cd bathroom-disco
nano config.toml           # set the bathroom name and light settings
bash install.sh            # installs and starts it at boot
python3 disco.py --check   # shows which music it found on the USB stick
```

## Status

The software is written but **hasn't been tested on real hardware yet**. Cutting the
main lights needs a licensed electrician for the Shelly (or relay) install.
