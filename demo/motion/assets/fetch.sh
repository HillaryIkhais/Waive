#!/usr/bin/env bash
# Re-download the Mixkit source assets for a full audio rebuild.
# The raw MP3s are deliberately not committed: Mixkit's free licence permits
# use in a finished video but not redistribution of the source files.
set -euo pipefail

cd "$(dirname "$0")"
curl -L --fail --max-time 120 -o classical-vibes-4.mp3 https://assets.mixkit.co/music/684/684.mp3
curl -L --fail --max-time 120 -o click.mp3 https://assets.mixkit.co/active_storage/sfx/1125/1125-preview.mp3
curl -L --fail --max-time 120 -o soft-tick.mp3 https://assets.mixkit.co/active_storage/sfx/1117/1117-preview.mp3
curl -L --fail --max-time 120 -o success.mp3 https://assets.mixkit.co/active_storage/sfx/2865/2865-preview.mp3
ls -lh *.mp3
