#!/bin/bash
# Bench re-render after a note run (run from the work folder, inside the run's Seatbelt profile).
set -e
./movas render >/dev/null && cp .work/out/master.mp4 out/master.mp4
