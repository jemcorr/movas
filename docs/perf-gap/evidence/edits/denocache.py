# D: the launcher gives Deno a module cache inside the install unless DENO_DIR is set.
import sys
root = sys.argv[1]; p = f"{root}/movas"; s = open(p).read()
old = '''MOVAS_FILM="$FILM"; MOVAS_HOME="$HERE"\n'''
new = '''MOVAS_FILM="$FILM"; MOVAS_HOME="$HERE"
# Deno's module cache lives in the install, so a run that cannot write the user's cache (a sandbox) still starts from
# compiled modules: about 0.2 s per Deno process. `./movas warm` fills it; any run with write access keeps it current.
export DENO_DIR="${DENO_DIR:-$HERE/.deno}"
[ "${1:-}" = warm ] && exec deno cache --quiet "$HERE/tool/cli.ts" "$HERE/runtime/render.ts" "$HERE/runtime/audio_worker.ts"
'''
assert old in s; s = s.replace(old, new, 1)
open(p, "w").write(s)
g = f"{root}/.gitignore"; t = open(g).read()
if ".deno/" not in t: open(g, "a").write(("" if t.endswith("\n") else "\n") + "# Deno's module cache for this install (./movas warm).\n.deno/\n")
print("denocache ok")
p = f"{root}/tool/doctor.ts"; s = open(p).read()
old = '''/** Finder writes .DS_Store into folders it shows, so it is never part of a locked folder. */
const skipped = (path: string) => path === ".DS_Store" || path.endsWith("/.DS_Store");'''
new = '''/** Finder writes .DS_Store into folders it shows, so it is never part of a locked folder. The install's Deno module cache
 * (.deno, see ./movas) changes on every run with write access and holds no input of the render. */
const skipped = (path: string) => path === ".DS_Store" || path.endsWith("/.DS_Store") || path === ".deno" || path.startsWith(".deno/");'''
assert s.count(old) == 1; s = s.replace(old, new, 1); open(p, "w").write(s)
print("doctor skip ok")
