"""Draw integrity statistics for every era and session filter shown on the page.

Run: python analysis/integrity.py  ->  results/integrity.json
"""
import csv, json, os
from collections import Counter, defaultdict
from math import comb, sqrt
import numpy as np
from scipy.stats import chi2

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RNG_START = "2025-01-21"


def load():
    rows = []
    for name in ("draws_mechanical.csv", "draws_generator.csv"):
        with open(os.path.join(ROOT, "data", name)) as f:
            for r in list(csv.reader(f))[1:]:
                rows.append((int(r[0]), r[1], sorted(int(x) for x in r[2:22])))
    return rows


def session_labels(rows):
    """Session by order within the day, only for days that had exactly three draws."""
    by_day = defaultdict(list)
    for r in rows:
        by_day[r[1]].append(r[0])
    lab = {}
    for day, ids in by_day.items():
        ids.sort()
        for i, d in enumerate(ids):
            lab[d] = ["morning", "afternoon", "evening"][i] if len(ids) == 3 else None
    return lab, by_day


def stats(sel):
    n = len(sel)
    f = np.zeros(61)
    for _, _, x in sel:
        f[x] += 1
    E = n / 3
    chi = float(((f[1:] - E) ** 2 / E).sum() * 1.5 * 59 / 60)
    dev = [round(float(v), 2) for v in (f[1:] - E) / E * 100]
    ov = np.array([len(set(a[2]) & set(b[2])) for a, b in zip(sel, sel[1:])])
    sums = np.array([sum(x) for _, _, x in sel], float)
    r = float(np.corrcoef(sums[:-1], sums[1:])[0, 1])
    low = np.array([sum(1 for v in x if v <= 30) for _, _, x in sel], float)
    odd = np.array([sum(1 for v in x if v % 2) for _, _, x in sel], float)
    # theory for overlap: hypergeometric 20 of 60 vs 20 -> mean 20/3, var below
    ov_var = 20 * (1 / 3) * (2 / 3) * (40 / 59)
    def ci(m, sd, k):
        h = 1.96 * sd / sqrt(k)
        return [round(m - h, 3), round(m + h, 3)]
    return dict(n=n, first=sel[0][1], last=sel[-1][1], chi2=round(chi, 1), p=round(float(chi2.sf(chi, 59)), 4),
                maxDev=round(max(abs(v) for v in dev), 2), dev=dev,
                overlap=dict(mean=round(float(ov.mean()), 3), expected=round(20 / 3, 3),
                             ci=ci(float(ov.mean()), sqrt(ov_var), len(ov))),
                sumAuto=dict(r=round(r, 4), ci=[round(r - 1.96 / sqrt(n), 4), round(r + 1.96 / sqrt(n), 4)]),
                low=dict(mean=round(float(low.mean()), 3), expected=10.0, ci=ci(float(low.mean()), sqrt(20 * .5 * .5 * 40 / 59), n)),
                odd=dict(mean=round(float(odd.mean()), 3), expected=10.0, ci=ci(float(odd.mean()), sqrt(20 * .5 * .5 * 40 / 59), n)))


def main():
    rows = load()
    lab, by_day = session_labels(rows)
    ids = [r[0] for r in rows]
    missing = sorted(set(range(1, max(ids) + 1)) - set(ids))
    per_year = Counter(r[1][:4] for r in rows)
    day_counts = Counter(len(v) for v in by_day.values())
    eras = {"all": rows, "mechanical": [r for r in rows if r[1] < RNG_START],
            "generator": [r for r in rows if r[1] >= RNG_START]}
    out = dict(missing=missing, perYear=sorted(per_year.items()), drawsPerDay=dict(sorted(day_counts.items())),
               threeDrawDaysFrom=min(d for d, v in by_day.items() if len(v) == 3), filters={})
    for era, sel in eras.items():
        for ses in ("all", "morning", "afternoon", "evening"):
            s = sel if ses == "all" else [r for r in sel if lab[r[0]] == ses]
            if len(s) > 50:
                out["filters"][f"{era}|{ses}"] = stats(s)
    json.dump(out, open(os.path.join(ROOT, "results", "integrity.json"), "w"), indent=1)
    for k, v in out["filters"].items():
        print(f"{k:22s} n={v['n']:6d} chi2={v['chi2']:6.1f} p={v['p']:.4f} overlap={v['overlap']['mean']} r={v['sumAuto']['r']}")
    print("missing", missing, "per day", out["drawsPerDay"], "3/day from", out["threeDrawDaysFrom"])


if __name__ == "__main__":
    main()
