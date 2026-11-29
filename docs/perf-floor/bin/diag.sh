#!/bin/bash
# diag.sh <label> <shell> [render args...]: one instrumented render (wrapper ffmpeg, prof log, core and ps samplers).
S=/private/tmp/claude-501/-Users-eduardocorrea-git-movas/bdd52065-fd88-4651-a0ee-c3b07fced245/scratchpad/floor
IDLE=/Users/eduardocorrea/git/movas/bench/lean-runs/tricky-v038-idle/run.log
if [ -f "$IDLE" ] && grep -q "idle at" "$IDLE"; then echo "IDLE-STARTED: bench running, stop"; exit 99; fi
label=$1; shift; sh=$1; shift
case $sh in
  s149) SHELLP=/Users/eduardocorrea/git/movas/vendor/_dl-149.0.7827.155/unpacked/chrome-headless-shell-mac-arm64/chrome-headless-shell;;
  pinned) SHELLP=/Users/eduardocorrea/git/movas/vendor/chrome-headless-shell-mac-arm64/chrome-headless-shell;;
  *) SHELLP=$sh;;
esac
FILM=${FILM:-$S/film}
D=$S/diag/$label; mkdir -p $D; rm -f $D/*
out=$FILM/out/runs/diag-$label.mp4
$S/bin/cpusamp 100 60 > $D/cores.txt & CS=$!
python3 -I $S/bin/pssamp.py $D/ps.jsonl "$SHELLP|ffmpeg -v error|runtime/render.ts|tool/cli.ts" 60 & PS=$!
date +%s.%N > $D/t0; python3 -c 'import time;print(time.time())' > $D/t0
cd $FILM
PATH=$S/wrap:$PATH FFWRAP_LOG=$D/ff.log MOVAS_PROF=$FILM/.work/prof.json MOVAS_TRACE=$FILM/.work/trace.jsonl MOVAS_SHELL=$SHELLP HOME=$S/home TMPDIR=$S/tmp /usr/bin/time -l ./movas render --nocache --out=$out "$@" > $D/out.txt 2> $D/err.txt
rc=$?
python3 -c 'import time;print(time.time())' > $D/t1
perl -e 'select(undef,undef,undef,0.3)'
kill $CS $PS 2>/dev/null
mv $FILM/.work/prof.json $D/prof.json 2>/dev/null
md5 -q $out > $D/md5 2>/dev/null
echo "rc=$rc md5=$(cat $D/md5)"; grep -E "real|user|sys" $D/err.txt | head -3
