#!/bin/bash
# Bench re-render after a note run (run from the work folder, inside the run's Seatbelt profile).
set -e
npx hyperframes render -o out/master.mp4 -f 30 -q delivery --quiet
