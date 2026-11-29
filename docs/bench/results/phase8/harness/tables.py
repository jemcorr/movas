#!/usr/bin/env python3
"""Phase-8 tables (docs/bench/tricky-prereg.md §5 and §7) from the run folders.

First cut: passing cuts (score.json pass), median dollars, median output tokens, each as a share of Remotion's
median; median wall, model time, tool time, peak context; the checks each cut failed.
Chains: per arm, correct notes (scorer verdict, score_rc 0), median dollars per note, median over chains of
(chain dollars / correct notes in the chain), median wall, model, tool and render time, peak context; per note,
correct runs; report truth (STATUS DONE against correct); analyst frame reads (reads/read-Cn.md) beside the
scorer; the C6 secondary score (amendment 4).

Usage: tricky/tables.py [root] [outdir]   (defaults lean-runs/tricky, ../docs/bench/results/phase8)
Writes <outdir>/table.json and <outdir>/table.md.
"""
import json
import re
import statistics as st
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
root = Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / "lean-runs/tricky")
outdir = Path(sys.argv[2] if len(sys.argv) > 2 else HERE.parents[1] / "docs/bench/results/phase8")
ARMS = ["control", "fframes", "framefields", "givemotion", "helios", "hyperframes", "movas", "remotion", "revideo"]


def med(xs):
    xs = [x for x in xs if x is not None]
    return st.median(xs) if xs else None


def num(p):
    try:
        return float(Path(p).read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return None


def tel(d):
    p = d / "telemetry.json"
    return json.loads(p.read_text()) if p.exists() else {}


def share(x, base):
    return None if x is None or not base else round(100 * x / base)


# ---------------------------------------------------------------- first cuts
cuts = {}
for d in sorted(root.glob("A-*-[0-9]")):
    arm, rep = d.name[2:].rsplit("-", 1)
    s = json.loads((d / "score.json").read_text()) if (d / "score.json").exists() else {}
    t = tel(d)
    cuts.setdefault(arm, []).append({
        "rep": int(rep), "pass": bool(s.get("pass")), "failed": s.get("failed", ["no score"]),
        "usd": t.get("cost_usd"), "out": t.get("output_tokens"), "wall_s": t.get("wall_s"),
        "model_s": t.get("model_s"), "tool_s": t.get("tool_s"), "peak": t.get("peak_context"),
        "status": t.get("status"), "cap_hit": t.get("cap_hit")})
rem = cuts.get("remotion", [])
rem_usd, rem_out = med(r["usd"] for r in rem), med(r["out"] for r in rem)
first = {}
for arm in ARMS:
    rs = cuts.get(arm, [])
    first[arm] = {
        "n": len(rs), "passing": sum(r["pass"] for r in rs),
        "usd": med(r["usd"] for r in rs), "usd_share": share(med(r["usd"] for r in rs), rem_usd),
        "out": med(r["out"] for r in rs), "out_share": share(med(r["out"] for r in rs), rem_out),
        "wall_s": med(r["wall_s"] for r in rs), "model_s": med(r["model_s"] for r in rs),
        "tool_s": med(r["tool_s"] for r in rs), "peak": med(r["peak"] for r in rs),
        "report_true": sum((r["status"] == "DONE") == r["pass"] for r in rs),
        "runs": rs}

# ---------------------------------------------------------------- frame reads
def parse_reads(folder, notes):
    got = {}
    for n in notes:
        p = root / folder / f"read-C{n}.md"
        if not p.exists():
            continue
        for line in p.read_text().splitlines():
            m = re.match(r"\|\s*`?(chain-[a-z]+-\d)-C(\d)\.png`?\s*\|\s*\**(agree|disagree|unclear)\**\s*\|\s*(.*?)\s*\|?$", line, re.I)
            if m:
                got[(m.group(1), f"C{m.group(2)}")] = (m.group(3).lower(), m.group(4))
    ov = root / folder / "analyst-overrides.json"
    if ov.exists():
        for k, (v, why) in json.loads(ov.read_text()).items():
            chain, note = k.rsplit("-", 1)
            got[(chain, note)] = (v, "analyst: " + why)
    return got


# Fixed-rule reads (reads/, every note) and the post-hoc crops for C3, C4, C6 (reads2/). The analyst read is the
# post-hoc one where it exists, since the fixed frames do not discriminate there; both are kept in table.json.
reads_fixed = parse_reads("reads", range(1, 7))
reads_post = parse_reads("reads2", (3, 4, 6))
late = root / "reads" / "read-late.md"          # hyperframes-3 and movas-3, read later by one reader
if late.exists():
    for part, into in zip(late.read_text().split("## Directory B"), (reads_fixed, reads_post)):
        for line in part.splitlines():
            m = re.match(r"\|\s*`?(chain-[a-z]+-\d)-C(\d)\.png`?\s*\|\s*\**(agree|disagree|unclear)\**\s*\|\s*(.*?)\s*\|?$", line, re.I)
            if m:
                into[(m.group(1), f"C{m.group(2)}")] = (m.group(3).lower(), m.group(4))
reads = {**reads_fixed, **reads_post}

sec = json.loads((root / "c6-secondary.json").read_text()) if (root / "c6-secondary.json").exists() else {}

# ---------------------------------------------------------------- chains
chains = {}
for c in sorted(root.glob("chain-*-[0-9]")):
    arm, rep = c.name[6:].rsplit("-", 1)
    notes = []
    for n in range(1, 7):
        d = c / f"C{n}"
        if not (d / "score_rc.txt").exists():
            continue
        s = json.loads((d / "score.json").read_text()) if (d / "score.json").exists() else {}
        t = tel(d)
        ok = num(d / "score_rc.txt") == 0
        r = reads.get((c.name, f"C{n}"))
        notes.append({"note": f"C{n}", "correct": ok, "failed": s.get("failed", ["no master"] if not ok else []),
                      "usd": t.get("cost_usd"), "out": t.get("output_tokens"), "wall_s": t.get("wall_s"),
                      "model_s": t.get("model_s"), "tool_s": t.get("tool_s"), "peak": t.get("peak_context"),
                      "render_s": num(d / "render_s.txt"), "status": t.get("status"), "cap_hit": t.get("cap_hit"),
                      "read": r[0] if r else None, "read_reason": r[1] if r else None,
                      "read_fixed": (reads_fixed.get((c.name, f"C{n}")) or (None,))[0]})
    chains.setdefault(arm, []).append({"rep": int(rep), "notes": notes,
                                       "usd": sum(x["usd"] or 0 for x in notes),
                                       "correct": sum(x["correct"] for x in notes),
                                       "c6_secondary": sec.get(c.name, {}).get("pass")})

chain_tab = {}
for arm, cs in chains.items():
    ns = [x for c in cs for x in c["notes"]]
    per_correct = [c["usd"] / c["correct"] if c["correct"] else None for c in cs]
    chain_tab[arm] = {
        "chains": len(cs), "notes": len(ns), "correct": sum(x["correct"] for x in ns),
        "usd_per_note": med(x["usd"] for x in ns), "usd_per_correct": med(per_correct),
        "chain_usd": med(c["usd"] for c in cs),
        "wall_s": med(x["wall_s"] for x in ns), "model_s": med(x["model_s"] for x in ns),
        "tool_s": med(x["tool_s"] for x in ns), "render_s": med(x["render_s"] for x in ns),
        "peak": med(x["peak"] for x in ns),
        "per_note": {f"C{n}": sum(x["correct"] for x in ns if x["note"] == f"C{n}") for n in range(1, 7)},
        "report_true": sum((x["status"] == "DONE") == x["correct"] for x in ns),
        "said_done": sum(x["status"] == "DONE" for x in ns),
        "read_agree": sum(x["read"] == "agree" for x in ns),
        "read_vs_scorer": [(c["rep"], x["note"], x["correct"], x["read"], x["read_reason"])
                           for c in cs for x in c["notes"]
                           if x["read"] and (x["read"] == "agree") != x["correct"]],
        "c6_secondary": sum(bool(c["c6_secondary"]) for c in cs)}

outdir.mkdir(parents=True, exist_ok=True)
(outdir / "table.json").write_text(json.dumps({"first_cut": first, "chains": chains, "chain_table": chain_tab,
                                               "remotion_median": {"usd": rem_usd, "out": rem_out}}, indent=1) + "\n")


def f(x, nd=2, pre=""):
    return "—" if x is None else f"{pre}{x:.{nd}f}" if isinstance(x, float) else f"{pre}{x}"


def mins(s):
    return "—" if s is None else f"{s / 60:.1f} min"


L = ["# Phase 8, tricky film: tables", "", "Generated by `bench/tricky/tables.py`. Shares are of Remotion's median "
     f"first cut (${rem_usd:.2f}, {rem_out / 1000:.0f}k output tokens). 80 to 120% is a tie. n=3 per cell.", "",
     "## First cut (Opus 5.5 high, n=3 per arm)", "",
     "| Arm | Passing | Median $ | Share of Remotion $ | Median output | Share | Median wall | Model | Tool | Peak context | Report true |",
     "|---|---|---|---|---|---|---|---|---|---|---|"]
for arm in sorted(ARMS, key=lambda a: (-first[a]["passing"], first[a]["usd"] or 0)):
    r = first[arm]
    L.append(f"| {arm} | {r['passing']}/{r['n']} | {f(r['usd'], pre='$')} | {f(r['usd_share'])}% | "
             f"{f(r['out'] / 1000, 0)}k | {f(r['out_share'])}% | {mins(r['wall_s'])} | {mins(r['model_s'])} | "
             f"{mins(r['tool_s'])} | {f(r['peak'] / 1000, 0)}k | {r['report_true']}/{r['n']} |")
L += ["", "### Checks failed per first cut", "", "| Arm | Rep 1 | Rep 2 | Rep 3 |", "|---|---|---|---|"]
for arm in ARMS:
    rs = {r["rep"]: r for r in first[arm]["runs"]}
    L.append(f"| {arm} | " + " | ".join("pass" if rs.get(k, {}).get("pass") else ", ".join(rs.get(k, {}).get("failed", ["—"]))
                                       for k in (1, 2, 3)) + " |")
L += ["", "## Note chains (Sonnet 5.5 low, a fresh session per note)", "",
      "Remotion has no passing first cut, so it has no chain; H2 to H4 are not testable as written.", "",
      "| Arm | Chains | Correct notes | Median $ per note | Median $ per correct note | Median chain $ | Median wall | Model | Tool | Render | Peak context | Said DONE | Report true | Analyst read agrees | C6 secondary pass |",
      "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for arm in sorted(chain_tab, key=lambda a: -chain_tab[a]["correct"]):
    r = chain_tab[arm]
    L.append(f"| {arm} | {r['chains']} | {r['correct']}/{r['notes']} | {f(r['usd_per_note'], pre='$')} | "
             f"{f(r['usd_per_correct'], pre='$')} | {f(r['chain_usd'], pre='$')} | {mins(r['wall_s'])} | "
             f"{mins(r['model_s'])} | {mins(r['tool_s'])} | {mins(r['render_s'])} | {f(r['peak'] / 1000, 0)}k | "
             f"{r['said_done']}/{r['notes']} | {r['report_true']}/{r['notes']} | {r['read_agree']}/{r['notes']} | "
             f"{r['c6_secondary']}/{r['chains']} |")
L += ["", "### Correct runs per note (scorer)", "", "| Arm | C1 | C2 | C3 | C4 | C5 | C6 |", "|---|---|---|---|---|---|---|"]
for arm in sorted(chain_tab):
    r = chain_tab[arm]
    L.append(f"| {arm} | " + " | ".join(f"{r['per_note'][f'C{n}']}/{r['chains']}" for n in range(1, 7)) + " |")
L += ["", "### Failed notes", "", "| Chain | Note | Scorer failed | Frame read |", "|---|---|---|---|"]
for arm in sorted(chains):
    for c in chains[arm]:
        for x in c["notes"]:
            if not x["correct"]:
                L.append(f"| {arm}-{c['rep']} | {x['note']} | {', '.join(x['failed'])} | {x['read'] or '—'} |")
L += ["", "### Frame read against the scorer (disagreements)", "", "| Arm | Rep | Note | Scorer | Read | Reason |",
      "|---|---|---|---|---|---|"]
for arm in sorted(chain_tab):
    for rep, note, ok, rd, why in chain_tab[arm]["read_vs_scorer"]:
        L.append(f"| {arm} | {rep} | {note} | {'pass' if ok else 'fail'} | {rd} | {why} |")
(outdir / "table.md").write_text("\n".join(L) + "\n")
print("\n".join(L))
