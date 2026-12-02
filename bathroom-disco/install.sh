#!/usr/bin/env bash
# Installs the bathroom disco as a service that starts at boot.
# Run from this folder on the Pi:   bash install.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"

sudo apt-get update
sudo apt-get install -y mpv python3-gpiozero python3-lgpio

mkdir -p ~/disco-media ~/.config/systemd/user
sed "s#__DIR__#$DIR#g" "$DIR/disco.service" > ~/.config/systemd/user/disco.service

# User service (not system) so it can use the desktop's audio (PipeWire).
# "linger" makes it start at boot even before anyone logs in.
sudo loginctl enable-linger "$USER"
systemctl --user daemon-reload
systemctl --user enable --now disco.service

echo
echo "Installed. Useful commands:"
echo "  journalctl --user -u disco -f        # watch the log"
echo "  systemctl --user restart disco       # after editing config.toml"
echo "  python3 $DIR/disco.py --check        # see which music it found"
