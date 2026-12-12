"""Build index.html from src/template.html and the files in results/.

Run after analysis/backtest.py and analysis/integrity.py:
    python src/build.py
"""
import json, os
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
R = lambda name: json.load(open(os.path.join(ROOT, "results", name)))

DESC = {
 "Hot, last 30 draws": "The 7 numbers drawn most often in the last 30 draws.",
 "Hot, last 100 draws": "The 7 numbers drawn most often in the last 100 draws.",
 "Hot, all generator draws": "The 7 numbers drawn most often since the generator started in January 2025.",
 "Cold, last 100 draws": "The 7 numbers drawn least often in the last 100 draws.",
 "Overdue (longest absent)": "The 7 numbers that have gone longest without appearing.",
 "Repeat from last draw": "7 numbers from the latest draw, favouring those also frequent recently.",
 "Recency-weighted hot": "Every appearance counts, but its weight halves every 50 draws, so recent draws matter most.",
 "Neighbours of last draw": "Numbers right next to the latest draw's numbers (one above or below), ranked by recent frequency.",
 "Follow-on (Markov)": "Numbers that have most often appeared in the draw right after the latest draw's numbers.",
 "Strongest pairs": "Starts from the two numbers drawn together most often, then adds the numbers that pair best with them.",
 "Same time of day": "The most frequent numbers in earlier draws at the same time of day as the next draw.",
 "Balanced spread": "The most frequent number from each block of ten (1–10, 11–20 and so on), plus the next most frequent.",
 "Old machine bias": "The 7 numbers the old ball machine drew most often, 1995–2025.",
 "Random pick (baseline)": "Seven numbers chosen at random. A method with a real edge should clearly beat this.",
}


def main():
    D = R("page_stats.json"); B = R("backtest_summary.json"); S = R("fair_histories.json"); I = R("integrity.json")
    sims = S["sims"]; n = len(sims); M = B["methods"]
    A = {k: np.array([s[k] for s in sims]) for k in ("any", "refund", "big", "ret")}
    A["profit"] = A["any"] - A["refund"]
    lab_m = []
    for i, m in enumerate(M):
        q = lambda a: [float(x) for x in np.percentile(a[:, i], [5, 95])]
        lab_m.append(dict(any=q(A["any"]), refund=q(A["refund"]), profit=q(A["profit"]), big=q(A["big"]), ret=q(A["ret"]),
                          fracAny=float((A["any"][:, i] >= m["anyWin"]).mean()), fracBig=float((A["big"][:, i] >= m["big"]).mean())))
    lead = A["any"].max(1); lead_big = A["big"].max(1)
    real_lead = max(m["anyWin"] for m in M); real_lead_name = max(M, key=lambda m: m["anyWin"])["name"]
    real_big = max(m["big"] for m in M)
    binw = 5; lo = int(lead.min() // binw * binw); hi = int(lead.max() // binw * binw)
    hist = [[b, int(((lead >= b) & (lead < b + binw)).sum())] for b in range(lo, hi + binw, binw)]
    mp = np.array([s["maxPair"] for s in sims])
    LAB = dict(n=n, methods=lab_m, realLeadAny=real_lead, realLeadName=real_lead_name, leadAnyFrac=float((lead >= real_lead).mean()),
               realLeadBig=real_big, leadBigFrac=float((lead_big >= real_big).mean()), leadAnyHist=hist, leadBin=binw,
               realMaxPair=B["realHistory"]["maxPair"], pairFrac=float((mp >= B["realHistory"]["maxPair"]).mean()))
    f = lambda x: f"{x * 100:.0f}%"
    NOTE = {
     "Follow-on (Markov)": f"It won something {M[8]['anyWin']} times, above its own fair range; only {f(lab_m[8]['fracAny'])} of fair histories match that for this method alone. But it was picked as the leader after comparing 14 methods, and the best of 14 reaches {real_lead} in {f(LAB['leadAnyFrac'])} of fair histories. Its return is still below the nominal 58.2%.",
     "Strongest pairs": f"Its {M[9]['big']} big wins are above its fair range ({f(lab_m[9]['fracBig'])} of fair histories for this method alone). The best of 14 methods reaches {real_big} big wins in {f(LAB['leadBigFrac'])} of fair histories. One 7-of-7 win added {500 / M[9]['tests'] * 100:.1f} points to its {M[9]['returnPct']:.1f}% return.",
     "Overdue (longest absent)": f"Its higher return comes from a single 7-of-7 win, which added {500 / M[4]['tests'] * 100:.1f} points. About 0.4 such wins are expected in {M[4]['tests']:,} tickets.",
     "Hot, last 100 draws": f"Its {M[1]['big']} big wins are slightly above its fair range, the kind of result 1 or 2 of these 42 comparisons should show by chance.",
     "Neighbours of last draw": "It got its stake back more often than its fair range, which pays nothing extra: a refund is not a win.",
     "Old machine bias": "It did worse than its fair range. The old machine's small bias does not carry over to the generator.",
     "Random pick (baseline)": "This is luck alone, and it performs in the same range as the pattern methods.",
    }
    for m in M:
        m["desc"] = DESC[m["name"]]; m["note"] = NOTE.get(m["name"], "")
    t = open(os.path.join(ROOT, "src", "template.html")).read()
    j = lambda o: json.dumps(o, separators=(",", ":"))
    for k, v in {"__D__": j(D), "__BT__": j(B), "__LAB__": j(LAB), "__INT__": j(I), "__N_RAW__": str(D["n"]),
                 "__N__": f"{D['n']:,}", "__CRIT__": str(D["crit95"])}.items():
        t = t.replace(k, v)
    assert "__" not in t.replace("__proto__", ""), "unfilled placeholder"
    open(os.path.join(ROOT, "index.html"), "w").write(t)
    print("index.html built", len(t), "bytes; leader frac", LAB["leadAnyFrac"], "big frac", LAB["leadBigFrac"])


if __name__ == "__main__":
    main()
