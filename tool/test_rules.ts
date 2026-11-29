// Tests for the rule language and its packs. Run with ./movas test-rules. Every rule has a seeded case that must fire and a clean case that must not, on real output of the two films in fixtures/.
// Each test works on a new film under .work/, and never on this tree's film/. Prints PASS name, or FAIL name: reason.
import { evaluate, MeaningError, readMeaning, tokens, type Meaning, type Row } from "./rules.ts";
import { wordsProof } from "./do_edit.ts";
import { loadFilm } from "./movas.ts";

const ROOT = new URL("..", import.meta.url).pathname.replace(/\/$/, "");
const WORK = Deno.env.get("MOVAS_WORK") ?? `${ROOT}/.work`;
const MACHINE_PUBLIC = Deno.env.get("MOVAS_PUBLIC") ?? "";
// The fixtures read this machine's fonts and sounds. Without them every render fails and the failures read as rule bugs.
for (const sub of ["fonts", "sfx"]) {
  try { if (!MACHINE_PUBLIC || !Deno.statSync(`${MACHINE_PUBLIC}/${sub}`).isDirectory) throw 0; } catch {
    console.error(`test-rules needs MOVAS_PUBLIC set to a folder with fonts/ and sfx/ (now ${MACHINE_PUBLIC ? `"${MACHINE_PUBLIC}", which has no ${sub}/` : "unset"}). Run it from a film, or set MOVAS_PUBLIC.`);
    Deno.exit(2);
  }
}
const PORT = parseInt(Deno.env.get("MOVAS_PORT") ?? "4871") + 100;
const only = Deno.args.filter((a) => !a.startsWith("--"));
const dec = (b: Uint8Array) => new TextDecoder().decode(b);
// A test film reads its own .movasrc, so the machine paths this run was given do not pass down.
const NO_MACHINE = { MOVAS_PUBLIC: "", MOVAS_SHELL: "", MOVAS_THREE: "", MOVAS_CHECKS: "", MOVAS_FILM: "", MOVAS_HOME: "" };
const sh = async (cmd: string, args: string[], cwd?: string) => {
  const o = await new Deno.Command(cmd, { args, cwd, env: NO_MACHINE, stdout: "piped", stderr: "piped" }).output();
  return { ok: o.success, code: o.code, out: dec(o.stdout), err: dec(o.stderr), text: dec(o.stdout) + dec(o.stderr) };
};
const PUB = `${WORK}/t-rules-public`;
/** The public folder a test film reads: the machine's fonts and sounds, and a plain tone as the bed. */
const publicFolder = async () => {
  await Deno.mkdir(`${PUB}/audio`, { recursive: true });
  // Relink every run: a link left by an earlier run may point at a folder that moved.
  for (const sub of ["fonts", "sfx"]) { await Deno.remove(`${PUB}/${sub}`).catch(() => {}); await Deno.symlink(`${MACHINE_PUBLIC}/${sub}`, `${PUB}/${sub}`); }
  const r = await sh("ffmpeg", ["-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=110:duration=40", "-ar", "48000", "-ac", "2", `${PUB}/audio/tone.wav`]);
  if (!r.ok) throw new Error(r.err);
};
type Edit = [file: string, from: string, to: string];
const edit = async (d: string, [file, from, to]: Edit) => {
  const p = `${d}/${file}`, s = await Deno.readTextFile(p);
  if (s.split(from).length !== 2) throw new Error(`expected 1 "${from}" in ${file}`);
  await Deno.writeTextFile(p, s.replace(from, () => to));
};
/** A new film holding a fixture's film/ with these edits. An edit outside film/ goes to a copy of the install that only this film names. */
const filmOf = async (fixture: string, name: string, edits: Edit[] = []) => {
  const d = `${WORK}/t-rules-${name}`, toolEdits = edits.filter(([f]) => !f.startsWith("film/"));
  let home = ROOT;
  if (toolEdits.length) {
    home = `${WORK}/t-rules-${name}-install`;
    await Deno.remove(home, { recursive: true }).catch(() => {});
    await Deno.mkdir(home, { recursive: true });
    for (const f of ["programs", "runtime", "tool", "fixtures", "movas", "render.sh", ".movasrc"]) {
      try { await Deno.stat(`${ROOT}/${f}`); } catch { continue; }
      const c = await sh("cp", ["-cR", `${ROOT}/${f}`, `${home}/${f}`]);
      if (!c.ok) throw new Error(c.err);
    }
    // The machine folders stay shared: a link, not a copy, so the copy's films find the same shell, three.js and checks.
    for (const f of ["vendor", "checks"]) {
      try { await Deno.stat(`${ROOT}/${f}`); } catch { continue; }
      await Deno.symlink(`${ROOT}/${f}`, `${home}/${f}`);
    }
    for (const e of toolEdits) await edit(home, e);
  }
  await Deno.remove(d, { recursive: true }).catch(() => {});
  const r = await sh("python3", ["-B", `${home}/tool/new_film.py`, d, `--port=${PORT}`, `--public=${PUB}`]);
  if (!r.ok) throw new Error(r.text);
  await Deno.remove(`${d}/film`, { recursive: true });
  const c = await sh("cp", ["-cR", `${ROOT}/fixtures/${fixture}/film`, `${d}/film`]);
  if (!c.ok) throw new Error(c.err);
  for (const e of edits.filter(([f]) => f.startsWith("film/"))) await edit(d, e);
  return d;
};
const movas = (d: string, args: string[]) => sh(`${d}/movas`, args, d);
/** The rule ids in the Flags section, each with its text, and the Cannot check section. */
const report = async (d: string, args: string[] = ["--nofile"]) => {
  const r = await movas(d, ["film", "--section=flags", ...args]);
  if (!r.ok) throw new Error(`film failed: ${r.text.slice(-500)}`);
  const lines = r.out.split("\n");
  const flags = lines.filter((l) => /^\d+\. (?:warn \(unvalidated\) )?rule /.test(l)).map((l) => ({ id: /^\d+\. (?:warn \(unvalidated\) )?rule ([^:]+):/.exec(l)![1], text: l }));
  const cannot = lines.filter((l) => l.startsWith("- "));
  return { flags, cannot, text: r.out };
};
const fires = (r: { flags: { id: string; text: string }[] }, id: string, on?: string) => r.flags.some((f) => f.id === id && (!on || f.text.includes(on)));
const ids = (r: { flags: { id: string }[] }) => r.flags.map((f) => f.id).join(", ") || "none";
/** The debt film with a rendered preview, made once by the first test that needs it, so any of them runs alone or in any order. */
let debtOnce: Promise<string> | null = null;
const debtFilm = () => debtOnce ??= (async () => {
  const d = await filmOf("debt", "debt");
  const p = await movas(d, ["render", "--preview"]);
  if (!p.ok) throw new Error(`preview failed: ${p.text.slice(-300)}`);
  return d;
})();
const SEED = (kind: string): Edit => ["film/programs/scenes/accounts.js", 'const SEED = "";', `const SEED = "${kind}";`];

// ---------- the language, with no film ----------
const parseFails = async (lines: string, want: string): Promise<string | null> => {
  const d = await Deno.makeTempDir({ dir: WORK, prefix: "t-rules-parse-" });
  try {
    await Deno.writeTextFile(`${d}/meaning.txt`, lines);
    try { readMeaning(d, `${ROOT}/tool`); return `no error for: ${lines}`; } catch (e) {
      if (!(e instanceof MeaningError)) throw e;
      return e.message.includes(want) ? null : `wrong message: ${e.message.slice(0, 200)}`;
    }
  } finally { await Deno.remove(d, { recursive: true }); }
};
const meaningOf = async (lines: string): Promise<Meaning> => {
  const d = await Deno.makeTempDir({ dir: WORK, prefix: "t-rules-parse-" });
  try { await Deno.writeTextFile(`${d}/meaning.txt`, lines); return readMeaning(d, `${ROOT}/tool`); } finally { await Deno.remove(d, { recursive: true }); }
};
const row = (o: Partial<Row>): Row => ({ id: "s01.a", scene: "s01", verb: "text", text: "", words: 0, kv: {}, at: 0, panel: null, ...o });
const G: [string, () => Promise<string | null>][] = [
  ["parse.tension", () => parseFails('tension x claim=/a/ evidence=/b/ min=1 say="y"\n', "tension is gone")],
  ["parse.unknown", () => parseFails("nonsense here\n", "film/meaning.txt:1")],
  ["parse.line", () => parseFails("# comment\n\nnonsense here\n", "film/meaning.txt:3")],
  ["parse.rule", () => parseFails("rule a verb=x\n", "cannot read this rule")],
  ["parse.term", () => parseFails("rule a where verb expect id=x\n", "cannot read the term")],
  ["parse.number", () => parseFails("rule a where words>=x expect id=x\n", "needs a number")],
  ["parse.regex", () => parseFails("rule a where text~/(/ expect id=x\n", "bad regex")],
  ["parse.quote", () => parseFails('rule a where verb=x expect id=y say="open\n', "not closed")],
  ["parse.pack", () => parseFails("use nothing-here\n", "no pack nothing-here")],
  ["parse.verb", () => parseFails("verb x words=a\n", "verb lines belong")],
  ["parse.count", () => parseFails("rule a where count.nope>=1 expect id=x\n", "names no words line")],
  ["parse.drawn", () => parseFails("rule a where drawn.nope=1 expect id=x\n", "drawn facts are")],
  ["parse.same", () => parseFails("rule a where verb=x forbid id=y same=nope\n", "same= takes")],
  ["parse.limit", () => parseFails("limit a\n", "limit takes")],
  ["parse.link-typo", () => parseFails("rule a where verb=x forbid id=y near=3s\n", "there is no link near=")],
  ["parse.within-alone", () => parseFails("rule a where verb=x forbid id=y within=2s\n", "within= needs before= or after=")],
  ["parse.expect-link", () => parseFails("rule a where verb=x expect id=y same=panel\n", "same=panel is a link")],
  ["parse.off-unknown", () => parseFails("off craft.nope\n", "no rule or alike craft.nope")],
  ["parse.exempt-unknown", () => parseFails("exempt craft.nope where verb=msg\n", "no file declares a rule craft.nope")],
  ["parse.count-line", () => parseFails("# one\n\nrule a where count.nope>=1 expect id=x\n", "film/meaning.txt:3: rule a")],
  ["parse.say-limit", () => parseFails('rule a where verb=x expect id=y say="over {nope.limit}"\n', "no limit nope.limit")],
  ["tokens.regex", async () => JSON.stringify(tokens("a text~/b c/i d", "x")) === '["a","text~/b c/i","d"]' ? null : "a regex with a space split"],
  ["layers.replace", async () => { const M = await meaningOf('rule craft.spike where verb=scene expect spikes<=5 say="own"\n'); const r = M.rules.filter((x) => x.id === "craft.spike"); return r.length === 1 && r[0].say === "own" && r[0].from === "film/meaning.txt" ? null : "the film's rule did not replace the pack's"; }],
  ["layers.off", async () => (await meaningOf("off craft.spike\n")).rules.some((x) => x.id === "craft.spike") ? "off left the rule" : null],
  ["layers.off-then-own", async () => { const M = await meaningOf('off craft.spike\nrule craft.spike where verb=scene expect spikes<=5 say="own"\n'); const r = M.rules.filter((x) => x.id === "craft.spike"); return r.length === 1 && r[0].say === "own" ? null : "the film's own rule after off was lost"; }],
  ["layers.say-limit", async () => { const a = (await meaningOf("")).rules.find((x) => x.id === "craft.words_cut")!.say, b = (await meaningOf("limit cover.share 0.5\nlimit cover.frames 9\n")).rules.find((x) => x.id === "craft.words_cut")!.say; return a.includes("at least 20% covered") && a.includes("for 15 frames") && b.includes("at least 50% covered") && b.includes("for 9 frames") ? null : `say texts: ${a} | ${b}`; }],
  ["layers.limit", async () => { const M = await meaningOf("limit spike.px 99\n"); return M.limits.get("spike.px")?.value === 99 ? null : "the film's limit did not win"; }],
  ["layers.pack-order", async () => { const M = await meaningOf("use chat\n"); return M.packs.join() === "chat" && M.rules[0].id.startsWith("craft.") ? null : "craft does not come first"; }],
  ["eval.absent", async () => { const M = await meaningOf('rule t where verb=text expect side=out\nrule u where verb=text expect side!=out\n'); const e = evaluate(M, [row({ kv: {} })], 30); const t = e.stats.find((x) => x.id === "t")!, u = e.stats.find((x) => x.id === "u")!; return t.miss === 1 && u.miss === 0 ? null : `= on an absent key must be false, != true: ${JSON.stringify([t, u])}`; }],
  ["eval.unknown", async () => { const M = await meaningOf('rule t where verb=text expect drawn.align=right\n'); const e = evaluate(M, [row({})], 30); const t = e.stats.find((x) => x.id === "t")!; return t.cannot === 1 && t.miss === 0 ? null : `a fact the film cannot give must refuse: ${JSON.stringify(t)}`; }],
  ["eval.partial", async () => { const M = await meaningOf(""); const scene = row({ id: "s01", verb: "scene", facts: { jitter_elements: 0, spikes: 3, words_cut: 0, flow_jitter: 0 }, partial: { jitter_elements: "gl", spikes: "gl" } }); const e = evaluate(M, [scene], 30); return e.stats.find((x) => x.id === "craft.jitter")!.cannot === 1 && e.stats.find((x) => x.id === "craft.spike")!.miss === 1 ? null : "a partial fact must refuse a pass and let a miss fire"; }],
  ["eval.fact-undeclared", async () => { const M = await meaningOf("use chat\n"); const e = evaluate(M, [row({ verb: "msg", kv: { side: "bot", in: "c" }, text: "a b c", words: 3 })], 30); return e.refused.some((x) => x.why.includes("Add: fact role side=bot")) ? null : `no refusal naming the fix: ${JSON.stringify(e.refused.map((x) => x.why))}`; }],
  ["eval.same-text-panel", async () => { const M = await meaningOf("use chat\n"); const a = row({ id: "s01.a", verb: "msg", kv: { side: "out", in: "c" }, text: "one two three", words: 3, at: 0, panel: "c@s01" }), b = row({ id: "s01.b", verb: "msg", kv: { side: "out", in: "c" }, text: "One two  three", words: 3, at: 30, panel: "c@s01" }), o = row({ id: "s01.o", verb: "msg", kv: { side: "out", in: "d" }, text: "one two three", words: 3, at: 60, panel: "d@s01" }); const e = evaluate(M, [a, b, o], 30); const h = e.hits.filter((x) => x.rule === "chat.repeat"); return h.length === 1 && h[0].row.id === "s01.b" ? null : `chat.repeat: ${h.map((x) => x.row.id)}`; }],
  // `do` words: a program draws a `|` text as one text per line, and a two-part id such as s01.g1 is a score id, not a piece of s01.
  ["do.words-drawn", async () => { const P = (id: string, n: string, drawn: { id: string; scene: string; text: string }[]) => wordsProof({ id, oldWords: "x y", newWords: n, pairs: [], here: false, drawn, literals: [] }).state; const a = P("s01.a", "One two|three four.", [{ id: "s01.a", scene: "s01", text: "One two" }, { id: "s01.a", scene: "s01", text: "three four." }]), b = P("s01.g1", "Five six", [{ id: "s01.g1", scene: "s01", text: "Five six" }, { id: "s01.g2", scene: "s01", text: "seven" }]); return a === "drawn" && b === "drawn" ? null : `lines ${a}, group id ${b}`; }],
  ["do.words-not-drawn", async () => { const r = wordsProof({ id: "s01.a", oldWords: "x y", newWords: "One two|three four.", pairs: [], here: false, drawn: [{ id: "s01.a", scene: "s01", text: "A fixed line" }, { id: "s01.b", scene: "s01", text: "one two three four." }], literals: [] }).state; return r === "none" ? null : `a program that draws other words must not confirm: ${r}`; }],
];

// ---------- the debt reminder: no chat, its own rules, real output ----------
const T: [string, () => Promise<string | null>][] = [
  ["debt.clean", async () => {
    const d = await debtFilm();
    const c = await movas(d, ["check"]);
    if (!c.ok) return `check failed: ${c.text.slice(-300)}`;
    const r = await report(d, [`--file=${d}/.work/out/preview.mp4`]);
    if (r.flags.length) return `the clean film has flags: ${ids(r)}`;
    if (/Selected no line[^\n]*(paid|overdue)/.test(r.text)) return `a project rule selected nothing: ${r.text.slice(0, 400)}`;
    return null;
  }],
  ["debt.paid-owes", async () => {
    const r = await report(await filmOf("debt", "owes", [["film/s02-accounts.movas", '"Payment received today"', '"Marina still owes R$ 340"']]));
    return fires(r, "paid.owes", "s02.statusA") && fires(r, "paid.received", "s02.statusA") ? null : `flags: ${ids(r)}`;
  }],
  ["debt.paid-early", async () => {
    const r = await report(await filmOf("debt", "early", [["film/s02-accounts.movas", "cue flipA @payA+1s", "cue flipA @statusA+1s"]]));
    return fires(r, "paid.received", "s02.statusA") && !fires(r, "paid.owes") ? null : `flags: ${ids(r)}`;
  }],
  ["debt.other-card", async () => {
    // "still owes" on the other card, on screen at the same moment, is not this card's. A word match over the film would fire here.
    const r = await report(await filmOf("debt", "other"));
    return !fires(r, "paid.owes") ? null : `flags: ${ids(r)}`;
  }],
  ["debt.overdue-amount", async () => {
    const r = await report(await filmOf("debt", "amount", [["film/s02-accounts.movas", '"Rui still owes R$ 90"', '"Rui still owes ninety"']]));
    return fires(r, "overdue.amount", "s02.statusB") && !fires(r, "overdue.amount", "s02.statusA") ? null : `flags: ${r.flags.map((f) => f.text).join(" | ").slice(0, 300)}`;
  }],
  ["debt.word-ban", async () => {
    const clean = await movas(await filmOf("debt", "ban0"), ["check"]);
    if (!clean.ok) return "the clean film fails check";
    const seeded = await movas(await filmOf("debt", "ban1", [["film/s03-plan.movas", '"A reminder, not a threat."', '"A reminder, not a lawsuit."']]), ["check"]);
    return !seeded.ok && seeded.text.includes("tone.threat") ? null : `check: ${seeded.text.slice(0, 300)}`;
  }],
  ["debt.no-chat-needed", async () => {
    const c = await movas(await filmOf("debt", "msg", [["film/s03-plan.movas", 'text calm @q.out "A reminder, not a threat."', 'msg calm in=c side=out @q.out "A reminder, not a threat."']]), ["check"]);
    return !c.ok && c.text.includes("format.needed") && c.text.includes("use chat") ? null : `check: ${c.text.slice(0, 300)}`;
  }],
  // Craft, each fault in the fixture's own program. debt.clean is the clean case of each.
  ["craft.jitter", async () => { const r = await report(await filmOf("debt", "jit", [SEED("jitter")])); return fires(r, "craft.jitter", "s02") ? null : `flags: ${ids(r)}`; }],
  ["craft.spike", async () => { const r = await report(await filmOf("debt", "spk", [SEED("spike")])); return fires(r, "craft.spike", "s02") ? null : `flags: ${ids(r)}`; }],
  ["craft.spike-limit", async () => { const r = await report(await filmOf("debt", "spk2", [SEED("spike"), ["film/meaning.txt", "use debt-reminder\n", "use debt-reminder\nlimit spike.px 500\n"]])); return !fires(r, "craft.spike") ? null : `a film's limit did not apply: ${ids(r)}`; }],
  ["craft.spike-off", async () => { const r = await report(await filmOf("debt", "spk3", [SEED("spike"), ["film/meaning.txt", "use debt-reminder\n", "use debt-reminder\noff craft.spike\n"]])); return !fires(r, "craft.spike") ? null : `off did not apply: ${ids(r)}`; }],
  ["craft.words-cut", async () => { const r = await report(await filmOf("debt", "cov", [SEED("cover")])); return fires(r, "craft.words_cut", "s02") ? null : `flags: ${ids(r)}`; }],
  ["craft.contrast", async () => { const r = await report(await filmOf("debt", "con", [SEED("contrast")])); return fires(r, "craft.contrast", "s02.status") ? null : `flags: ${ids(r)}`; }],
  ["craft.clip", async () => { const r = await report(await filmOf("debt", "clp", [SEED("clip")])); return fires(r, "craft.clip", "s02.note") ? null : `flags: ${ids(r)}`; }],
  ["craft.read", async () => { const r = await report(await filmOf("debt", "red", [["film/s01-notice.movas", "end @due+3s", "end @due+0.3s"]])); return fires(r, "craft.read", "s01.due") ? null : `flags: ${ids(r)}`; }],
  ["craft.snap", async () => { const r = await report(await filmOf("debt", "snp", [SEED("snap")])); return fires(r, "craft.snap", "s02") ? null : `flags: ${ids(r)}`; }],
  ["craft.flow", async () => {
    const d = await filmOf("debt", "flo", [SEED("flow")]);
    const p = await movas(d, ["render", "--preview"]);
    if (!p.ok) return `preview failed: ${p.text.slice(-300)}`;
    const r = await report(d, [`--file=${d}/.work/out/preview.mp4`]);
    return fires(r, "craft.flow", "s02") ? null : `flags: ${ids(r)}`;
  }],
  ["craft.sound", async () => {
    const d = await debtFilm();
    const clean = `${d}/.work/out/preview.mp4`;
    const seeded = async (name: string, af: string) => {
      const out = `${d}/.work/out/${name}.mp4`;
      const f = await sh("ffmpeg", ["-v", "error", "-y", "-i", clean, "-c:v", "copy", "-af", af, "-c:a", "aac", "-b:a", "192k", out]);
      if (!f.ok) throw new Error(f.err);
      return report(d, [`--file=${out}`]);
    };
    const loud = await seeded("loud", "volume=24dB");
    if (!fires(loud, "craft.clipping")) return `clipping: ${ids(loud)}`;
    const quiet = await seeded("quiet", "volume=enable='between(t,8,11)':volume=0");
    if (!fires(quiet, "craft.silence")) return `silence: ${ids(quiet)}`;
    const none = await report(d, ["--nofile"]);
    return none.cannot.some((l) => l.startsWith("- craft.clipping") && l.includes("no encoded file")) ? null : `no refusal without a file: ${none.cannot.join(" | ").slice(0, 300)}`;
  }],
  ["blank.span", async () => {
    // A cut to black mid-scene is a defect of the plan; the scene's own first frames on its background are not.
    const full = async (d: string) => { const r = await movas(d, ["report", "--full"]); if (!r.ok) throw new Error(`report failed: ${r.text.slice(-300)}`); return r.out; };
    const seeded = await full(await filmOf("debt", "blk", [SEED("blank")]));
    if (!/blank\.span s02 f204-209 \(6 frames\)/.test(seeded)) return `seeded: ${seeded.split("\n").filter((l) => l.includes("blank")).join(" | ") || "no blank.span"}`;
    const clean = await full(await debtFilm());
    return /blank\.span|text\.gap/.test(clean) ? `clean: ${clean.split("\n").filter((l) => /blank|gap/.test(l)).join(" | ")}` : null;
  }],
  ["blank.span-vignette", async () => {
    // The page's vignette is a fill drawn over everything: it is not picture, so the cut to black still reads as one.
    const r = await movas(await filmOf("debt", "blkv", [SEED("blank"), ["film/rules.movas", "style dock line=8f stagger=3f dock=10f", "style dock line=8f stagger=3f dock=10f\nstyle page vignette=0.5"]]), ["report", "--full"]);
    return /blank\.span s02 f204-209 \(6 frames\)/.test(r.out) ? null : `vignette: ${r.out.split("\n").filter((l) => l.includes("blank")).join(" | ") || "no blank.span"}`;
  }],
  ["blank.span-boundary", async () => {
    // A dip to black over a scene's last frames into the next scene is a transition: a warning, not a defect.
    const r = await movas(await filmOf("debt", "blkb", [SEED("dip")]), ["report", "--full"]), [d, w = ""] = r.out.split("## warnings");
    return !d.includes("blank.span") && /blank\.span s02 f\d+-\d+ \(\d+ frames\) into s03/.test(w) ? null : `boundary: ${r.out.split("\n").filter((x) => x.includes("blank.span")).join(" | ") || "no blank.span"}`;
  }],
  ["text.overflow", async () => {
    // A tag word wider than its 260 px plate names the plate and the size that fits; the clean film's tags fit theirs.
    const full = async (d: string) => { const r = await movas(d, ["report", "--full"]); if (!r.ok) throw new Error(`report failed: ${r.text.slice(-300)}`); return r.out; };
    const long = await full(await filmOf("debt", "wide", [["film/s02-accounts.movas", 'tag statusB on=B @statusA+0.5s "Overdue"', 'tag statusB on=B @statusA+0.5s "Overdue since March"']]));
    if (!/text\.overflow s02\.statusB: \d+ px wide in a 260x72 plate, over by \d+ px left and right, f\d+-\d+; widen the plate to at least \d+ px or use size \d+ px or less/.test(long)) return `wide: ${long.split("\n").filter((l) => l.includes("overflow")).join(" | ") || "no text.overflow"}`;
    const clean = await full(await debtFilm());
    return /text\.overflow/.test(clean) ? `clean: ${clean.split("\n").filter((l) => l.includes("overflow")).join(" | ")}` : null;
  }],
  ["text.overflow-highlight", async () => {
    // A rect behind one word of a line is a highlight, not the line's container.
    const r = await movas(await filmOf("debt", "hil", [SEED("highlight")]), ["report", "--full"]);
    return /text\.overflow/.test(r.out) ? `highlight: ${r.out.split("\n").filter((l) => l.includes("overflow")).join(" | ")}` : null;
  }],
  ["craft.blank", async () => {
    // Flat frames between two hard cuts fire; the same dip with 10-frame ramps does not, nor does the clean preview.
    const d = await debtFilm();
    const clean = `${d}/.work/out/preview.mp4`;
    const seeded = async (name: string, k: string) => {
      const out = `${d}/.work/out/${name}.mp4`;
      const f = await sh("ffmpeg", ["-v", "error", "-y", "-i", clean, "-vf", `geq=lum='lum(X,Y)*${k}':cb='128+(cb(X,Y)-128)*${k}':cr='128+(cr(X,Y)-128)*${k}'`, "-c:a", "copy", out]);
      if (!f.ok) throw new Error(f.err);
      return report(d, [`--file=${out}`]);
    };
    const cut = await seeded("cut", "(1-between(N,200,209))");
    if (!fires(cut, "craft.blank", "f200-209")) return `cut: ${ids(cut)}`;
    const dip = await seeded("dip", "clip((abs(N-204.5)-5)/11,0,1)");
    if (fires(dip, "craft.blank")) return `a ramped dip fired: ${ids(dip)}`;
    const none = await report(d, [`--file=${clean}`]);
    return fires(none, "craft.blank") ? `clean: ${ids(none)}` : null;
  }],
  ["craft.sync", async () => {
    // Each event sound is found by its clip: the clean preview reads on cue, one sound written 4 frames late is named.
    const clean = await report(await debtFilm(), [`--file=${(await debtFilm())}/.work/out/preview.mp4`]);
    if (fires(clean, "craft.sync")) return `clean film flags: ${clean.flags.find((f) => f.id === "craft.sync")!.text.slice(0, 300)}`;
    const d = await filmOf("debt", "late", [["film/s02-accounts.movas", "sfx=ui/drop_003:.5", "sfx=ui/drop_003:.5+4f"]]);
    const p = await movas(d, ["render", "--preview"]);
    if (!p.ok) return `preview failed: ${p.text.slice(-300)}`;
    const r = await report(d, [`--file=${d}/.work/out/preview.mp4`]);
    return fires(r, "craft.sync", "s02.payA#0") && /s02\.payA#0 \S+ f\d+ \+(3\.\d+|4|4\.\d+|5)\b/.test(r.text) ? null : `flags: ${r.flags.map((f) => f.text).join(" | ").slice(0, 400)}`;
  }],
  ["sound.offset", async () => {
    // A sound written off its cue after a save: check names the moved row, report names the offset. A moved cue its sound follows prints no sound line.
    const d = await filmOf("debt", "offset");
    const s = await movas(d, ["save"]);
    if (!s.ok) return `save failed: ${s.text.slice(-300)}`;
    await edit(d, ["film/s02-accounts.movas", "sfx=ui/drop_003:.5", "sfx=ui/drop_003:.5+4f"]);
    const c = await movas(d, ["check"]);
    if (!/sound s02\.payA#0 \S+: f\d+ -> f\d+ \(\+4f\), now 4f after s02\.payA/.test(c.out)) return `check: ${c.out.slice(-400)}`;
    const r = await movas(d, ["report"]);
    if (!/new warning sound\.offset s02\.payA#0: \S+ lands 4f after its cause s02\.payA/.test(r.out)) return `report: ${r.out.slice(-400)}`;
    await edit(d, ["film/s02-accounts.movas", "sfx=ui/drop_003:.5+4f", "sfx=ui/drop_003:.5"]);
    await edit(d, ["film/s02-accounts.movas", "payA on=A @noteB+1s", "payA on=A @noteB+2s"]);
    const m = await movas(d, ["check"]);
    return !m.out.includes("  sound ") && /\b[1-9]\d* events move/.test(m.out) ? null : `moved cue: ${m.out.slice(-400)}`;
  }],
  ["sound.clip", async () => {
    // A re-volumed sound row mixes in process: the clean mix peaks under full scale, the loud one names its frame run as a new defect.
    const d = await filmOf("debt", "clip");
    const s = await movas(d, ["save"]);
    if (!s.ok) return `save failed: ${s.text.slice(-300)}`;
    const r = await movas(d, ["do", "s02.payA", "sfx=ui/drop_003:60"]);
    return /DONE WITH NEW DEFECTS/.test(r.out) && /sound: peak -\d+\.\d -> \+\d+\.\d dBFS; clips f\d+-\d+/.test(r.out) && /new: sound\.clip f\d+-\d+ in s02/.test(r.out) ? null : `do: ${r.out.slice(-500)}`;
  }],
  ["refuse.no-beat", async () => {
    const d = await debtFilm();
    const r = await report(d, [`--file=${d}/.work/out/preview.mp4`]);
    return r.cannot.some((l) => l.startsWith("- craft.bed") && l.includes("beat grid")) ? null : `craft.bed on a film with no beat grid must refuse: ${r.cannot.join(" | ").slice(0, 300)}`;
  }],
  ["refuse.no-sfx", async () => {
    // A film with a bed and no event sounds. craft.sync has nothing to measure, and says so.
    const d = await filmOf("debt", "nosfx", [["film/s01-notice.movas", " sfx=ui/drop_001:.5", ""], ["film/s02-accounts.movas", " sfx=ui/drop_002:.5", ""], ["film/s02-accounts.movas", " sfx=ui/drop_003:.5", ""], ["film/s03-plan.movas", " sfx=ui/drop_004:.5", ""]]);
    const p = await movas(d, ["render", "--preview"]);
    if (!p.ok) return `preview failed: ${p.text.slice(-300)}`;
    const r = await report(d, [`--file=${d}/.work/out/preview.mp4`]);
    return r.cannot.some((l) => l.startsWith("- craft.sync") && l.includes("no event sounds")) ? null : `no refusal: ${r.cannot.join(" | ").slice(0, 300)}`;
  }],
  ["refuse.gl", async () => {
    const r = await report(await filmOf("debt", "gl", [SEED("gl")]));
    return r.cannot.some((l) => l.startsWith("- craft.jitter") && l.includes("s02") && l.includes("GL content")) ? null : `no GL refusal: ${r.cannot.join(" | ").slice(0, 300)}`;
  }],
  ["runtime.seeded", async () => {
    const d = await filmOf("debt", "seeded");
    await Deno.writeTextFile(`${d}/film/programs/scenes/probe.js`, `import { loadThree, withSeeded } from "../lib.js";
export async function install({ extra }) {
  const { THREE } = await loadThree(7);
  let banned = false;
  try { new THREE.Object3D(); } catch { banned = true; }
  const uuid = withSeeded(7, () => new THREE.Object3D().uuid);
  extra.s01 = () => [{ op: "text", decor: true, text: (banned ? "banned " : "open ") + uuid, size: 40, weight: 600, color: "#ffffff", x: 40, y: 100, align: "left" }];
}
`);
    const scan = async () => {
      const r = await movas(d, ["film", "--nofile", "--section=flags"]);
      if (!r.ok) throw new Error(r.text.slice(-400));
      for await (const e of Deno.readDir(`${d}/.work`)) if (e.name.startsWith("film-scan-")) {
        const hit = /"tx":"((?:banned|open) [^"]+)"/.exec(await Deno.readTextFile(`${d}/.work/${e.name}`));
        await Deno.remove(`${d}/.work/${e.name}`);
        if (hit) return hit[1];
      }
      return "";
    };
    const a = await scan(), b = await scan();
    if (!a.startsWith("banned ")) return `the ban is not back after loadThree: ${a}`;
    if (a !== b) return `two runs differ: ${a} and ${b}`;
    const bad = await filmOf("debt", "seeded2");
    await Deno.writeTextFile(`${bad}/film/programs/scenes/probe.js`, `export async function install({ extra }) { extra.s01 = () => [{ op: "rect", x: Math.random() * 10, y: 0, w: 10, h: 10, color: "#fff" }]; }\n`);
    const f = await movas(bad, ["film", "--nofile", "--section=flags"]);
    return !f.ok && f.text.includes("Math.random is not available") ? null : `Math.random in a frame must fail: ${f.text.slice(-300)}`;
  }],
  ["runtime.seeded-overlap", async () => {
    // Two calls that overlap in time: the first to end must not put the ban back while the second still runs.
    const { withSeeded } = await import("../runtime/seeded.js");
    const keep = Math.random, ban = () => { throw new Error("banned"); };
    Math.random = ban;
    try {
      let endA = () => {}, endB = () => {};
      const a = withSeeded(1, () => new Promise<void>((r) => (endA = r))), b = withSeeded(2, () => new Promise<void>((r) => (endB = r)));
      endA(); await a;
      if (Math.random === ban) return "the first call to end put the ban back while the second still runs";
      endB(); await b;
      return Math.random === ban ? null : "the ban is not back after both ended";
    } finally { Math.random = keep; }
  }],
  ["doctor.skips-ds-store", async () => {
    const { listFiles } = await import("./doctor.ts");
    const d = await Deno.makeTempDir({ dir: WORK, prefix: "t-rules-ds-" });
    try {
      await Deno.mkdir(`${d}/sub`);
      for (const f of ["a.txt", ".DS_Store", "sub/.DS_Store", "sub/b.txt"]) await Deno.writeTextFile(`${d}/${f}`, "x");
      const got = (await listFiles(d)).join(",");
      return got === "a.txt,sub/b.txt" ? null : `listed: ${got}`;
    } finally { await Deno.remove(d, { recursive: true }); }
  }],
  ["check.meaning", async () => {
    const c = await movas(await filmOf("debt", "badm", [["film/meaning.txt", "use debt-reminder\n", "use debt-reminder\nnonsense here\n"]]), ["check"]);
    return !c.ok && c.text.includes("error meaning") && c.text.includes("film/meaning.txt:3") ? null : `check: ${c.text.slice(0, 300)}`;
  }],
  ["film.meaning-error", async () => {
    const f = await movas(await filmOf("debt", "badm2", [["film/meaning.txt", "use debt-reminder\n", "use debt-reminder\nnonsense here\n"]]), ["film", "--nofile"]);
    return f.code === 2 && f.text.includes("film/meaning.txt:3") ? null : `exit ${f.code}: ${f.text.slice(0, 300)}`;
  }],
  ["limits.min-text", async () => {
    const low = await movas(await filmOf("debt", "min0"), ["report", "--full"]);
    if (/min\.text s02\.note/.test(low.text)) return "the film's own 30 px rule was not read";
    const high = await movas(await filmOf("debt", "min1", [["film/rules.movas", "rule min.text px=30", "rule min.text px=48"]]), ["report", "--full"]);
    return /min\.text s02\.note/.test(high.text) ? null : `48 px did not fire: ${high.text.slice(-300)}`;
  }],
  ["text.numeric", async () => {
    // A count-up under one id is one defect, not one per number. from= on the line passes the count.
    const count = (name: string, from: string) => filmOf("debt", name, [SEED("count"), ["film/s02-accounts.movas", "cue flipA", `text total on=C @noteA${from} "90"\ncue flipA`]]);
    const r0 = (await movas(await count("num0", ""), ["report", "--full"])).text;
    const lines = r0.split("\n").filter((l) => /text\.unregistered s02\.total/.test(l));
    if (lines.length !== 1 || !/\|numeric/.test(lines[0]) || !/draws \d+ numbers, \d+ to 8\d/.test(lines[0])) return `want one numeric defect: ${lines.join(" / ") || r0.slice(-300)}`;
    const r1 = (await movas(await count("num1", " from=0"), ["report", "--full"])).text;
    if (/text\.unregistered s02\.total/.test(r1)) return "from=0 did not pass the count";
    return /key\.dead s02\.total from/.test(r1) ? "from= read by the program warns key.dead" : null;
  }],
  ["do.sync-literal", async () => {
    // A retime of a line a program draws from a literal frame: the literal takes the score's shift, in the same do.
    const d = await filmOf("debt", "synclit", [SEED("literal")]), path = `${d}/film/s02-accounts.movas`, prog = `${d}/film/programs/scenes/accounts.js`;
    for (const a of [["save"], ["do"]]) { const r = await movas(d, a); if (a[0] === "save" && !r.ok) return `save failed: ${r.text.slice(-300)}`; }
    const before = await Deno.readTextFile(path), progBefore = await Deno.readTextFile(prog);
    const r = await movas(d, ["do", "s02.noteA", "at=@statusB+1s"]);
    if (!r.ok || !/^DONE s02\.noteA/m.test(r.out) || !/program: film\/programs\/scenes\/accounts\.js:\d+ drew the line from its own frame; its literal 36 is now 48/.test(r.out)) return `want DONE with the program literal moved: ${r.text.slice(0, 400)}`;
    if (!(await Deno.readTextFile(prog)).includes("48") || (await Deno.readTextFile(prog)) === progBefore) return "the program literal did not change";
    // do undo puts back the score and the program.
    const u = await movas(d, ["do", "undo"]);
    if (!u.ok || await Deno.readTextFile(path) !== before || await Deno.readTextFile(prog) !== progBefore) return `do undo did not restore both files: ${u.text.slice(0, 300)}`;
    // By hand, with the score alone: plain do names it as a new defect.
    await Deno.writeTextFile(path, before.replace("@statusB+0.5s", "@statusB+1s"));
    const h = await movas(d, ["do"]);
    return /new: sync\.drawn s02\.noteA: score f\d+, drawn from f\d+/.test(h.out) ? null : `plain do: ${h.text.slice(0, 400)}`;
  }],
  ["do.sync-follows", async () => {
    // The same retime on a line drawn from v.ev (film.js draws chat lines) is DONE with its frame count.
    const d = await filmOf("chat", "syncok");
    for (const a of [["save"], ["do"]]) { const r = await movas(d, a); if (a[0] === "save" && !r.ok) return `save failed: ${r.text.slice(-300)}`; }
    const r = await movas(d, ["do", "s01.c", "at=@b+2s"]);
    return r.ok && /^DONE s01\.c/m.test(r.out) && /picture: [1-9]\d* of \d+ frames change/.test(r.out) && !r.out.includes("sync.drawn") ? null : `want DONE with frames: ${r.text.slice(0, 400)}`;
  }],
  ["do.stale-build", async () => {
    // A saved version whose picture and known issues another build made: plain do re-derives them, so no frame reads as changed.
    const d = await filmOf("chat", "stale");
    const s = await movas(d, ["save"]);
    if (!s.ok) return `save failed: ${s.text.slice(-300)}`;
    const pf = `${d}/.movas/saved-picture.json`, kf = `${d}/.movas/known_issues.json`;
    const p = JSON.parse(await Deno.readTextFile(pf)), k = JSON.parse(await Deno.readTextFile(kf));
    p.build = "old"; p.picture.hashes = p.picture.hashes.map((h: string, i: number) => i % 3 ? h : `old${h}`);
    for (const v of Object.values<any>(k.versions)) v.build = "old";
    await Deno.writeTextFile(pf, JSON.stringify(p)); await Deno.writeTextFile(kf, JSON.stringify(k));
    const h = await movas(d, ["do"]);
    if (!/picture: 0 of \d+ frames change\./.test(h.out) || !h.out.includes("made by another movas build")) return `plain do on a stale save: ${h.text.slice(0, 500)}`;
    const h2 = await movas(d, ["do"]);
    return /picture: 0 of \d+ frames change\./.test(h2.out) && !h2.out.includes("another movas build") ? null : `second plain do: ${h2.text.slice(0, 500)}`;
  }],
  ["do.unconfirmed-move", async () => {
    // A hand edit moves one text (s01.p, top=200 to 260) and keeps its words: plain do does not confirm it and does not save; --moves=<ids> confirms them.
    const d = await filmOf("debt", "unc"), path = `${d}/film/s01-notice.movas`;
    for (const a of [["save"], ["do"]]) { const r = await movas(d, a); if (a[0] === "save" && !r.ok) return `save failed: ${r.text.slice(-300)}`; }
    const before = await Deno.readTextFile(path);
    if (!before.includes("top=200")) return "fixture has no top=200 on s01.p";
    await Deno.writeTextFile(path, before.replace("top=200", "top=260"));
    const h = await movas(d, ["do"]);
    // The punch has two word groups, so both move: the line names both ids, and --moves names them all.
    const id = /confirm with: \.\/movas do --moves=(\S+)\. If not/.exec(h.out)?.[1];
    if (!id || !/^DONE WITH UNCONFIRMED MOVES /m.test(h.out) || !h.out.includes("--moves=")) return `want DONE WITH UNCONFIRMED MOVES and --moves=: ${h.text.slice(0, 500)}`;
    const c = await movas(d, ["do", `--moves=${id}`]);
    return /^DONE /m.test(c.out) && !/UNCONFIRMED/.test(c.out) && c.out.includes("confirmed") ? null : `want DONE with confirmed moves for ${id}: ${c.text.slice(0, 500)}`;
  }],
  ["do.group-markup", async () => {
    // ` / ` or `*` on a text line is refused before any write; a punch line still takes its groups and accent.
    const d = await filmOf("debt", "grpmark"), path = `${d}/film/s01-notice.movas`;
    for (const a of [["save"], ["do"]]) { const r = await movas(d, a); if (a[0] === "save" && !r.ok) return `save failed: ${r.text.slice(-300)}`; }
    const before = await Deno.readTextFile(path);
    const r = await movas(d, ["do", "s01.due", "Twelve days / *past the date.*"]);
    if (r.ok || !/^NOT DONE: s01\.due is one text line with no word groups/m.test(r.out) || !/`\*` is markup for punch and dock lines/.test(r.out)) return `want NOT DONE on a text line: ${r.text.slice(0, 400)}`;
    if (await Deno.readTextFile(path) !== before) return "the score changed after NOT DONE";
    const p = await movas(d, ["do", "s01.p", "You owe / *R$ 300.*"]);
    if (!/^DONE/m.test(p.out) || /no word groups/.test(p.out)) return `punch with groups: ${p.text.slice(0, 400)}`;
    return (await Deno.readTextFile(path)).includes('"You owe / *R$ 300.*"') ? null : "the punch line did not take its groups";
  }],
  ["do.sync-fade", async () => {
    // A words edit that moves a fade's first visible frame by one, with the cue where it was, is no retime: DONE, by do and by hand.
    const d = await filmOf("debt", "syncfade", [SEED("fade")]), path = `${d}/film/s02-accounts.movas`;
    for (const a of [["save"], ["do"]]) { const r = await movas(d, a); if (a[0] === "save" && !r.ok) return `save failed: ${r.text.slice(-300)}`; }
    const r = await movas(d, ["do", "s02.noteB", "Rui owes R$90"]);
    if (!/^DONE s02\.noteB/m.test(r.out) || /sync\.drawn|sync:|NOT DONE/.test(r.out)) return `want DONE with no sync line: ${r.text.slice(0, 400)}`;
    await Deno.writeTextFile(path, (await Deno.readTextFile(path)).replace('"Rui owes R$90"', '"Rui still owes R$ 90"'));
    const h = await movas(d, ["do"]);
    return /^DONE /m.test(h.out) && !/sync\.drawn|sync:/.test(h.out) ? null : `plain do after a words-only hand edit: ${h.text.slice(0, 400)}`;
  }],
  ["do.literal-markup", async () => {
    // A lone `*`, or ` / ` with no accent span, is literal text on a one-group line: DONE, and no text.markup for it.
    const d = await filmOf("debt", "litmark");
    for (const a of [["save"], ["do"]]) { const r = await movas(d, a); if (a[0] === "save" && !r.ok) return `save failed: ${r.text.slice(-300)}`; }
    for (const w of ["*Terms apply", "and / or", "5 * 3"]) {
      const r = await movas(d, ["do", "s01.due", w]);
      if (!/^DONE s01\.due/m.test(r.out) || /markup/.test(r.out)) return `"${w}": ${r.text.slice(0, 400)}`;
    }
    return null;
  }],
  ["known.migrate", async () => {
    // A known list saved before count-ups collapsed holds one key per drawn number. Read, it is the one numeric key: no false delta in report or do.
    const d = await filmOf("debt", "kmig", [SEED("count"), ["film/s02-accounts.movas", "cue flipA", `text total on=C @noteA "90"\ncue flipA`]]);
    const s = await movas(d, ["save"]);
    if (!s.ok) return `save failed: ${s.text.slice(-300)}`;
    const kf = `${d}/.movas/known_issues.json`, k = JSON.parse(await Deno.readTextFile(kf));
    let olds: string[] = [], build = "";
    for (const v of Object.values<any>(k.versions)) {
      if (!v.defects?.["text.unregistered|s02.total|numeric"]) continue;
      build = v.build;
      delete v.defects["text.unregistered|s02.total|numeric"];
      ["0", "12", "47"].forEach((n, i) => { v.defects[`text.unregistered|s02.total|${i}`] = `text.unregistered s02.total f${200 + i}: "${n}"`; });
      olds = Object.keys(v.defects);
    }
    if (!olds.length) return "the saved list has no numeric key to turn old";
    await Deno.writeTextFile(kf, JSON.stringify(k));
    const r = await movas(d, ["report"]);
    if (!/: 0 new defects, 0 gone/.test(r.out)) return `report on an old list: ${r.out.split("\n")[0]}`;
    await Deno.writeTextFile(`${d}/.movas/do-last.json`, JSON.stringify({ build, defects: olds, warnings: [] }));
    const h = await movas(d, ["do"]);
    return /0 new defects, 0 new warnings, 0 gone/.test(h.out) ? null : `do on an old do-last: ${h.text.slice(0, 400)}`;
  }],
  ["text.numeric-end", async () => {
    // A count that ends off its score number is its own defect, new against a saved count that ended right. from= also bounds the values.
    const count = (name: string, from: string, cap: string) => filmOf("debt", name, [SEED("count"), ["film/s02-accounts.movas", "cue flipA", `text total on=C @noteA${from} "90"\ncue flipA`], ["film/programs/scenes/accounts.js", "Math.min(+t.text,", `Math.min(+t.text${cap},`]]);
    const d = await count("numend", "", "");
    const s = await movas(d, ["save"]);
    if (!s.ok) return `save failed: ${s.text.slice(-300)}`;
    await edit(d, ["film/programs/scenes/accounts.js", "Math.min(+t.text,", "Math.min(+t.text - 5,"]);
    const r = (await movas(d, ["report"])).text;
    if (!/^1 new defect|[^\d]1 new defect/m.test(r) || !/s02\.total.*85/.test(r)) return `want one new end defect: ${r.slice(-500)}`;
    const f = (await movas(await count("numend1", " from=0", " - 5"), ["report", "--full"])).text;
    if (!/s02\.total[^\n]*ends on 85/.test(f)) return `from=0 ending at 85 passed: ${f.slice(-400)}`;
    const o = (await movas(await count("numend2", " from=50", " + 5"), ["report", "--full"])).text;
    return /s02\.total[^\n]*outside 50 to 90/.test(o) ? null : `from=50 counting past 90 passed: ${o.slice(-400)}`;
  }],
  ["score.id", async () => {
    // A hand edit that drops the space before the time is an error at the score line, and plain do stops on it without a plan pass.
    const d = await filmOf("debt", "glued");
    const s = await movas(d, ["save"]);
    if (!s.ok) return `save failed: ${s.text.slice(-300)}`;
    await edit(d, ["film/s01-notice.movas", "text due @p.out", "text due@p.out"]);
    const c = await movas(d, ["check"]);
    if (c.code !== 1 || !/error score\.id s01-notice\.movas:3 s01\.due@p\.out: an id cannot hold @\. No space before the time\? Put one: due @p\.out/.test(c.text)) return `check exit ${c.code}: ${c.text.slice(0, 300)}`;
    const r = await movas(d, ["do"]);
    return !r.ok && r.out.includes("score.id s01-notice.movas:3") && r.out.includes("failed once") ? null : `do: ${r.text.slice(0, 300)}`;
  }],
  ["limits.dead-air-fps", async () => {
    // 1.7 s at 24 fps is 41 frames: over 1.5 s, and under the 45 frames the old fixed number needed.
    const gap = async (name: string, secs: string) => {
      const d = await filmOf("debt", name, [["film/film.movas", "order s01 s02 s03", "order s01 s02 s03 s04"]]);
      await Deno.writeTextFile(`${d}/film/s04-gap.movas`, `scene s04 "Gap"\nend @start+${secs}s\n`);
      return (await movas(d, ["report", "--full"])).text;
    };
    if (!/dead\.air s04/.test(await gap("air1", "1.7"))) return "a 1.7 s gap at 24 fps did not fire";
    return /dead\.air s04/.test(await gap("air0", "1.2")) ? "a 1.2 s gap fired" : null;
  }],
  ["docs.pages", async () => {
    const chat = await movas(await filmOf("chat", "doc0"), ["brief"]);
    if (!chat.out.includes("The chat format")) return "a film with use chat has no chat page in its brief";
    const debt = await movas(await filmOf("debt", "doc1"), ["brief"]);
    if (debt.out.includes("The chat format") || /`msg/.test(debt.out)) return "a film with no chat reads about msg";
    const rules = await movas(`${WORK}/t-rules-doc1`, ["help", "rules"]);
    return rules.out.includes("A rule refuses rather than passes") ? null : "help rules";
  }],
  ["docs.no-rules-file", async () => {
    const d = await filmOf("debt", "norules");
    await Deno.remove(`${d}/film/rules.movas`);
    const h = await movas(d, ["help"]);
    return h.ok ? null : `help failed with no rules file: ${h.text.slice(-300)}`;
  }],
  // ---------- the chat pack, on the small chat film ----------
  ["chat.clean", async () => { const r = await report(await filmOf("chat", "chat")); return r.flags.length ? `flags: ${r.flags.map((f) => f.text).join(" | ").slice(0, 400)}` : null; }],
  ["chat.repeat", async () => {
    const r = await report(await filmOf("chat", "rep", [["film/s01-one.movas", '"Good. Anything else today?"', '"It is. Do you want the link?"']]));
    return fires(r, "chat.repeat", "s01.g") ? null : `flags: ${ids(r)}`;
  }],
  ["chat.repeat-two-panels", async () => {
    // The fixture repeats a reply in panel P and panel Q, and across scenes. Different conversations must not fire.
    const r = await report(await filmOf("chat", "rep2"));
    return !fires(r, "chat.repeat") ? null : `flags: ${ids(r)}`;
  }],
  ["chat.repeat-short", async () => {
    const r = await report(await filmOf("chat", "rep3", [["film/s01-one.movas", '"It is. Do you want the link?"', '"Yes, sure."'], ["film/s01-one.movas", '"Good. Anything else today?"', '"Yes, sure."']]));
    return !fires(r, "chat.repeat") ? null : `a repeat of 2 words must not fire: ${ids(r)}`;
  }],
  ["chat.sides", async () => {
    const r = await report(await filmOf("chat", "side", [["programs/formats/chat.js", "const bx = isOut ? x + innerW - met.w : x,", "const bx = isOut ? x : x + innerW - met.w,"]]));
    return fires(r, "sent.side") && fires(r, "recv.side") && !fires(r, "sent.fill") ? null : `flags: ${ids(r)}`;
  }],
  ["chat.sent-fill", async () => {
    const r = await report(await filmOf("chat", "fill", [["programs/formats/chat.js", 'out: "#d9fdd3"', 'out: "#58a6ff"']]));
    return fires(r, "sent.fill") && !fires(r, "recv.fill") ? null : `flags: ${ids(r)}`;
  }],
  ["chat.recv-fill", async () => {
    const r = await report(await filmOf("chat", "rfill", [["programs/formats/chat.js", 'in: "#ffffff"', 'in: "#58a6ff"']]));
    return fires(r, "recv.fill") && !fires(r, "sent.fill") ? null : `flags: ${ids(r)}`;
  }],
  ["chat.alike", async () => {
    const r = await report(await filmOf("chat", "alike", [["programs/formats/chat.js", 'in: "#ffffff"', 'in: "#d9fdd3"'], ["programs/formats/chat.js", "const bx = isOut ? x + innerW - met.w : x,", "const bx = x,"]]));
    return fires(r, "chat.sides") ? null : `flags: ${ids(r)}`;
  }],
  ["chat.second-speaker", async () => {
    // Two sent speakers, both green: no flag, since who speaks must not rest on bubble colour.
    const r = await report(await filmOf("chat", "spk", [["film/s01-one.movas", 'msg g in=conv side=out', 'msg g in=conv side=agent'], ["film/meaning.txt", "use chat\n", "use chat\nfact role side=agent sent\n"]]));
    if (r.flags.length) return `flags: ${ids(r)}`;
    // Without the fact line, s01.g lands under Cannot check (chat.undeclared-side). Here the rules must have read it.
    return r.cannot.some((l) => l.includes("s01.g")) ? `s01.g was refused, not checked: ${r.cannot.join(" | ").slice(0, 300)}` : null;
  }],
  ["chat.undeclared-side", async () => {
    const d = await filmOf("chat", "bot", [["film/s01-one.movas", "msg g in=conv side=out", "msg g in=conv side=bot"]]);
    const r = await report(d);
    return r.cannot.some((l) => l.includes("s01.g") && l.includes("Add: fact role side=bot")) ? null : `no refusal: ${r.cannot.join(" | ").slice(0, 300)}`;
  }],
  ["chat.scroll-is-not-clip", async () => {
    // The panel is short, so old lines scroll under the header. With the exempt line they do not flag. Without it, craft.clip fires, so the exemption is what passes them.
    const on = await report(await filmOf("chat", "scr"));
    if (fires(on, "craft.clip")) return `flagged with the exemption: ${ids(on)}`;
    const off = await report(await filmOf("chat", "scr2", [["tool/packs/chat.meaning", 'exempt craft.clip where verb=msg say="A line scrolling under a chat header is not clipping"\n', ""], ["tool/packs/chat.meaning", 'exempt craft.clip where panel~/./ drawn.inPanel=true say="A line inside a chat panel scrolls with it"\n', ""]]));
    return fires(off, "craft.clip") ? null : `no line in this film scrolls under the header, so this test proves nothing: ${ids(off)}`;
  }],
  ["chat.needs-use", async () => {
    const c = await movas(await filmOf("chat", "nouse", [["film/meaning.txt", "use chat\n", ""]]), ["check"]);
    return !c.ok && c.text.includes("format.needed") ? null : `check: ${c.text.slice(0, 300)}`;
  }],
  ["chat.needs-key", async () => {
    const c = await movas(await filmOf("chat", "nokey", [["film/s01-one.movas", "msg a in=conv side=in", "msg a in=conv"]]), ["check"]);
    return !c.ok && c.text.includes("format.key") ? null : `check: ${c.text.slice(0, 300)}`;
  }],
  ["chat.word-ban-scope", async () => {
    // The clean film has "Claro" on a received line in panel conv, out of the ban's scope.
    const clean = await movas(await filmOf("chat", "ban0"), ["check"]);
    if (!clean.ok) return `the clean film fails check: ${clean.text.slice(0, 300)}`;
    const seeded = await movas(await filmOf("chat", "ban1", [["film/s01-one.movas", '"Here it is, and thank you."', '"Claro, here it is."']]), ["check"]);
    return !seeded.ok && seeded.text.includes("voice.helper") ? null : `check: ${seeded.text.slice(0, 300)}`;
  }],
  ["refuse.two-panels", async () => {
    const d = await filmOf("chat", "pan", [["film/s02-two.movas", "tag label on=P @q2+1s", "tag label @q2+1s"], ["film/meaning.txt", "use chat\n", 'use chat\nrule t.panel where verb=tag need verb=msg same=panel say="x"\n']]);
    const r = await report(d);
    return r.cannot.some((l) => l.startsWith("- t.panel") && l.includes("s02.label")) ? null : `no refusal: ${r.cannot.join(" | ").slice(0, 400)}`;
  }],
  ["text.formula", async () => {
    // A formula in quoted text compiles to its value; a broken one is an error and keeps the formula.
    const good = await filmOf("chat", "formula-ok", [["film/s01-one.movas", '"Here it is, and thank you."', '"Here it is, {= round(100*(1-8^-0.4)) }%."']]);
    const line = loadFilm(`${good}/film`, {}).scenes.s01?.lines.find((l) => l.id === "d");
    if (line?.text !== "Here it is, 56%.") return `compiled text: ${line?.text}`;
    const bad = await movas(await filmOf("chat", "formula-bad", [["film/s01-one.movas", '"Here it is, and thank you."', '"Here it is, {= 1/0 }."']]), ["check"]);
    return !bad.ok && bad.text.includes("text.formula") ? null : `check: ${bad.text.slice(0, 300)}`;
  }],
];

await Deno.mkdir(WORK, { recursive: true });
await publicFolder();
let failed = 0, total = 0;
for (const [name, fn] of [...G, ...T]) {
  if (only.length && !only.includes(name)) continue;
  total++;
  try {
    const why = await fn();
    if (why === null) console.log(`PASS ${name}`); else { failed++; console.log(`FAIL ${name}: ${why}`); }
  } catch (e) { failed++; console.log(`FAIL ${name}: ${(e as Error).message.slice(0, 400)}`); }
}
console.log(`${total - failed} of ${total} passed`);
Deno.exit(failed ? 1 : 0);
