#!/usr/bin/env python3
"""Bathroom disco: press the button -> room lights off, disco ball on, music plays.

One copy of this runs on each bathroom's Raspberry Pi. Settings live in config.toml.

    python3 disco.py            # normal mode: wait for button presses forever
    python3 disco.py --once     # run one show right now (testing, no button needed)
    python3 disco.py --check    # list the music it can see, then exit (no hardware)
"""

import argparse
import glob
import logging
import os
import random
import signal
import subprocess
import sys
import time
import tomllib
import urllib.parse
import urllib.request
from pathlib import Path

AUDIO_EXTS = {".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".opus"}
HERE = Path(__file__).resolve().parent
log = logging.getLogger("disco")


# --------------------------------------------------------------------------- music

def find_tracks(folders):
    """Return (folder, [tracks]) for the first folder in the list that has music.

    Re-scanned on every press, so swapping the USB stick / adding files just works.
    """
    for pattern in folders:
        for folder in sorted(glob.glob(os.path.expanduser(pattern))):
            tracks = [
                p for p in Path(folder).rglob("*")
                if p.is_file()
                and p.suffix.lower() in AUDIO_EXTS
                and not p.name.startswith(".")  # skips macOS "._song.mp3" junk files
            ]
            if tracks:
                return folder, sorted(tracks)
    return None, []


def pick_track(tracks, last):
    choices = [t for t in tracks if t != last] or tracks
    return random.choice(choices) if choices else None


def start_music(track, show_cfg, audio_cfg):
    secs = show_cfg.get("seconds", 15)
    fade = show_cfg.get("fade_out_seconds", 2)
    cmd = [
        "mpv", "--no-video", "--no-terminal", "--really-quiet",
        f"--volume={audio_cfg.get('volume', 80)}",
        f"--length={secs}",
    ]
    if fade > 0:
        cmd.append(f"--af=lavfi=[afade=t=out:st={max(secs - fade, 0)}:d={fade}]")
    if audio_cfg.get("device"):
        cmd.append(f"--audio-device={audio_cfg['device']}")
    cmd += ["--", str(track)]
    return subprocess.Popen(cmd)


def stop_music(player):
    if player and player.poll() is None:
        player.terminate()
        try:
            player.wait(timeout=2)
        except subprocess.TimeoutExpired:
            player.kill()


# --------------------------------------------------------------------------- lights

class Lights:
    """Turns the room's main lights off for the show and back on afterward.

    mode = "shelly": a Shelly smart relay behind the existing wall switch (over Wi-Fi).
                     The Shelly is told to turn itself back on after the show even if
                     this Pi crashes or loses power mid-show.
    mode = "relay":  a GPIO pin drives a relay an electrician wired into the light
                     circuit (use the relay's normally-CLOSED contact so lights are on
                     whenever the Pi is off).
    mode = "none":   don't touch the lights.
    """

    def __init__(self, cfg, show_seconds):
        self.cfg = cfg
        self.mode = cfg.get("mode", "none")
        self.failsafe_seconds = show_seconds + cfg.get("failsafe_extra_seconds", 5)
        self.relay = None
        if self.mode == "relay":
            from gpiozero import OutputDevice
            self.relay = OutputDevice(
                cfg["relay_gpio"],
                active_high=cfg.get("relay_active_high", True),
                initial_value=False,  # relay idle = lights on
            )

    def off(self):
        log.info("Lights OFF")
        if self.mode == "shelly":
            self._shelly(on=False)
        elif self.relay:
            self.relay.on()

    def on(self):
        if self.mode == "shelly":
            self._shelly(on=True)
        elif self.relay:
            self.relay.off()
        if self.mode != "none":
            log.info("Lights ON")

    def _shelly(self, on):
        host = self.cfg["shelly_host"]
        sid = self.cfg.get("shelly_switch_id", 0)
        if self.cfg.get("shelly_generation", 2) == 1:
            # Original Shelly 1 / 1PM / 2.5: "timer" = flip back after N seconds
            q = {"turn": "on" if on else "off"}
            if not on:
                q["timer"] = self.failsafe_seconds
            url = f"http://{host}/relay/{sid}?{urllib.parse.urlencode(q)}"
        else:
            # Plus / Pro / Gen3 / Gen4: "toggle_after" = flip back after N seconds
            q = {"id": sid, "on": "true" if on else "false"}
            if not on:
                q["toggle_after"] = self.failsafe_seconds
            url = f"http://{host}/rpc/Switch.Set?{urllib.parse.urlencode(q)}"
        try:
            with urllib.request.urlopen(url, timeout=2) as resp:
                resp.read()
        except Exception as exc:  # never let a Wi-Fi hiccup cancel the party
            log.warning("Couldn't reach Shelly at %s: %s", host, exc)


# --------------------------------------------------------------------------- show

class Show:
    def __init__(self, cfg):
        from gpiozero import OutputDevice

        self.cfg = cfg
        self.show_cfg = cfg.get("show", {})
        self.seconds = self.show_cfg.get("seconds", 15)
        disco_cfg = cfg.get("disco", {})
        self.disco = OutputDevice(
            disco_cfg.get("gpio", 27),
            active_high=disco_cfg.get("active_high", True),
            initial_value=False,
        )
        self.lights = Lights(cfg.get("lights", {}), self.seconds)
        self.last_track = None

    def run(self):
        folders = self.cfg.get("media", {}).get("folders", [])
        folder, tracks = find_tracks(folders)
        track = pick_track(tracks, self.last_track)
        self.last_track = track
        if track:
            log.info("SHOW START - playing %s", track.name)
        else:
            log.warning("SHOW START - no music found in %s (ball only)", folders)

        player = None
        try:
            self.lights.off()
            self.disco.on()
            if track:
                player = start_music(track, self.show_cfg, self.cfg.get("audio", {}))
            time.sleep(self.seconds)
        finally:
            stop_music(player)
            self.disco.off()
            self.lights.on()
            log.info("SHOW END")

    def safe_state(self):
        self.disco.off()
        self.lights.on()


# --------------------------------------------------------------------------- main

def check_media(cfg):
    folders = cfg.get("media", {}).get("folders", [])
    folder, tracks = find_tracks(folders)
    if not tracks:
        print(f"No music found. Looked in: {folders}")
        return 1
    print(f"Using {folder} ({len(tracks)} tracks):")
    for t in tracks:
        print(f"  {t.relative_to(folder)}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=str(HERE / "config.toml"))
    ap.add_argument("--once", action="store_true", help="run one show now and exit")
    ap.add_argument("--check", action="store_true", help="list the music found and exit")
    args = ap.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    with open(args.config, "rb") as f:
        cfg = tomllib.load(f)

    if args.check:
        return check_media(cfg)

    # Turn "systemctl stop" (SIGTERM) into a normal exit so the cleanup below runs.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    from gpiozero import Button

    show = Show(cfg)
    show.safe_state()  # whatever happened before, start with lights on / ball off
    try:
        if args.once:
            show.run()
            return 0

        btn_cfg = cfg.get("button", {})
        button = Button(btn_cfg.get("gpio", 17), pull_up=True, bounce_time=None)
        min_press = btn_cfg.get("min_press_ms", 50) / 1000
        cooldown = cfg.get("show", {}).get("cooldown_seconds", 10)
        log.info("Ready: %s (button on GPIO%s)", cfg.get("name", "disco"), btn_cfg.get("gpio", 17))

        while True:
            button.wait_for_press()
            time.sleep(min_press)
            if not button.is_pressed:  # electrical noise on a long wire, not a finger
                continue
            show.run()
            time.sleep(cooldown)       # presses during the show/cooldown are ignored
            button.wait_for_release()  # someone leaning on the button doesn't loop it
    finally:
        show.safe_state()


if __name__ == "__main__":
    sys.exit(main())
