"""Is there anything between two particular men? One batter and one bowler, a batter and his partner, a bowler and the man at the other end.

    python scripts/heavy.py scripts/stat_machine_pairs.py T20 --out DIR

Matches are split in two at random, six times. In each half a pair is measured against what the same two men did WITHOUT each other in
that same half, so nothing is shared between the halves but the pair. If one half says nothing about the other, there is nothing there,
or less than `most`: the largest spread between pairs (one standard deviation) that the data would still allow, at 95%.
`planted` adds a made-up pair effect of a known size to the same balls and asks the test to find it.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from stat_machine import SEED, SPLITS, balls, code, factors, fit_tables

ENOUGH = 100                                        # balls each man needs without the other, in each half (and year)


def halves(base, r, i, j, group, both, coin, unit):
    """Per unit (a pair, or every pair one man is in), per half: rate less the first man's own rate without the other man, in the same
    group (a year, a type of bowling), and less the other's, when they are opponents."""
    cell = code(i, j, group)
    n_cell, first = cell.max() + 1, np.unique(cell, return_index=True)[1]
    gi, gj = code(i, group), code(j)
    k, m = unit[first], unit.max() + 1
    out = []
    for h in (0, 1):
        w = (coin == h).astype(np.float64)
        s, n = np.bincount(cell, r * w, n_cell), np.bincount(cell, w, n_cell)
        si, ni = np.bincount(gi, r * w), np.bincount(gi, w)
        sj, nj = np.bincount(gj, r * w), np.bincount(gj, w)
        a, c = gi[first], gj[first]
        with np.errstate(all='ignore'):
            u = (si[a] - s) / (ni[a] - n)
            d, ok, info = s / n - u, (n >= 1) & (ni[a] - n >= ENOUGH), 1 / (1 / n + 1 / (ni[a] - n))
            if both:                                # a quick scorer off an easy bowler: the two multiply
                v = (sj[c] - s) / (nj[c] - n)
                d = s / n - ((base + u) * (base + v) / base - base)
                ok &= nj[c] - n >= ENOUGH
        info = np.where(ok, np.nan_to_num(info), 0)
        t = np.bincount(k, info, m)
        out.append((np.bincount(k, np.where(ok, np.nan_to_num(d), 0) * info, m) / np.maximum(t, 1e-9), np.where(t >= 6, t, 0)))
    return out


def same_match(base, r, i, j, match, coin):
    """The hardest version: only against what each of the two did with everybody else in the SAME match, so the pitch, the series, the
    year and form are the same on both sides."""
    pair, im, jm, m = code(i, j), code(i, match), code(j, match), code(match)
    ijm = code(i, j, match)
    f = np.unique(ijm, return_index=True)[1]
    s, n = np.bincount(ijm, r), np.bincount(ijm)
    S = [(np.bincount(k, r)[k[f]], np.bincount(k)[k[f]]) for k in (im, jm, m)]
    (si, ni), (sj, nj), (sm, nm) = S
    with np.errstate(all='ignore'):
        e = (sm - si - sj + s) / (nm - ni - nj + n)
        u, v = (si - s) / (ni - n), (sj - s) / (nj - n)
        ok = (ni - n >= 6) & (nj - n >= 6) & (nm - ni - nj + n >= 60)
        d = np.where(ok, np.nan_to_num(s / n - u - v + e), 0)
        info = np.where(ok, 1 / (1 / n + 1 / (ni - n) + 1 / (nj - n)), 0)      # balls' worth, once the comparisons' own luck is counted
    info = np.nan_to_num(info)
    p, c, k = pair[f], coin[f], pair.max() + 1
    out = []
    for h in (0, 1):
        w = info * (c == h)
        t = np.bincount(p, w, k)
        out.append((np.bincount(p, d * w, k) / np.maximum(t, 1e-9), t))
    return out


def test(splits):
    """Mean product of the halves over many splits; pairs (or men) are the independent things. `swapped` is the same with every second
    half taken from another pair with as many balls: anything it finds comes from the sums, not the men."""
    tops, swap, w_, gap, n = 0, 0, 0, [], []
    for (d1, n1), (d2, n2) in splits:
        seen = np.flatnonzero((n1 > 0) & (n2 > 0))
        k = np.quantile(np.r_[n1[seen], n2[seen]], .8)
        w1, w2 = n1 / (n1 + k), n2 / (n2 + k)
        mean = (w1 @ d1 + w2 @ d2) / (w1.sum() + w2.sum())
        x1, x2, both = w1 * (d1 - mean), w2 * (d2 - mean), w1 * w2
        tops, w_ = tops + x1 * x2, w_ + both
        o, y = seen[np.lexsort((n2[seen], np.round(np.log2(n1[seen]) * 2)))], np.zeros(len(x2))
        y[o] = np.roll(x2[o], 1)
        swap = swap + x1 * y
        gap.append((both[seen] * (d1 - d2)[seen] ** 2).sum() / (both[seen] * (1 / n1[seen] + 1 / n2[seen])).sum())
        n.append(np.median(n1[seen] + n2[seen]))
    se = np.sqrt((tops ** 2).sum()) / w_.sum()
    tau2, noise = tops.sum() / w_.sum(), np.mean(gap)
    return dict(t=tau2 / se, swapped=swap.sum() / np.sqrt((swap ** 2).sum()), sd=np.sqrt(max(tau2, 0)), most=np.sqrt(max(tau2, 0) + 1.645 * se),
                half=noise / tau2 if tau2 > 0 else -1, units=int((w_ > 0).sum()), balls=float(np.mean(n)))


def run(group, out):
    b = balls(group)
    F = factors(b)
    idx = np.flatnonzero(b['faced'])
    t, match = b['type'][idx].astype(np.int32), b['match'][idx]
    rng = np.random.default_rng(SEED)
    year = b['year'][idx].astype(np.int32)
    coins = [rng.integers(0, 2, match.max() + 1)[match] for _ in range(SPLITS)]
    apart = []                                      # halves made of whole years, so a series is never on both sides
    for _ in range(SPLITS):
        o = rng.permutation(np.unique(year))
        apart.append(np.isin(year, o[::2]).astype(np.int64))
    bat, non, bowl, other = (b[k][idx] for k in ('bat', 'non', 'bowl', 'other'))
    zero = np.zeros(len(idx), np.int32)
    asked = [('one bowler', bat, bowl, zero, True, coins), ('one bowler, years apart', bat, bowl, zero, True, apart),
             ('one bowler, for his type, years apart', bat, bowl, t, True, apart), ('one bowler, same match', bat, bowl, None, True, apart),
             ('one partner, years apart', bat, non, year, False, apart), ('one other end, years apart', bowl, other, year, False, apart),
             ('any batter with this partner', bat, non, year, False, apart), ('any bowler with this other end', bowl, other, year, False, apart)]
    rows = []
    for what, y in (('runs', b['runs']), ('wkt', b['wkt'])):
        r = fit_tables(y.astype(np.float32), idx, F)
        base = float(y[idx].mean())

        def ask(name, r, i, j, g, both, cs):
            ok = j >= 0
            r, i, j = r[ok], i[ok], j[ok]
            unit = code(j) if name.startswith('any') else code(i, j)
            res = test([same_match(base, r, i, j, match[ok], c[ok]) if g is None else halves(base, r, i, j, g[ok], both, c[ok], unit) for c in cs])
            rows.append(dict(group=group, asked=name, what=what, base=base, **{k: round(float(v), 5) for k, v in res.items()}))
        for a in asked:
            if a[3] is not None or what == 'runs':  # he is out once a match: out to one man is not out to the rest, so wickets can't be compared this way
                ask(a[0], r, *a[1:])
        p = code(bat, bowl)                         # could it have found one? plant one and see
        size = .1 if what == 'runs' else .2
        fake = np.random.default_rng(1).normal(0, size * base, p.max() + 1)[p]
        ask(f'planted {size:.0%}, years apart', r + fake.astype(np.float32), bat, bowl, zero, True, apart)
    for x in rows:
        print(f"{x['group']:5}{x['asked']:38}{x['what']:5} t {x['t']:6.2f} (swapped {x['swapped']:5.2f})  sd {x['sd'] / x['base']:6.1%}  at most {x['most'] / x['base']:6.1%} of the usual rate   "
              f"{x['units']} units, {x['balls']:.0f} balls, half {x['half']:.0f}")
    (Path(out) / f'{group}_pairs.json').write_text(json.dumps(rows, indent=1))


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('group', choices=['TEST', 'ODI', 'T20'])
    a.add_argument('--out', required=True)
    o = a.parse_args()
    run(o.group, o.out)
