"""The Lost Years' test: hide 3 to 8 years of real Test careers, fill them in, and see what really happened.

    python scripts/heavy.py --need 2 scripts/lost_test.py practice
    python scripts/heavy.py --need 2 scripts/lost_test.py final

THE RULE, written and committed on 28 December 2026, before any man in the second half was scored.
Everyone with a birth date on file is in one of two halves by a fixed shuffle. Every setting was chosen on the first half (each quarter
judged by a model taught on the other). The final look teaches the model on the first half and judges it on the second, once.

Judged    up to three hidden stretches a man, each man counting the same in all; men who really were dropped, hurt or finished stay in.
          Runs for men who make 20 or more a match in what is known, wickets for men who take 1.5 or more
Rivals    `career`, his average a match times his side's matches; `sides`, his average year in the three before (and the three after)
          times the years. Each first gets the one multiplier that suits it best on the first half
PASS      by kind (runs, wickets) and case (back, gone, blind), with the side's matches known:
          1. the middle of the model's range misses by less than both rivals, each 95% range above 0 (men redrawn), and
          2. the 80% ranges hold 74 to 86 times in 100. A real total level with drawn ones counts by chance, so piles of noughts can't flatter it.
          Runs must pass in `back` and in `blind`, or there is no page at all. Any other kind and case that fails isn't shown.
Guessed   Where a side had no matches, its matches are guessed too. Those figures are shown only where `guessed` ranges hold 72 to 88 in
          100 and the model's miss is smaller than both rivals'.
Thin      Men with 3 to 9 Tests before the gap get a range only if theirs hold 72 to 88 in 100 in `blind` and beat both rivals clearly.
          Under 3 Tests: no figure, whatever happens.
Beside it `usual`, a harder rival: career average, times his side's matches, times the share of them he used to play. If the model
          doesn't clearly beat it for a case, the page says so.

What practice says to expect: runs pass everywhere; wickets in `back` are close (10% ahead of `sides`, 0 to 18, and 85 in 100).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from lost_model import CASES, Filler, Tests, guess, windows

HOW = ('career', 'usual', 'sides')


def halves(c):
    """Men to choose on and men to judge on: split by a fixed shuffle of everyone with a birth date on file."""
    men = np.flatnonzero(c.ok)
    men = men[np.argsort([c.ids[p] for p in men])]
    men = np.random.default_rng(1939).permutation(men)
    return np.sort(men[::2]), np.sort(men[1::2])


def simple(c, q, case, k):
    """The simple ways to fill a gap: `career` his average a match times his side's matches; `usual` the same times the share of
    them he used to play; `sides` his average year in the three before (and after) times the years."""
    v, out = c.__dict__[{'R': 'runs', 'W': 'w'}[k]], {h: [] for h in HOW}
    for r in q.itertuples():
        yr = np.arange(c.m.shape[1])
        know = (yr < r.a) | ((yr >= r.b) & (case == 'back'))
        live = know & (yr >= np.argmax(c.m[r.p] > 0)) & (yr <= yr[c.m[r.p] * know > 0].max())
        near = ((yr < r.a) & (yr >= r.a - 3)) | ((yr >= r.b) & (yr < r.b + 3) & (case == 'back'))
        each = v[r.p, know].sum() / c.m[r.p, know].sum()
        out['career'].append(each * r.N)
        out['usual'].append(each * r.N * min(1, c.m[r.p, live].sum() / max(c.n[r.t, live].sum(), 1)))
        out['sides'].append(v[r.p, near].sum() / near.sum() * (r.b - r.a))
    return {h: np.array(x) for h, x in out.items()}


def best(y, x, w):
    """The one multiplier that suits a simple way best on the practice men."""
    g = np.linspace(.2, 1.4, 61)
    return g[np.argmin([(w * abs(y - k * x)).sum() for k in g])]


def pick(q, each=3, seed=0):
    """A few stretches a man, so nobody with a long career has all the say."""
    q = q.assign(u=np.random.default_rng(seed).random(len(q))).sort_values('u')
    q = q.groupby('p').head(each).sort_index()
    return q.assign(weight=1 / q.groupby('p').p.transform('size'))


def ratio(a, b, w, p, n=2000):
    """How much smaller miss a is than b, %, redrawing men."""
    _, i = np.unique(p, return_inverse=True)
    A, B = np.bincount(i, a * w), np.bincount(i, b * w)
    D = np.random.default_rng(0).multinomial(len(A), np.full(len(A), 1 / len(A)), n)
    return [100 * (1 - A.sum() / B.sum()), *np.percentile(100 * (1 - D @ A / (D @ B)), [2.5, 97.5])]


def known(c, q, case, k):
    v = {'R': c.runs, 'W': c.w}[k]
    f = lambda r: np.r_[0:r.a, r.b:c.m.shape[1]] if case == 'back' else np.arange(r.a)
    return np.array([v[r.p, f(r)].sum() / c.m[r.p, f(r)].sum() for r in q.itertuples()])


def spread(c, men, after):
    """Real matches against guessed ones, over sides' own stretches."""
    q = windows(c, men[::4]).drop_duplicates(['t', 'a', 'b'])
    return np.array([r.N / guess(c, r.t, r.a, r.b, after) for r in q.itertuples()])


def judge(c, train, test, kinds=('known', 'guessed'), cases=CASES, each=3, **kw):
    f = Filler(c, train, cases=cases, **kw)
    qt, qs = pick(windows(c, train), 6), pick(windows(c, test), each)
    off = {o: spread(c, train, o) for o in (True, False)}
    rng, rows = np.random.default_rng(0), []
    for case in cases:
        o = case != 'blind'                                   # a side shut out: its later matches aren't used either
        of = lambda q: (q if case == 'blind' else q[q.back == (case == 'back')]).reset_index(drop=True)
        old, new = of(qt), of(qs)
        for kind in kinds:
            if kind == 'guessed':
                old, new = (q.assign(N=[guess(c, r.t, r.a, r.b, o) for r in q.itertuples()]) for q in (old, new))
            for k, name, least in (('R', 'runs', 20), ('W', 'w', 1.5)):
                j, jo = known(c, new, case, k) >= least, known(c, old, case, k) >= least
                q, y = new[j], new[k][j].to_numpy()
                z = f.fill(q, case, name, N=q.N.to_numpy()[:, None] * rng.choice(off[o], (len(q), 2000)) if kind == 'guessed' else None)[:, :, 1]
                w = q.weight.to_numpy()
                lo, mid, hi = np.percentile(z, [10, 50, 90], axis=1)
                B, Bo = simple(c, q, case, k), simple(c, old[jo], case, k)
                miss = {h: abs(y - best(old[k][jo].to_numpy(), Bo[h], old.weight[jo].to_numpy()) * B[h]) for h in HOW}
                rows.append(q.assign(case=case, kind=kind, what=k, y=y, lo=lo, mid=mid, hi=hi, mean=z.mean(1), u=(z < y[:, None] - .5).mean(1) + rng.random(len(y)) * (abs(z - y[:, None]) <= .5).mean(1), miss=abs(y - mid), **{'m_' + h: v for h, v in miss.items()}, thin=[c.m[r.p, :r.a].sum() < 10 for r in q.itertuples()]))
    return pd.concat(rows, ignore_index=True)


def table(r):
    for (kind, what, case), q in r.groupby(['kind', 'what', 'case'], sort=False):
        w = q.weight / q.weight.sum()
        s = {h: '{:.0f} ({:.0f} to {:.0f})'.format(*ratio(q.miss, q['m_' + h], q.weight, q.p)) for h in HOW}
        print(f'{kind:7s} {what} {case:5s} men {q.p.nunique():4d} real {(w * q.y).sum():6.0f} said {(w * q["mean"]).sum():6.0f} miss {(w * q.miss).sum():5.0f} | 80% holds {100 * (w * q.u.between(.1, .9)).sum():.0f} below {100 * (w * (q.u < .1)).sum():.0f} above {100 * (w * (q.u > .9)).sum():.0f} | smaller miss, %:', s, flush=True)


def save(c, r, men):
    """The final look's figures for the page."""
    out = []
    for name, g in (('all', r), ('thin', r[r.thin])):
        for (kind, what, case), q in g.groupby(['kind', 'what', 'case'], sort=False):
            w = q.weight / q.weight.sum()
            out.append(dict(who=name, matches=kind, what=what, case=case, men=int(q.p.nunique()), real=round(float((w * q.y).sum())), said=round(float((w * q['mean']).sum())), holds=round(100 * float((w * q.u.between(.1, .9)).sum())),
                            **{h: [round(float(x)) for x in ratio(q.miss, q['m_' + h], q.weight, q.p)] for h in HOW}))
    path = Path(__file__).resolve().parent.parent / 'data' / 'lost-years' / 'test.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text('{"men": %d, "rows": [\n' % len(men) + ',\n'.join(map(json.dumps, out)) + '\n]}\n', encoding='utf-8', newline='\n')


def groups(c, r):
    """The kinds of men the page is about, each on its own: few Tests to go on, regulars, and the best."""
    q = r[(r.kind == 'known')]
    used = np.array([c.m[p, max(a - 3, 0):a].sum() / max(c.n[t, max(a - 3, 0):a].sum(), 1) for p, t, a in zip(q.p, q.t, q.a)])
    each = q.assign(e=np.where(q.what == 'R', [c.runs[p, :a].sum() / c.m[p, :a].sum() for p, a in zip(q.p, q.a)], [c.w[p, :a].sum() / c.m[p, :a].sum() for p, a in zip(q.p, q.a)])).e
    for name, g in (('3 to 9 Tests before', q[q.thin]), ('10 or more', q[~q.thin]), ('played four in five of the last three years', q[used >= .8]),
                    ('and 70 runs or 4 wickets a match till then', q[(used >= .8) & (each >= np.where(q.what == 'R', 70, 4))])):
        print('--', name)
        table(g)


def trap(c, men, long=5):
    """How different the men who came back are from everyone who might have: share of their side's Tests played in the hidden years."""
    q = windows(c, men, (long,))
    q = q.assign(s=q.M / q.N)
    for n, g in (('all', q), ('came back', q[q.back]), ('never did', q[~q.back])):
        print(f'{n}: {g.p.nunique()} men, played {np.average(g.s, weights=g.weight):.0%} of the matches in the {long} hidden years')


if __name__ == '__main__':
    c = Tests()
    a, b = halves(c)
    print(len(a), 'men to choose on,', len(b), 'to judge on')
    if sys.argv[1] == 'practice':
        r = pd.concat([judge(c, a[i::2], a[1 - i::2]) for i in (0, 1)])
        table(r), groups(c, r), trap(c, a)
    elif sys.argv[1] == 'final':
        r = judge(c, a, b)
        table(r), groups(c, r), trap(c, b), save(c, r, b)
