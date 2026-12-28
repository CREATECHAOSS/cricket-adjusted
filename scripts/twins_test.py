"""Two questions for Cricket Twins (scripts/twins.py).

    python scripts/heavy.py scripts/twins_test.py like dev          # is the likeness real? discovery men
    python scripts/heavy.py scripts/twins_test.py anchors           # Career Forecasts' own forecasts at every second year, once (raw/twins/)
    python scripts/heavy.py scripts/twins_test.py next dev          # do twins' later careers tell his? results known by 2010
    ... final save                                                  # held-out men; cut-offs of 2010, 2014 and 2018: once

THE RULE, written on 28 December 2026 before any held-out man, or any forecast from the end of 2010, 2014 or 2018, was scored. Everything was
chosen on the other half of the men and on cut-offs whose results were known by 2010. Test batting, Test bowling, ODI batting and ODI bowling are
judged one by one.

Likeness. Each held-out man's twin is found from his odd matches alone, and the two are compared in their even matches, on the traits other than
the two plainest (runs and place in the order; wickets and runs given away). It passes if the twin is closer to him than the man nearest on those
two plain figures is, and closer than men in general, both 95% ranges being above zero, and the gap is under half of that to men in general.
Scorecards (any era) and ball by ball (since 2001) are separate questions. Where scorecards fail, that group is not published; where only ball by
ball fails, that list is left out.

What comes next. Eight years of runs or wickets are forecast for men with enough behind them. It passes if (1) his twins' later careers, by
themselves, beat both forms of the usual ageing curve (`usual`, `share`); (2) moving Career Forecasts' own forecast by how his twins did against
theirs beats leaving it alone; (3) it beats the same with men alike only in age, matches and scoring or wicket-taking rate, so that the likeness
is what did it: each lead in CRPS with its 95% range above zero; and (4) the typical miss is no larger than Career Forecasts'. Where it fails the
page says a twin is no guide to the future, and shows no forecast.
"""
import json
import sys

import numpy as np

from career_data import load
from careers import Model, simulate
from careers_test import age_at, baselines, crps, lead, pace_of
from twins import GROUPS, LEAST, Prints
from twins_data import OUT, ROOT

PLAIN = {'bat': ('quality', 'pos'), 'bowl': ('strike', 'economy')}
AHEAD = 8
FIRST = dict(test=1950, odi=1984)
DEV = dict(test=(1984, 1988, 1992, 1996, 2000, 2002), odi=(1994, 1998, 2000, 2002))
FINAL = (2010, 2014, 2018)
SET = dict(near=40, hold=40., style=2.)                             # chosen on DEV


def boot(x, rng, n=2000):
    x = np.asarray(x, float)
    b = x[rng.integers(0, len(x), (n, len(x)))].mean(1)
    return [round(float(v), 3) for v in (x.mean(), *np.quantile(b, [.025, .975]))]


def likeness(fmt, job, final, c=1.):
    """Find each man's twin in his odd matches; see how alike the two are in their even ones."""
    p = Prints(fmt, job).fit(c=c)
    halves = [p.nth % 2 == h for h in (0, 1)]
    ok = p.enough(halves[0], .5) & p.enough(halves[1], .5) & p.enough(np.ones(len(p.who), bool))
    pool = np.where(ok)[0]
    ask = np.where(p.held[pool] == final)[0]
    odd = tuple(x[pool] for x in p.shape(halves[0]))
    even = tuple(x[pool] for x in p.shape(halves[1]))
    e, v = p.raw(halves[1])
    keep = np.where(p.keep)[0]
    e, v = (e[keep][:, pool] / p.sd[keep, None]).T, (v[keep][:, pool] / p.sd[keep, None] ** 2).T
    names = [p.traits[k] for k in keep]
    out = dict(group=f'{fmt} {job}', men=len(ask), pool=len(pool), traits=[n for n in names if not n.startswith('ball ')], ball_traits=[n[5:] for n in names if n.startswith('ball ')])
    rng = np.random.default_rng(4)
    for layer in ('card', 'ball'):
        card = layer == 'card'
        have = np.ones(len(pool), bool) if card else np.isfinite(v[:, [n.startswith('ball ') for n in names]]).all(1)
        mine = np.array([i for i in ask if have[i]])
        use = np.array([(n.startswith('ball ') != card) and n not in PLAIN[job] for n in names])
        put = np.array([n in PLAIN[job] for n in names])
        D = p.gap(tuple(x[mine] for x in odd), odd, card)
        D[:, ~have] = np.inf
        D[np.arange(len(mine)), mine] = np.inf
        twin = D.argmin(1)
        L = ((odd[0][mine][:, None, put] - odd[0][None][:, :, put]) ** 2).sum(-1)
        L[:, ~have] = np.inf
        L[np.arange(len(mine)), mine] = np.inf
        plain = L.argmin(1)
        w = 1 / (1 + np.nanmedian(np.where(np.isfinite(v), v, np.nan)[:, use], 0))

        def even_gap(i, j):                                         # luck taken out: 2 for two men at random
            a, va, b, vb = e[i][..., use], v[i][..., use], e[j][..., use], v[j][..., use]
            good = (va < 2) & (vb < 2)                       # a trait he has hardly any record of says nothing either way
            va, vb = np.where(good, va, 0), np.where(good, vb, 0)
            x = np.where(good, (a - b) ** 2 - va - vb, 0) * w
            return x.sum(-1) / np.maximum((good * w).sum(-1), 1e-9)
        g = even_gap(mine, twin)
        h = even_gap(mine, plain)
        others = np.where(have)[0]
        r = np.array([even_gap(np.full(len(others) - 1, i), others[others != i]).mean() for i in mine])
        S = p.gap(tuple(x[mine] for x in odd), even, card)
        S[:, ~have] = np.inf
        own = S[np.arange(len(mine)), mine]
        rank = (S < own[:, None]).sum(1)
        res = dict(men=len(mine), of=int(have.sum()), twin=boot(g, rng), plain=boot(h, rng), anyone=boot(r, rng), closer_than_plain=boot(h - g, rng), closer_than_anyone=boot(r - g, rng),
                   finds_himself=dict(first=round(float((rank == 0).mean()), 3), top10=round(float((rank < 10).mean()), 3), chance10=round(10 / int(have.sum()), 3), middle=float(np.median(rank) + 1)))
        res['passed'] = bool(res['closer_than_plain'][1] > 0 and res['closer_than_anyone'][1] > 0 and res['twin'][0] < res['anyone'][0] / 2)
        out[layer] = res
    return out


def anchors(fmt):
    """At the end of every second year: what Career Forecasts would have said each active man had left in the next eight, and what he did."""
    c = load(fmt)
    rows = []
    for cut in range(FIRST[fmt], 2019, 2):
        m = Model(c, cut)
        o = simulate(m, AHEAD, 300, seed=cut)
        who = o['who']
        i = cut - c.y0
        for k in ('runs', 'w'):
            rows.append(np.stack([np.full(len(who), cut), who, np.full(len(who), k == 'w'), age_at(c, i, m.debuts)[who], c.y['m'][:, :i + 1].sum(1)[who], pace_of(c, i, k)[who],
                                  o[k].mean(1), c.y[k][who, i + 1:i + 1 + AHEAD].sum(1)], 1))
        print(fmt, cut, len(who), flush=True)
    np.savez(OUT / f'{fmt}_anchors.npz', rows=np.concatenate(rows), ids=np.array(c.ids), names=np.array(c.names))


def forecast(fmt, job, cuts, sims=1000, **kw):
    """Career Forecasts moved by how his twins did against theirs; the twins alone; and the same with men alike only in age, matches and pace."""
    q = {**SET, **kw}
    c, k = load(fmt), 'runs' if job == 'bat' else 'w'
    z = np.load(OUT / f'{fmt}_anchors.npz', allow_pickle=False)
    A = z['rows'][z['rows'][:, 2] == (job == 'bowl')]
    p = Prints(fmt, job)
    at = {x: i for i, x in enumerate(p.men)}
    mine = np.array([at.get(x, -1) for x in c.ids])
    D = {}
    for cut in cuts:
        on = p.upto(f'{cut}-12-31')
        p.fit(on, men=np.ones(len(p.men), bool))
        model = Model(c, cut)
        o = simulate(model, AHEAD, sims, seed=3)
        who, i = o['who'], cut - c.y0
        good = (mine[who] >= 0) & p.enough(on, .6)[mine[who]]
        base = baselines(c, cut, AHEAD, who, sims, np.random.default_rng(3))
        x, who = o[k][good], who[good]
        real = c.y[k][who, i + 1:i + 1 + AHEAD].sum(1)
        now = p.shape(on)
        now = tuple(v[mine[who]] for v in now)
        me = np.stack([age_at(c, i, model.debuts)[who] / 2, np.log1p(c.y['m'][:, :i + 1].sum(1)[who]) * 1.5, np.log(pace_of(c, i, k)[who] + (20 if job == 'bat' else 1)) * 1.5], 1)
        gap, state, said, did, pace, man = [], [], [], [], [], []
        for a in np.unique(A[:, 0]):
            if a + AHEAD > cut:
                continue
            r = A[A[:, 0] == a]
            then = p.upto(f'{int(a)}-12-31')
            j = mine[r[:, 1].astype(int)]
            ok = (j >= 0) & p.enough(then, .6)[j]
            r, j = r[ok], j[ok]
            if not len(r):
                continue
            f = p.shape(then)
            gap.append(p.gap(now, tuple(v[j] for v in f), True))
            s = np.stack([r[:, 3] / 2, np.log1p(r[:, 4]) * 1.5, np.log(r[:, 5] + (20 if job == 'bat' else 1)) * 1.5], 1)
            state.append(((me[:, None] - s[None]) ** 2).sum(-1))
            said.append(r[:, 6]), did.append(r[:, 7]), pace.append(r[:, 5]), man.append(r[:, 1])
        gap, state = np.concatenate(gap, 1), np.concatenate(state, 1)
        said, did, pace, man = (np.concatenate(v) for v in (said, did, pace, man))
        put = lambda n, v: D.setdefault(n, []).append(v)
        rng = np.random.default_rng(5)
        fc = {'model': x, **{n: b[k][good] for n, b in base.items() if k in b}}
        mypace = pace_of(c, i, k)[who]
        for name, d in (('twins', q['style'] * gap + state), ('state', state)):
            d = np.where(man[None] == who[:, None], np.inf, d)
            alone, moved, move = np.zeros_like(x), np.zeros_like(x), np.zeros(len(who))
            for h in range(len(who)):
                o_ = np.argsort(d[h])
                _, first = np.unique(man[o_], return_index=True)    # each man once, at his nearest age
                near = o_[np.sort(first)[:int(q['near'])]]
                typical = said[near].mean() * q['hold'] + 1e-9
                f = (did[near].sum() + typical) / (said[near].sum() + typical)
                move[h] = f
                moved[h] = x[h] * f
                alone[h] = rng.choice(did[near] / np.maximum(pace[near], pace.mean() * .1), sims) * mypace[h]
            fc[name + ' alone'], fc['model moved by ' + name] = alone, moved
        put('men', who), put('real', real), put('cut', np.full(len(who), cut))
        for n, f in fc.items():
            put('crps ' + n, crps(f, real)), put('miss ' + n, np.abs(np.median(f, 1) - real))
    D = {n: np.concatenate(v) for n, v in D.items() if len(v) == len(cuts)}
    names = [n[5:] for n in D if n.startswith('crps ')]
    rng = np.random.default_rng(9)
    L = lambda a, b: lead(D['crps ' + a], D['crps ' + b], D['men'], rng)
    best = 'model moved by twins'
    out = dict(group=f'{fmt} {job}', cuts=list(cuts), years=AHEAD, forecasts=len(D['men']), men=len(set(D['men'])), crps={n: round(float(D['crps ' + n].mean()), 3) for n in names},
               miss={n: round(float(D['miss ' + n].mean()), 2) for n in names},
               twins_over_usual={n: L('twins alone', n) for n in ('usual', 'share') if n in names}, moved_over_model=L(best, 'model'), moved_over_state=L(best, 'model moved by state'))
    out['beats_usual'] = all(v[1] > 0 for v in out['twins_over_usual'].values())
    out['beats_model'] = bool(out['moved_over_model'][1] > 0 and out['moved_over_state'][1] > 0 and out['miss'][best] <= out['miss']['model'])
    out['passed'] = out['beats_usual'] and out['beats_model']
    return out


def main():
    what, mode = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ''
    kw = {k: float(v) for k, v in (a.split('=') for a in sys.argv if '=' in a)}
    if what == 'anchors':
        return [anchors(f) for f in ('test', 'odi')]
    final, res = mode == 'final', []
    for g in GROUPS:
        r = likeness(*g, final, **kw) if what == 'like' else forecast(*g, FINAL if final else DEV[g[0]], **kw)
        res.append(r)
        print(json.dumps(r, indent=1) if 'brief' not in sys.argv else r)
    if 'save' in sys.argv:
        (ROOT / 'data' / 'twins').mkdir(exist_ok=True)
        (ROOT / 'data' / 'twins' / f'test_{what}_{mode}.json').write_text(json.dumps(res, indent=1, allow_nan=False), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
