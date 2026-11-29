#!/bin/bash
# Bench re-render after a note run (run from the work folder, inside the run's Seatbelt profile).
set -e
npx remotion render src/index.ts Master out/master.mp4 --codec=h264 --audio-codec=aac --pixel-format=yuv420p --jpeg-quality=95 --log=error
