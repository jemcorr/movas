#!/bin/bash
# Bench re-render after a note run (run from the work folder, inside the run's Seatbelt profile).
set -e
HELIOS_BROWSER_ARGS="--allow-file-access-from-files" npx @helios-project/cli render index.html -o out/master.mp4 --width 1080 --height 1920 --fps 30 --duration 60 --mode dom
