"""Exact cost of repeated play: the distribution of total payout after n tickets,
one ticket per draw, by convolving the single-ticket payout distribution n times.
Payouts are whole multiples of the stake, so the distribution is exact; totals
above CAP stakes are kept together in one overflow bin. Nominal: ignores the
EUR 500,000 per-category cap and any prize sharing.

Run: python analysis/cost.py  (prints a check table; the page runs the same
calculation in JavaScript)
"""
from math import comb
import numpy as np

TABLE = {10: {10: 25000, 9: 1000, 8: 50, 7: 8, 6: 2, 5: 1, 0: 2}, 9: {9: 5000, 8: 500, 7: 20, 6: 4, 5: 1, 0: 2},
         8: {8: 2000, 7: 50, 6: 5, 5: 2, 4: 1, 0: 2}, 7: {7: 500, 6: 15, 5: 4, 4: 2, 0: 1},
         6: {6: 250, 5: 10, 4: 2, 0: 1}, 5: {5: 50, 4: 3, 3: 1, 0: 1}, 4: {4: 20, 3: 2, 0: 1},
         3: {3: 10, 2: 1}, 2: {2: 5}}


def ticket(k):
    out = {}
    for h in range(k + 1):
        p = comb(20, h) * comb(40, k - h) / comb(60, k)
        v = TABLE[k].get(h, 0)
        out[v] = out.get(v, 0) + p
    return out


def distribution(k, n, cap=None):
    cap = cap or 4 * n + 10
    dist = np.zeros(cap + 2); dist[0] = 1.0
    t = ticket(k)
    for _ in range(n):
        new = np.zeros_like(dist)
        for v, p in t.items():
            if v == 0:
                new += dist * p
            elif v <= cap:
                new[v:cap + 1] += dist[:cap + 1 - v] * p
                new[cap + 1] += (dist[cap + 1 - v:cap + 1].sum() + dist[cap + 1]) * p
            else:
                new[cap + 1] += dist.sum() * p
        dist = new
    return dist, cap


def summary(k, n, price=1.0):
    dist, cap = distribution(k, n)
    cdf = np.cumsum(dist)
    def pct(q):
        i = int(np.searchsorted(cdf, q))
        return None if i > cap else (i - n) * price
    return dict(median=pct(.5), p5=pct(.05), p95=pct(.95),
                ahead=float(dist[n + 1:].sum()), even=float(dist[n]), behind=float(dist[:n].sum()))


if __name__ == "__main__":
    for k in (2, 4, 7, 10):
        for n in (10, 100, 365, 1095):
            s = summary(k, n)
            print(f"pick {k:2d} n={n:5d} median {s['median']:7.0f}  p5 {s['p5']}  p95 {s['p95']}  "
                  f"ahead {s['ahead']*100:5.1f}%  even {s['even']*100:4.1f}%  behind {s['behind']*100:5.1f}%")
