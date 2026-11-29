#!/bin/bash
# Bench re-render after a note run (run from the work folder, inside the run's Seatbelt profile).
set -e
npx --no-install givemotion render index.html -o out/master.mp4
