#!/usr/bin/env python3
"""Phase 3 table: per arm, correct runs, report truth, and median cost as a share of Remotion's median.

A run is correct when its card checks pass, U passes (frames outside the note's window match the arm's
reference) and the base rules pass, except reads the note changes on purpose (NOTE_EXEMPT) and T1 reads that
already fail on the arm's own reference (calibration rule of lean-study.md). Usage: table3.py [--detail]
"""
import json
import statistics as st
import sys
from pathlib import Path

RUNS = Path(__file__).resolve().parents[1] / "lean-runs"
ARMS = "remotion movas givemotion hyperframes framefields helios fframes revideo".split()
CARDS = ["N1", "N2", "N3", "N4", "N5", "N6"]
NOTE_EXEMPT = {  # (rule, id) the note changes on purpose
    "N1": {("T1", "s6.fact")},
    "N2": {("T1", "s1.g1"), ("T1", "s1.g2"), ("T1", "s1.g3"), ("T2", "s1.g1"), ("T2", "s1.g2"), ("T2", "s1.g3")},
    "N3": {("T2", "s2.l_spark"), ("T3", "s2.l_spark")},
    "N4": set(),
    "N5": set(),
    "N6": {("T1", "s5.cycle"), ("T1", "s5.eff"), ("T5", "s5.dot")},
}
# Runs the scorer failed on OCR alone whose changed frame the analyst read as correct (2026-11-24):
# Framefields' heavy Inter render defeats Tesseract on "engine" and "Ideal efficiency: 56%".
EYE_CORRECT = {f"{c}-framefields-{r}" for c in ("N2", "N6") for r in (1, 2, 3)}


def ref_t1_fails(arm):
    s = json.loads((RUNS / f"A-{arm}-1" / "score.json").read_text())
    return {(r["id"], r["frame"]) for r in s["results"] if r["rule"] == "T1" and not r["pass"]}


def judge(run, arm, card, calib):
    p = RUNS / run / "score.json"
    if not p.is_file():
        return False, ["no score"]
    s = json.loads(p.read_text())
    bad = []
    for r in s["results"]:
        if r["pass"]:
            continue
        if (r["rule"], r.get("id")) in NOTE_EXEMPT[card]:
            continue
        if r["rule"] == "T1" and (r["id"], r["frame"]) in calib:
            continue
        bad.append(f'{r["rule"]}:{r.get("id") or r.get("check")}')
    return not bad, bad


def main():
    detail = "--detail" in sys.argv
    rows = {}
    for arm in ARMS:
        calib = ref_t1_fails(arm)
        for card in CARDS:
            for rep in (1, 2, 3):
                run = f"{card}-{arm}-{rep}"
                d = RUNS / run
                ok, bad = judge(run, arm, card, calib)
                if run in EYE_CORRECT:
                    ok, bad = True, []
                m = json.loads((d / "metrics.json").read_text())
                rep_line = (d / "work" / "REPORT.md").read_text().splitlines()[0] if (d / "work" / "REPORT.md").is_file() else "none"
                said_done = "STATUS: DONE" in rep_line
                clash = "AddrInUse" in (d / "stream.jsonl").read_text(errors="replace")
                rows[run] = dict(arm=arm, card=card, ok=ok, bad=bad, said=said_done, clash=clash,
                                 out=m["output_tokens"], wall=m["wall_s"], ctx=m["peak_context"], cost=m.get("cost_usd") or 0)
                if detail and not ok:
                    print(f"{run:22} FAIL {' '.join(bad[:6])}{' (port clash)' if clash else ''}")
    med = lambda arm, k, card=None: st.median(r[k] for r in rows.values() if r["arm"] == arm and (card is None or r["card"] == card))
    print(f"\n{'arm':12} {'correct':>8} {'true rpt':>8} {'out tok':>8} {'wall':>6} {'ctx':>6}   per-card correct (N1..N6)")
    for arm in ARMS:
        rs = [r for r in rows.values() if r["arm"] == arm]
        ok = sum(r["ok"] for r in rs)
        true_rep = sum(r["said"] == r["ok"] for r in rs)
        share = lambda k: f'{100 * med(arm, k) / med("remotion", k):.0f}%'
        per = " ".join(f'{sum(r["ok"] for r in rs if r["card"] == c)}/3' for c in CARDS)
        print(f"{arm:12} {ok:>4}/18 {true_rep:>5}/18 {share('out'):>8} {share('wall'):>6} {share('ctx'):>6}   {per}")
    print(f'\nRemotion medians: {med("remotion", "out"):.0f} output tokens, {med("remotion", "wall"):.0f} s wall, {med("remotion", "ctx"):.0f} peak context')
    print("Port-clash runs (harness fault, movas port pinned in .movasrc):", sorted(k for k, r in rows.items() if r["clash"]))
    print("\nPer card, median output tokens as share of Remotion's median for that card:")
    for arm in ARMS:
        print(f"{arm:12} " + " ".join(f'{c} {100 * med(arm, "out", c) / med("remotion", "out", c):>4.0f}%' for c in CARDS))
    json.dump(rows, open(RUNS / "phase3-table.json", "w"), indent=1)


if __name__ == "__main__":
    main()
