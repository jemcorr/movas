# A: the audio mix starts as soon as its function exists (right after the shell is spawned), not when the page says hello.
import sys
root = sys.argv[1]; p = f"{root}/runtime/render.ts"; s = open(p).read()
old = '''// A miss mixes in a worker thread, started once the page has its job: it runs beside the page's plan, after the shell's start-up
// and before the encoders need the cores. Only the mux waits for it.'''
new = '''// A miss mixes in a worker thread, started right after the shell is spawned: it runs beside the shell's start-up and the page's
// plan, while most cores are idle, and before the encoders need them. Only the mux waits for it.'''
assert old in s; s = s.replace(old, new, 1)
old2 = '''const audioStart = () => { if (!audioTask) { audioTask = startAudio(); audioTask.catch(() => {}); } }; // awaited before the mux, which reports any failure\n'''
assert old2 in s; s = s.replace(old2, old2 + "audioStart();\n", 1)
open(p, "w").write(s)
print("audio ok")
