#!/bin/bash
# run.sh <label> <shellname: s149|pinned> [render args...]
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
n=$(ls $FILM/out/runs 2>/dev/null | grep -c "^$label-.*\.mp4$")
out=$FILM/out/runs/$label-$n.mp4
load=$(sysctl -n vm.loadavg | tr -d '{}' | awk '{print $1}')
cd $FILM
t0=$(python3 -c 'import time;print(time.time())')
MOVAS_SHELL=$SHELLP HOME=$S/home TMPDIR=$S/tmp /usr/bin/time -p ./movas render --nocache --out=$out "$@" > $S/logs/$label-$n.out 2> $S/logs/$label-$n.err
rc=$?
load2=$(sysctl -n vm.loadavg | tr -d '{}' | awk '{print $1}')
md5=$( [ -f $out ] && md5 -q $out || echo none)
python3 - "$S" "$label" "$n" "$rc" "$load" "$load2" "$md5" "$out" <<'PY'
import sys,json,re
S,label,n,rc,load,load2,md5,out=sys.argv[1:]
o=open(f"{S}/logs/{label}-{n}.out").read(); e=open(f"{S}/logs/{label}-{n}.err").read()
j={}
m=re.search(r"\{\n.*\n\}",o,re.S)
if m:
  try: j=json.loads(m.group(0))
  except Exception as ex: j={"parse":str(ex)}
real=re.search(r"real\s+([\d.]+)",e); user=re.search(r"user\s+([\d.]+)",e); sys_=re.search(r"sys\s+([\d.]+)",e)
rec={"label":label,"n":int(n),"rc":int(rc),"load":float(load),"load2":float(load2),"md5":md5,"real":float(real.group(1)) if real else None,"user":float(user.group(1)) if user else None,"sys":float(sys_.group(1)) if sys_ else None,"ms":j.get("ms"),"page":j.get("page"),"bytes":j.get("bytes"),"conf":(j.get("conformance") or {}).get("ok")}
open(f"{S}/runs.jsonl","a").write(json.dumps(rec)+"\n")
print(json.dumps(rec))
PY
