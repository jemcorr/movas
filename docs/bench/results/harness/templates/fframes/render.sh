#!/bin/bash
# Bench re-render after a note run (run from the work folder, inside the run's Seatbelt profile).
set -e
cargo run --release --offline --locked -q -- render -o out/master.mp4
