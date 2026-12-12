"""Kenoloto pattern back-test, reproducible from the CSV files in ../data.

Every method picks 7 numbers before each generator-era draw, using only the
draws before it, starting from the 101st generator draw (no. 13567). Each pick
is scored against the 20 numbers drawn and paid with the pick-7 prize table.

Run:  python analysis/backtest.py            (real draws + 2,000 fair histories)
      python analysis/backtest.py --sims 0   (real draws only)

Outputs (in ../results):
  backtest_summary.json   per-method totals and next-draw picks
  backtest_per_draw.csv   every method's pick, matches and payout for every draw
  fair_histories.json     the same methods replayed on simulated fair draws
"""
import argparse, csv, json, os
import numpy as np
from numba import njit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = 100          # first scored draw is the 101st generator draw
N_METHODS = 14
METHODS = ["Hot, last 30 draws", "Hot, last 100 draws", "Hot, all generator draws",
           "Cold, last 100 draws", "Overdue (longest absent)", "Repeat from last draw",
           "Recency-weighted hot", "Neighbours of last draw", "Follow-on (Markov)",
           "Strongest pairs", "Same time of day", "Balanced spread", "Old machine bias",
           "Random pick (baseline)"]
PAY7 = np.array([1, 0, 0, 0, 2, 4, 15, 500], dtype=np.int64)   # payout by matches, x stake
DECAY = 0.5 ** (1 / 50)


def load(path):
    with open(path) as f:
        rows = list(csv.reader(f))[1:]
    draw_no = np.array([int(r[0]) for r in rows])
    dates = [r[1] for r in rows]
    nums = np.array([[int(x) for x in r[2:22]] for r in rows], dtype=np.int64)
    return draw_no, dates, nums


def slots_from_dates(dates):
    """Draw slot within the day (0 morning, 1 afternoon, 2 evening) by order."""
    out, cur, i = [], None, 0
    for d in dates:
        if d != cur:
            cur, i = d, 0
        out.append(i)
        i += 1
    return np.array(out, dtype=np.int64)


@njit(cache=True)
def top7(score):
    # highest score first, ties broken by the lower number (same as the page)
    pick = np.zeros(7, dtype=np.int64)
    used = np.zeros(61, dtype=np.bool_)
    for k in range(7):
        best, bv = -1, -1e300
        for n in range(1, 61):
            if not used[n] and score[n] > bv:
                bv, best = score[n], n
        pick[k] = best
        used[best] = True
    return pick


@njit(cache=True)
def window(nums, t, w):
    s = np.zeros(61)
    for i in range(max(0, t - w), t):
        for j in range(20):
            s[nums[i, j]] += 1
    return s


@njit(cache=True)
def lcg(seed):
    seed = (seed * 1664525 + 1013904223) % 4294967296
    return seed, seed / 4294967296.0


@njit(cache=True)
def run(nums, slots, next_slot, mech_f, seed, start):
    """Replay all methods over one history. Returns per-draw picks and the next-draw picks."""
    T = nums.shape[0]
    picks = np.zeros((T, N_METHODS, 7), dtype=np.int64)
    nxt = np.zeros((N_METHODS, 7), dtype=np.int64)
    freq = np.zeros(61); decay = np.zeros(61); last_seen = -np.ones(61)
    pair = np.zeros((61, 61)); trans = np.zeros((61, 61)); slot_f = np.zeros((3, 61))
    mech_pick = top7(mech_f)
    for t in range(T + 1):
        if t >= start:
            tgt_slot = slots[t] if t < T else next_slot
            out = np.zeros((N_METHODS, 7), dtype=np.int64)
            out[0] = top7(window(nums, t, 30))
            out[1] = top7(window(nums, t, 100))
            out[2] = top7(freq)
            out[3] = top7(-window(nums, t, 100))
            od = np.empty(61); od[0] = -1e9
            for n in range(1, 61):
                od[n] = t - last_seen[n]
            out[4] = top7(od)
            s = window(nums, t, 30)
            for j in range(20):
                s[nums[t - 1, j]] += 1000
            out[5] = top7(s)
            out[6] = top7(decay)
            last = np.zeros(61, dtype=np.bool_)
            for j in range(20):
                last[nums[t - 1, j]] = True
            s = np.zeros(61)
            for n in range(1, 61):
                if last[n]:
                    if n > 1 and not last[n - 1]:
                        s[n - 1] += 1
                    if n < 60 and not last[n + 1]:
                        s[n + 1] += 1
            f100 = window(nums, t, 100)
            for n in range(1, 61):
                s[n] = s[n] * 1000 + f100[n]
            out[7] = top7(s)
            s = np.zeros(61)
            for j in range(20):
                p = nums[t - 1, j]
                for n in range(1, 61):
                    s[n] += trans[p, n]
            out[8] = top7(s)
            ba, bb, bv = 0, 1, -1.0
            for a in range(1, 61):
                for b in range(a + 1, 61):
                    if pair[a, b] > bv:
                        bv, ba, bb = pair[a, b], a, b
            pk = np.zeros(7, dtype=np.int64); pk[0] = ba; pk[1] = bb
            for k in range(2, 7):
                bn, bs = 0, -1.0
                for n in range(1, 61):
                    inp = False
                    for q in range(k):
                        if pk[q] == n:
                            inp = True
                    if inp:
                        continue
                    sc = 0.0
                    for q in range(k):
                        sc += pair[pk[q], n]
                    if sc > bs:
                        bs, bn = sc, n
                pk[k] = bn
            out[9] = pk
            out[10] = top7(slot_f[tgt_slot % 3])
            pk = np.zeros(7, dtype=np.int64); used = np.zeros(61, dtype=np.bool_)
            for band in range(6):
                bn, bvv = -1, -1e300
                for n in range(band * 10 + 1, band * 10 + 11):
                    if f100[n] > bvv:
                        bvv, bn = f100[n], n
                pk[band] = bn; used[bn] = True
            bn, bvv = -1, -1e300
            for n in range(1, 61):
                if not used[n] and f100[n] > bvv:
                    bvv, bn = f100[n], n
            pk[6] = bn
            out[11] = pk
            out[12] = mech_pick
            pk = np.zeros(7, dtype=np.int64); k = 0
            while k < 7:
                seed, r = lcg(seed)
                n = 1 + int(r * 60)
                dup = False
                for q in range(k):
                    if pk[q] == n:
                        dup = True
                if not dup:
                    pk[k] = n; k += 1
            out[13] = pk
            if t < T:
                picks[t] = out
            else:
                nxt[:] = out
        if t == T:
            break
        # add draw t to the history
        for n in range(1, 61):
            decay[n] *= 0.9862327044933592  # 0.5 ** (1/50)
        for j in range(20):
            a = nums[t, j]
            freq[a] += 1; decay[a] += 1; last_seen[a] = t; slot_f[slots[t] % 3, a] += 1
            for q in range(20):
                b = nums[t, q]
                if a != b:
                    pair[a, b] += 1
            if t > 0:
                for q in range(20):
                    trans[nums[t - 1, q], a] += 1
    return picks, nxt


@njit(cache=True)
def score(nums, picks, start):
    T = nums.shape[0]
    hits = np.zeros((T, N_METHODS), dtype=np.int64)
    for t in range(start, T):
        m = np.zeros(61, dtype=np.bool_)
        for j in range(20):
            m[nums[t, j]] = True
        for k in range(N_METHODS):
            h = 0
            for q in range(7):
                if m[picks[t, k, q]]:
                    h += 1
            hits[t, k] = h
    return hits


@njit(cache=True)
def fair_draws(T, seed):
    np.random.seed(seed)
    out = np.zeros((T, 20), dtype=np.int64)
    for t in range(T):
        out[t] = np.sort(np.random.choice(np.arange(1, 61), 20, replace=False))
    return out


def summarise(hits, start):
    h = hits[start:]
    res = []
    for k in range(N_METHODS):
        dist = np.bincount(h[:, k], minlength=8)
        res.append(dict(tests=int(len(h)), avgHits=float(h[:, k].mean()),
                        dist=dist.tolist(), anyWin=int(dist[0] + dist[4:].sum()),
                        refund=int(dist[0]), profit=int(dist[4:].sum()), big=int(dist[6:].sum()),
                        returnPct=float(PAY7[h[:, k]].mean() * 100)))
    return res


def history_stats(nums):
    """Max number frequency and max pair count over a history (for the 'hot number' check)."""
    f = np.zeros(61, dtype=np.int64)
    pr = np.zeros((61, 61), dtype=np.int64)
    for row in nums:
        f[row] += 1
        pr[np.ix_(row, row)] += 1
    np.fill_diagonal(pr, 0)
    return int(f[1:].max()), int(f[1:].min()), int(pr.max())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sims", type=int, default=2000)
    args = ap.parse_args()
    _, mdates, mech = load(os.path.join(ROOT, "data", "draws_mechanical.csv"))
    gno, gdates, gen = load(os.path.join(ROOT, "data", "draws_generator.csv"))
    mech_f = np.zeros(61)
    for row in mech:
        mech_f[row] += 1
    slots = slots_from_dates(gdates)
    next_slot = (slots[-1] + 1) % 3
    picks, nxt = run(gen, slots, next_slot, mech_f, 42, START)
    hits = score(gen, picks, START)
    summ = summarise(hits, START)
    os.makedirs(os.path.join(ROOT, "results"), exist_ok=True)
    out = []
    for k, name in enumerate(METHODS):
        out.append(dict(name=name, **summ[k], next=sorted(int(x) for x in nxt[k])))
    hs = history_stats(gen)
    json.dump(dict(firstScoredDraw=int(gno[START]), lastDraw=int(gno[-1]), nextSlot=int(next_slot),
                   methods=out, realHistory=dict(maxFreq=hs[0], minFreq=hs[1], maxPair=hs[2])),
              open(os.path.join(ROOT, "results", "backtest_summary.json"), "w"), indent=1)
    with open(os.path.join(ROOT, "results", "backtest_per_draw.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["draw", "method", "pick", "matches", "payout_x_stake"])
        for t in range(START, len(gen)):
            for k, name in enumerate(METHODS):
                w.writerow([int(gno[t]), name, " ".join(str(x) for x in sorted(picks[t, k])),
                            int(hits[t, k]), int(PAY7[hits[t, k]])])
    print("real history done")
    for r in out:
        print(f"{r['name']:28s} avg {r['avgHits']:.3f} any {r['anyWin']} big {r['big']} ret {r['returnPct']:.1f}  next {r['next']}")
    if args.sims:
        T = len(gen)
        sims = []
        for s in range(args.sims):
            fd = fair_draws(T, 1000 + s)
            p, _ = run(fd, slots, next_slot, mech_f, 7 + s, START)
            h = score(fd, p, START)
            sm = summarise(h, START)
            mx, mn, mp = history_stats(fd)
            sims.append(dict(any=[m["anyWin"] for m in sm], refund=[m["refund"] for m in sm], big=[m["big"] for m in sm],
                             avg=[round(m["avgHits"], 4) for m in sm],
                             ret=[round(m["returnPct"], 2) for m in sm], maxFreq=mx, minFreq=mn, maxPair=mp))
            if s % 200 == 0:
                print("sim", s)
        json.dump(dict(n=args.sims, seeds="fair draws seed 1000+i, baseline LCG seed 7+i", sims=sims),
                  open(os.path.join(ROOT, "results", "fair_histories.json"), "w"))
        print("fair histories done")


if __name__ == "__main__":
    main()
