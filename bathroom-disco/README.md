# Bathroom Disco

Press the button in the bathroom: the main lights go off, the disco ball comes on,
and a random song plays for 15 seconds. Then everything goes back to normal.
One Raspberry Pi per bathroom, each running this same program with its own `config.toml`.

## Files

| File | What it is |
|---|---|
| `disco.py` | The program |
| `config.toml` | Settings for one bathroom (timing, pins, volume, lights) |
| `disco.service` | Starts the program at boot and restarts it if it crashes |
| `install.sh` | One-time setup on each Pi |

## Setup (per Pi)

1. Flash **Raspberry Pi OS (64-bit, with desktop)** and set up a user.
2. Copy this folder to the Pi, e.g. `/home/<user>/bathroom-disco`.
3. Edit `config.toml` (at least `name`, and `[lights]` once that is installed).
4. `bash install.sh`
5. Test without the button: `python3 disco.py --once`
   (stop the service first with `systemctl --user stop disco`, then start it again after).

Logs: `journalctl --user -u disco -f`

## Music: use a USB stick, not the Pi's own microSD

The Pi's microSD card holds the operating system; pulling it out shuts the Pi down.
Instead, name a USB stick **DISCO** and put the music on it. Swap it any time; the
program re-reads it on every press. If staff like the microSD idea, a cheap USB
microSD reader with a *second* card works the same way.

- Formats: mp3, wav, ogg, flac, m4a, aac, opus. Subfolders are fine.
- Each press plays a random track (never the same one twice in a row), from the start,
  cut at 15 seconds with a short fade.
- **Best results: pre-trim each file to the 15 seconds you want** (the chorus).
  Audacity does this in a minute per song.
- `python3 disco.py --check` lists what the Pi can see on the stick.

## Wiring (low-voltage side)

| Pi pin | Goes to |
|---|---|
| GPIO17 (pin 11) + GND (pin 9) | Wall button (normally-open). No resistor needed; the Pi's internal pull-up is used. |
| GPIO27 (pin 13) + GND | Disco ball power relay input |
| GPIO22 (pin 15) + GND | Light-cut relay (only if `[lights] mode = "relay"`) |
| Audio out | Small amplifier, then speaker wire to the ceiling speaker |

Notes:

- **Button run:** use twisted-pair (e.g. one pair of a Cat5/6 cable). Runs of
  50+ feet can pick up noise; the `min_press_ms` filter handles most of it.
- **Disco ball power:** the easiest safe option is a **Digital Loggers "IoT Power Relay"**,
  a UL-listed power strip with a low-voltage input the Pi can drive directly.
  No mains wiring by you.
- **Audio:** a Pi 4 has a headphone jack; a **Pi 5 does not**, so use a USB audio
  adapter or an amp HAT. The Pi can't drive a ceiling speaker on its own; it needs a
  small amp (a basic 2×15 W class-D board is plenty for a bathroom).
- **Drop ceilings:** if the space above is a return-air plenum, cable in it must be
  plenum-rated (CMP / CL2P). Ask the building or fire marshal if unsure.
- **Power in the ceiling:** a plug-in disco ball and spotlight need an outlet up there.
  If there isn't one, consider a **12 V LED pinspot and a 12 V or battery mirror-ball
  motor**: then everything in the bathroom is low voltage and can be wired from the
  back office.

## Cutting the main lights

You need to interrupt a hard-wired 120 V lighting circuit. In a commercial space,
plan on a licensed electrician (and possibly a permit) for whichever option you pick.
Any electrician can do these; none of them is unusual work.

### Option A (recommended): Shelly smart relay behind the existing switch

A **Shelly 1 Gen3 / Shelly Plus 1** (about $15–25) fits in the wall box behind the
current light switch. The switch keeps working as normal, and the Pi tells the Shelly
over Wi-Fi to turn the lights off. Set `mode = "shelly"` and the Shelly's IP address in
`config.toml`.

Why this is the best option:

- **Small install:** about 30 minutes, no new wires through the ceiling.
- **Fail-safe:** when the Pi turns the lights off, it also tells the Shelly to *turn
  them back on by itself* after 20 seconds. If the Pi crashes or the power blips
  mid-show, the lights still come back.
- If Wi-Fi is down, the lights just stay on. The show runs anyway.

Setup tips: give the Shelly a fixed IP (a DHCP reservation in the router), set its
"power-on default" to **ON**, and leave its local login password off or keep it on a
separate guest/IoT network. (This script doesn't send a password.)

### Option B: hard-wired relay with the Pi as the trigger

An electrician installs a pilot relay (e.g. a Functional Devices **RIB** series relay,
which mounts on a junction box) in the light circuit and runs its low-voltage
control wires back to the Pi alongside the button cable. Set `mode = "relay"`.
Ask them to **use the relay's normally-closed contact**, so the lights are ON whenever
the relay isn't powered (Pi off, Pi crashed, cable cut). Note: most RIB coils need
12–24 V, so you'd drive it through a small relay or transistor module from the Pi,
not straight from the GPIO pin.

### Things to check before cutting the lights

- **Don't make it pitch dark.** Commercial restrooms often need emergency or egress
  lighting, and a dark, wet floor is a slip risk. Leave a night-light or the exit
  fixture on its own circuit. The disco pinspot adds light too.
- **Occupancy sensors:** if the lights are on a motion sensor instead of a switch,
  tell the electrician. The Shelly goes on the sensor's load side, or Option B is used.
- **Landlord/lease:** some leases restrict electrical changes.
