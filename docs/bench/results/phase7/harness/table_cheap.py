#!/usr/bin/env python3
"""Cheap-notes table (docs/bench/cheap-notes-prereg.md). Correctness exactly as table3.py: card checks, U and base
rules, minus NOTE_EXEMPT and the arm's reference T1 calibration. Figures are shares of Remotion's median at the
same setting (Design A) or at Remotion's own cheapest 18/18 setting (Design B). Within 20% is a tie.

Writes lean-runs/cheap/table.json and prints the tables. Usage: table_cheap.py
"""
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from table3 import CARDS, NOTE_EXEMPT, ref_t1_fails  # noqa: E402

ROOT = Path(__file__).resolve().parents[1] / "lean-runs" / "cheap"
SETTINGS = ["sonnet-low", "haiku-medium", "haiku-low"]  # step-down order of Design B
ARMS = ["remotion", "movas"]
MOVAS_FAMS = ["do", "render", "check", "report", "film", "purity", "look", "brief"]
REMOTION_FAMS = ["tsc", "render", "lint"]


def judge(d, card, calib):
    p = d / "score.json"
    if not p.is_file():
        return False, ["no score"]
    bad = []
    for r in json.loads(p.read_text())["results"]:
        if r["pass"] or (r["rule"], r.get("id")) in NOTE_EXEMPT[card]:
            continue
        if r["rule"] == "T1" and (r["id"], r["frame"]) in calib:
            continue
        bad.append(f'{r["rule"]}:{r.get("id") or r.get("check")}')
    return not bad, bad


def load():
    rows = []
    calib = {a: ref_t1_fails(a) for a in ARMS}
    eye = json.loads((ROOT / "eye.json").read_text()) if (ROOT / "eye.json").is_file() else {}
    for s in SETTINGS:
        for a in ARMS:
            for c in CARDS:
                for rep in (1, 2, 3):
                    d = ROOT / s / f"{c}-{a}-{rep}"
                    if not (d / "telemetry.json").is_file():
                        continue
                    ok, bad = judge(d, c, calib[a])
                    key = f"{s}/{d.name}"
                    if key in eye:  # analyst's read of the changed span; overrides only with a reason
                        ok, bad = eye[key]["ok"], bad + [f'eye: {eye[key]["reason"]}']
                    t = json.loads((d / "telemetry.json").read_text())
                    rows.append({"setting": s, "arm": a, "card": c, "rep": rep, "ok": ok, "bad": bad, **t})
    return rows


def med(rows, k):
    v = [r[k] for r in rows if r.get(k) is not None]
    return st.median(v) if v else None


def share(x, ref):
    if x is None or not ref:
        return "n/a"
    p = 100 * x / ref
    return f"{p:.0f}%{' (tie)' if abs(p - 100) <= 20 else ''}"


def fam(rows, f, k):
    return st.median([r["families"].get(f, {}).get(k, 0) for r in rows]) if rows else 0


def main():
    rows = load()
    pick = lambda **kw: [r for r in rows if all(r[k] == v for k, v in kw.items())]
    keys = [("cost_usd", "dollars"), ("output_tokens", "output tokens"), ("wall_s", "wall"),
            ("model_s", "model time"), ("tool_s", "tool time"), ("peak_context", "peak context"),
            ("tool_calls", "tool calls")]
    out = {"settings": {}}
    print("Per setting: correct runs and medians, movas as share of Remotion at the same setting")
    for s in SETTINGS:
        rm, mv = pick(setting=s, arm="remotion"), pick(setting=s, arm="movas")
        if not rm and not mv:
            continue
        line = {"remotion_correct": sum(r["ok"] for r in rm), "remotion_n": len(rm),
                "movas_correct": sum(r["ok"] for r in mv), "movas_n": len(mv),
                "remotion_report_true": sum(r["said_done"] == r["ok"] for r in rm),
                "movas_report_true": sum(r["said_done"] == r["ok"] for r in mv)}
        print(f"\n## {s}: Remotion {line['remotion_correct']}/{len(rm)}, movas {line['movas_correct']}/{len(mv)} correct; "
              f"reports true {line['remotion_report_true']}/{len(rm)} and {line['movas_report_true']}/{len(mv)}")
        print(f"{'measure':14} {'Remotion median':>16} {'movas median':>13} {'movas share':>12}")
        for k, name in keys:
            a, b = med(rm, k), med(mv, k)
            line[k] = {"remotion": a, "movas": b}
            fa = lambda x: "n/a" if x is None else (f"${x:.3f}" if k == "cost_usd" else f"{x:,.0f}")
            print(f"{name:14} {fa(a):>16} {fa(b):>13} {share(b, a):>12}")
        print("per card, movas share of Remotion's median dollars / output tokens:")
        print("  " + "  ".join(f"{c} {share(med(pick(setting=s, arm='movas', card=c), 'cost_usd'), med(pick(setting=s, arm='remotion', card=c), 'cost_usd'))}"
                               f" / {share(med(pick(setting=s, arm='movas', card=c), 'output_tokens'), med(pick(setting=s, arm='remotion', card=c), 'output_tokens'))}"
                               for c in CARDS))
        print("per card correct (N1..N6): Remotion " + " ".join(f"{sum(r['ok'] for r in rm if r['card'] == c)}/3" for c in CARDS)
              + "; movas " + " ".join(f"{sum(r['ok'] for r in mv if r['card'] == c)}/3" for c in CARDS))
        print("where the time goes, median seconds (calls) per run:")
        print("  movas:    " + " ".join(f"{f} {fam(mv, f, 's'):.0f}s ({fam(mv, f, 'calls'):.0f})" for f in MOVAS_FAMS + ["files", "other"]))
        print("  Remotion: " + " ".join(f"{f} {fam(rm, f, 's'):.0f}s ({fam(rm, f, 'calls'):.0f})" for f in REMOTION_FAMS + ["files", "other"]))
        print(f"  fault calls, median (runs with any): movas {med(mv, 'fault_calls')} ({sum(r['fault_calls'] > 0 for r in mv)}), "
              f"Remotion {med(rm, 'fault_calls')} ({sum(r['fault_calls'] > 0 for r in rm)}); cap hits movas {sum(r['cap_hit'] for r in mv)}, Remotion {sum(r['cap_hit'] for r in rm)}")
        out["settings"][s] = line
    # Design B: per arm, walk down the settings in order; stop at the first below 18/18.
    print("\n## Design B: cheapest 18/18 setting per arm")
    cheapest = {}
    for a in ARMS:
        last = None
        for s in SETTINGS:
            rs = pick(setting=s, arm=a)
            if len(rs) < 18:
                break
            if sum(r["ok"] for r in rs) < 18:
                break
            last = s
        cheapest[a] = last
        print(f"{a:9} {last or 'none (fails at sonnet-low)'}")
    if all(cheapest.values()):
        rm, mv = pick(setting=cheapest["remotion"], arm="remotion"), pick(setting=cheapest["movas"], arm="movas")
        for k, name in keys[:3]:
            print(f"{name:14} movas at {cheapest['movas']} vs Remotion at {cheapest['remotion']}: {share(med(mv, k), med(rm, k))}")
    out["cheapest"] = cheapest
    out["runs"] = [{k: v for k, v in r.items() if k != "families"} | {"families": r["families"]} for r in rows]
    (ROOT / "table.json").write_text(json.dumps(out, indent=1))
    fails = [f'{r["setting"]}/{r["card"]}-{r["arm"]}-{r["rep"]}: {" ".join(r["bad"][:6])}' for r in rows if not r["ok"]]
    if fails:
        print("\nFailures:\n  " + "\n  ".join(fails))


if __name__ == "__main__":
    main()
