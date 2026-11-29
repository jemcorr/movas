#!/bin/bash
# Builds one clean copy of the frozen 0.3.9 install per change set, applies the edit scripts, and writes diff -ru patches.
set -e
S=/private/tmp/claude-501/-Users-eduardocorrea-git-movas/bdd52065-fd88-4651-a0ee-c3b07fced245/scratchpad
SRC=/Users/eduardocorrea/git/movas/bench/tools/movas-0.3.9
OUT=/Users/eduardocorrea/git/movas/docs/perf-gap
P=$S/patchwork; rm -rf $P; mkdir -p $P/a
cp -c -R $SRC $P/a/movas-0.3.9
mk() { name=$1; shift; mkdir -p $P/$name; cp -c -R $SRC $P/$name/movas-0.3.9; for e in "$@"; do python3 $S/edits/$e.py $P/$name/movas-0.3.9 >/dev/null; done
  (cd $P && diff -ru -x .deno a/movas-0.3.9 $name/movas-0.3.9 | sed -e "s#^--- a/movas-0.3.9#--- a#" -e "s#^+++ $name/movas-0.3.9#+++ b#" -e "s#^diff -ru -x .deno a/movas-0.3.9/\([^ ]*\) $name/movas-0.3.9/.*#diff -ru a/\1 b/\1#" > $OUT/$name.patch || true); echo "$name: $(grep -c '^+++ ' $OUT/$name.patch) files"; }
mk tcp-encoder-input tcp
mk deno-module-cache denocache
mk delta-frames delta
mk audio-early audio_early
mk recommended tcp denocache delta
