#!/bin/bash
# encoder split on the engine film: n=3, settings alternated, full redraw, no audio, one render at a time
cd /Users/eduardocorrea/git/movas
S=/private/tmp/claude-501/speed; export MOVAS_FILM=$S/film MOVAS_PUBLIC=$S/film/assets
flags() { case $1 in x264-crf16) echo "";; x264-crf20) echo "--crf=20";; x264-ultrafast) echo "--preset=ultrafast --crf=30";; vt-q80) echo "--preset=vt --crf=80";; esac; }
./movas render --nocache --noaudio --out=$S/film/.work/out/warm.mp4 >/dev/null 2>&1
for rep in 1 2 3; do for k in x264-crf16 x264-crf20 x264-ultrafast vt-q80; do
  t0=$(python3 -c 'import time;print(time.time())')
  ./movas render --nocache --noaudio $(flags $k) --out=$S/film/.work/out/$k-$rep.mp4 > $S/$k-$rep.log 2>&1; rc=$?
  t1=$(python3 -c 'import time;print(time.time())')
  echo "$k $rep rc=$rc $(python3 -c "print(round($t1-$t0,2))") $(stat -f%z $S/film/.work/out/$k-$rep.mp4 2>/dev/null)" | tee -a $S/times.txt
done; done
echo DONE
