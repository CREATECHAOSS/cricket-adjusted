"""The Rivalry Engine: how would this batter go against this bowler, and does anything about the PAIR matter beyond the two men?

Every ball is first set against One Cricket's par (scripts/one_cricket.py: format, competition, innings, over, wickets down, how long he has been in,
season and ground) with one more fact, how many wickets were down when he came in. What is left is laid out by pair, and four things are asked in turn:

    batter    his record alone                       wickets (to the bowler) and runs off the bat, each as a rate against par
    bowler    his record alone
    both      the two of them, multiplied            step 1
    kind      both, with batting hand against kind of bowling, how this batter has gone against pace and against spin, and how this bowler has gone
              against left and right hands           step 2
    pair      kind, with what this pair have done to each other before, pulled towards nothing        step 3

THE RULE, committed on 29 December 2026 before any of the results below had been looked at.
On each 1 January every rating is made from earlier balls only, and forecasts every meeting of the year: that pair's wickets and runs in that match, given
the balls bowled and the state of the game. Pulls, memory and the like are chosen on 2011-2018. 2019-2026 is then opened ONCE.
Loss is Poisson deviance a meeting. Each year's total in each format is given to every forecast alike: the question is who, not how high-scoring the year was.
Tests, ODIs and T20s (T20Is and 11 leagues), wickets and runs: six trials, judged apart.
  1. `both` is published for a trial if it beats `batter` and beats `bowler`.
  2. `kind` is published if it beats `both`, and `both` passed.
  3. `pair` is published if it beats `kind` and beats `both`, and `both` passed.
"Beats" means the 99% range of the lead is above nothing: six trials give luck six chances, so 95% isn't enough. The range allows for the same batter,
the same bowler and the same match turning up many times (two-way clusters on batter and bowler, or matches if that is wider).
Ranges: the 80% range for a pair's wickets and runs over a year (30 balls or more) must hold 74% to 86% of the time in 2019-2026, after a widening chosen
on 2011-2018. If it doesn't, the page widens it until it does and says so.
Reported whatever happens: `pair` among pairs who had met for 100 balls or more, and what the pull says about how much of a famous record is luck.

    python scripts/heavy.py --need 2 scripts/rivalry_model.py cache     # balls -> .refresh/rivalry/balls.npz
    python scripts/heavy.py --need 2 scripts/rivalry_model.py years     # par and the pairs' tables for each 1 January
    python scripts/heavy.py --need 1 scripts/rivalry_model.py choose    # settings, 2011-2018 -> data/rivalry/settings.json
    python scripts/heavy.py --need 1 scripts/rivalry_model.py final     # 2019-2026, once -> data/rivalry/check.json
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from one_cricket import cache, codes, phase                                                    # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK, DEST = ROOT / '.refresh' / 'rivalry', ROOT / 'data' / 'rivalry'
FMT, WHAT = ('TEST', 'ODI', 'T20'), ('wickets', 'runs')
STEPS = ('batter', 'bowler', 'both', 'kind', 'pair')
KINDS = ('RAP', 'LAP', 'Off', 'Leg', 'SLA')
CHOOSE, FINAL = range(2011, 2019), range(2019, 2027)
Z99 = 2.576
GRID = dict(wickets=dict(bat=(4, 8, 16, 32), bowl=(10, 20, 40, 80, 160), memory=(3, 6, 12, 1000), family=(10, 30, 100, 300, 1000), side=(10, 30, 100, 300, 1000),
                         pair=(5, 10, 20, 40, 80, 160, 320)),
            runs=dict(bat=(50, 100, 200, 400, 800), bowl=(100, 200, 400, 800, 1600), memory=(3, 6, 12, 1000), family=(100, 300, 1000, 3000, 10000), side=(100, 300, 1000, 3000, 10000),
                      pair=(50, 100, 200, 400, 800, 1600, 3200)))
YEAR0 = 2000


def year_of(day):
    return (np.datetime64('2000-01-01') + day.astype('timedelta64[D]')).astype('datetime64[Y]').astype(int) + 1970


def men(ids):
    """Each man's batting hand (1 left, 2 right, 0 not on file) and kind of bowling (1..5 as in KINDS, 0 not on file)."""
    from bowler_styles import load_subtypes
    hand = {r[0]: int(r[1]) for r in (x.split(',') for x in (ROOT / 'data' / 'batting_hands.csv').read_text().split('\n')[1:] if x)}
    kind = load_subtypes()
    return np.array([hand.get(i, 0) for i in ids], 'int8'), np.array([KINDS.index(kind[i]) + 1 if kind.get(i) in KINDS else 0 for i in ids], 'int8')


def load():
    z = np.load(WORK / 'balls.npz')
    d = {k: z[k] for k in z.files if k not in ('extra', 'comps')}
    live = ~d.pop('wide')
    ids = d.pop('ids')
    # wickets down when this batter came in: the state at his first ball of the innings
    inn, _ = codes(d['match'], d['inn'], d['bat'])
    came = np.full(inn.max() + 1, 9, 'int8')
    np.minimum.at(came, inn, d['down'])
    d['came'] = came[inn]
    d = {k: v[live] for k, v in d.items()}
    d['year'], d['fmt'] = year_of(d['day']).astype('int16'), np.minimum(d['task'], 2)
    return d, ids


def par(d, cut, y, big, rounds=6):
    """Expected count on every ball, knowing neither man, from the balls before 1 January `cut` alone. Both men are in the fit, then taken out."""
    t, seen = d['task'], d['year'] < cut
    F = [(d['c_sit'], .5), (d['c_bf'], 20), (codes(t, np.minimum(d['year'], cut - 1) - YEAR0), 20), (d['c_phase'], 20), (d['c_venue'], 150 if big else 25), (d['c_came'], 20),
         (d['c_bat'], 60 if big else 6), (d['c_bowl'], 100 if big else 12)]
    lin, y = np.where(seen, y[seen].mean(), 0).astype('float32'), np.where(seen, y, 0)
    eff = [np.zeros(c[1], 'float32') for c, _ in F]
    for _ in range(rounds):
        for j, ((c, size), k) in enumerate(F):
            lin /= np.exp(eff[j])[c]
            eff[j] = np.log((np.bincount(c, y, size) + k) / (np.bincount(c, lin, size) + k)).astype('float32')
            lin *= np.exp(eff[j])[c]
    out = np.full(len(lin), lin[seen].sum() / max(np.exp(sum(e[c[0]] for e, (c, _) in zip(eff, F)))[seen].sum(), 1e-9), 'float32')
    for e, (c, _) in zip(eff[:-2], F[:-2]):
        out *= np.exp(e)[c[0]]
    return out


def tables(years):
    """For each cut: the past by pair and year, and that year's meetings by pair and match, as counts and pars. A few MB a year."""
    d, ids = load()
    t, kind = d['task'], d['fmt']
    ob = np.where(t == 0, np.minimum(d['over'] // 10, 12), np.where(t == 1, d['over'] // 5, d['over'] // 2))
    d['c_sit'], d['c_bf'] = codes(kind, d['inn'], ob, d['down']), codes(kind, np.digitize(d['bf'], [5, 15, 30, 60, 120]))
    d['c_phase'], d['c_venue'], d['c_came'] = codes(t, phase(d)), codes(t == 0, d['venue']), codes(kind, d['came'])
    d['c_bat'], d['c_bowl'] = codes(t, d['bat']), codes(t, d['bowl'])
    W, R = d['wkt'].astype('float32'), d['runs'].astype('float32')
    for k in ('over', 'down', 'bf', 'inn', 'venue', 'came', 'day', 'wkt', 'runs', 'task'):
        if k != 'task':
            d.pop(k)
    n = len(ids)
    pair = d['fmt'].astype('int64') * n * n + d['bat'].astype('int64') * n + d['bowl']
    for cut in years:
        ew, er = par(d, cut, W, False), par(d, cut, R, True)
        out = {}
        for name, on, by in (('past', d['year'] < cut, d['year'].astype('int64') - 1990), ('now', d['year'] == cut, d['match'].astype('int64'))):
            ix = np.flatnonzero(on)
            m = int(by.max()) + 1
            u, inv = np.unique(pair[ix] * m + by[ix], return_inverse=True)
            p = u // m
            out |= {f'{name}_f': (p // (n * n)).astype('int8'), f'{name}_i': (p // n % n).astype('int32'), f'{name}_j': (p % n).astype('int32'), f'{name}_m': (u % m).astype('int32'),
                    f'{name}_n': np.bincount(inv).astype('int32')}
            for k, x in (('ow', W), ('ew', ew), ('or', R), ('er', er)):
                out[f'{name}_{k}'] = np.bincount(inv, x[ix]).astype('float32')
        np.savez(WORK / f'cut{cut}.npz', ids=ids, **out)
        print(cut, len(out['past_f']), len(out['now_f']), 'wickets now against par', round(float(out['now_ow'].sum() / max(out['now_ew'].sum(), 1)), 3), flush=True)


def read(cut, f, what):
    """The past and the year ahead for one format and one count."""
    z = np.load(WORK / f'cut{cut}.npz')
    k = 'w' if what == 'wickets' else 'r'
    out = []
    for name in ('past', 'now'):
        on = z[f'{name}_f'] == f
        out.append(dict(i=z[f'{name}_i'][on], j=z[f'{name}_j'][on], m=z[f'{name}_m'][on], n=z[f'{name}_n'][on], o=z[f'{name}_o{k}'][on].astype(float), e=z[f'{name}_e{k}'][on].astype(float)))
    out[0]['age'] = cut - (out[0].pop('m') + 1990) - .5
    return out


def turns(o, e, parts, rounds=12):
    """Rates against par as a product of parts, each pulled towards nothing; fitted by turns. parts: (code, size, pull)."""
    eff = [np.zeros(s) for _, s, _ in parts]
    base = np.log(o.sum() / e.sum())
    lin = e * np.exp(base)
    for _ in range(rounds):
        for q, (c, s, k) in enumerate(parts):
            lin = lin / np.exp(eff[q])[c]
            eff[q] = np.log((np.bincount(c, o, s) + k) / (np.bincount(c, lin, s) + k))
            lin = lin * np.exp(eff[q])[c]
        lin *= o.sum() / lin.sum()
    return eff, lin


def codes_of(x, hand, kind):
    """The two men, the kind table, his record against pace and spin, the bowler's against left and right."""
    H, B = hand[x['i']].astype('int64'), kind[x['j']].astype('int64')
    fam, know = np.where(B == 0, 0, np.where(B <= 2, 1, 2)), (H > 0) & (B > 0)
    return dict(bat=x['i'].astype('int64'), bowl=x['j'].astype('int64'), table=np.where(know, H * 6 + B, 0), family=x['i'] * 3 + fam, side=x['j'] * 3 + H)


def forecast(past, now, s, hand, kind, steps=STEPS):
    """What each step expects of every meeting in `now`."""
    n, w = len(hand), np.exp(-past['age'] / s['memory'])
    o, e, a, b, out = past['o'] * w, past['e'] * w, codes_of(past, hand, kind), codes_of(now, hand, kind), {}
    size = dict(bat=n, bowl=n, table=18, family=3 * n, side=3 * n)
    use = dict(batter=('bat',), bowler=('bowl',), both=('bat', 'bowl'), kind=('bat', 'bowl', 'table', 'family', 'side'))
    pull = {**{k: s[k] for k in ('bat', 'bowl')}, 'family': s.get('family'), 'side': s.get('side'), 'table': 30 if s['bat'] < 50 else 300}
    for step in [x for x in use if x in steps or (x == 'kind' and 'pair' in steps)]:
        eff, lin = turns(o, e, [(a[k], size[k], pull[k]) for k in use[step]])
        out[step] = now['e'] * np.exp(sum(q[b[k]] for q, k in zip(eff, use[step])))
    if 'pair' in steps:
        key = past['i'].astype('int64') * n + past['j']
        u, inv = np.unique(key, return_inverse=True)
        h = np.log((np.bincount(inv, o) + s['pair']) / (np.bincount(inv, lin) + s['pair']))
        k2 = now['i'].astype('int64') * n + now['j']
        at = np.minimum(np.searchsorted(u, k2), len(u) - 1)
        met = u[at] == k2
        out['pair'] = out['kind'] * np.exp(np.where(met, h[at], 0))
        balls = np.bincount(inv, past['n'])
        out['before'] = np.where(met, balls[at], 0)
    for k in out:
        if k != 'before':
            out[k] = np.maximum(out[k] * now['o'].sum() / out[k].sum(), 1e-9)
    return out


def deviance(o, mu):
    return 2 * (np.where(o > 0, o * np.log(np.maximum(o, 1e-9) / mu), 0) - (o - mu))


def choose():
    hand, kind = men(np.load(WORK / f'cut{CHOOSE[0]}.npz')['ids'])
    best = {}
    for f, F in enumerate(FMT):
        for what in WHAT:
            data, G = [read(c, f, what) for c in CHOOSE], GRID[what]
            loss = lambda s, step: float(np.mean(np.concatenate([deviance(n['o'], forecast(p, n, s, hand, kind, (step,))[step]) for p, n in data])))
            s = {k: v[len(v) // 2] for k, v in G.items()}
            told = {}
            for step, ks in (('both', ('bat', 'bowl', 'memory')), ('kind', ('family', 'side')), ('pair', ('pair',))):
                for _ in range(2 if len(ks) > 1 else 1):
                    for k in ks:
                        tried = {v: loss({**s, k: v}, step) for v in G[k]}
                        s[k] = min(tried, key=tried.get)
                told[step] = round(tried[s[ks[-1]]], 5)
            alone = {}
            for step, k in (('batter', 'bat'), ('bowler', 'bowl')):                       # each man alone gets his own best pull
                tried = {v: loss({**s, k: v}, step) for v in G[k]}
                alone[step] = {k: min(tried, key=tried.get)}
                told[step] = round(min(tried.values()), 5)
            best[f'{F} {what}'] = dict(s, alone=alone, loss=told, pairs={str(v): round(loss({**s, 'pair': v}, 'pair') - told['kind'], 6) for v in G['pair']})
            best[f'{F} {what}']['wide'] = widen([(p, n, s) for p, n in data], what, hand, kind)
            print(F, what, best[f'{F} {what}'], flush=True)
    DEST.mkdir(exist_ok=True)
    (DEST / 'settings.json').write_text(json.dumps(best, indent=1), encoding='utf-8')


def scored(f, what, S, years, hand, kind):
    rows = []
    for c in years:
        past, now = read(c, f, what)
        got = forecast(past, now, S, hand, kind, ('both', 'kind', 'pair'))
        for step, change in S['alone'].items():
            got[step] = forecast(past, now, {**S, **change}, hand, kind, (step,))[step]
        rows.append(dict(i=now['i'], j=now['j'], m=now['m'], n=now['n'], o=now['o'], **got))
    return {k: np.concatenate([r[k] for r in rows]) for k in rows[0]}


def lead(x, a, b, on=None):
    """How much smaller b's loss is than a's, per meeting, with its standard error."""
    on = np.ones(len(x['o']), bool) if on is None else on
    g = (deviance(x['o'], x[a]) - deviance(x['o'], x[b]))[on]
    m, r = g.mean(), g - g.mean()
    v = {k: (np.bincount(np.unique(c[on], return_inverse=True)[1], r)**2).sum() for k, c in
         dict(bat=x['i'], bowl=x['j'], pair=x['i'].astype('int64') * 10**6 + x['j'], match=x['m']).items()}
    se = np.sqrt(max(v['bat'] + v['bowl'] - v['pair'], v['bat'], v['bowl'], v['match'])) / len(g)
    return dict(lead=float(m), low=float(m - Z99 * se), high=float(m + Z99 * se), share=float(g.sum() / deviance(x['o'], x[a])[on].sum()))


def yearly(data, hand, kind, step='both'):
    """A pair's year: what happened, what was expected, and the pieces of doubt (each man's record behind him, in expected events)."""
    out = []
    for past, now, s in data:
        n, w = len(hand), np.exp(-past['age'] / s['memory'])
        mu = forecast(past, now, s, hand, kind, (step,))[step]
        eb, ew = np.bincount(past['i'], past['e'] * w, n), np.bincount(past['j'], past['e'] * w, n)
        u, inv = np.unique(now['i'].astype('int64') * n + now['j'], return_inverse=True)
        q = [np.bincount(inv, v) for v in (now['n'], now['o'], mu)]
        out.append(np.stack([*q, 1 / (eb[u // n] + s['bat']) + 1 / (ew[u % n] + s['bowl'])], 1))
    x = np.concatenate(out)
    return x[x[:, 0] >= 30]


def inside(x, what, scatter, wide):
    """Share of pair-years inside their 80% range: counts scatter by `scatter`, the two ratings by their pulls, all times `wide`."""
    from scipy.stats import nbinom
    v = x[:, 3] * wide * scatter
    size = 1 / np.maximum(v + (scatter - 1) / x[:, 2] * wide, 1e-6)
    p, o = size / (size + x[:, 2]), x[:, 1]
    # whole numbers sit across the ends of a range: count the share of each that belongs inside, which averages four in five if the range is right
    top, low = nbinom.cdf(o, size, p), nbinom.cdf(o - 1, size, p)
    return float(np.mean(np.clip(np.minimum(top, .9) - np.maximum(low, .1), 0, None) / np.maximum(top - low, 1e-12)))


def widen(data, what, hand, kind):
    x = yearly(data, hand, kind)
    scatter = max(1.0, float(np.sum((x[:, 1] - x[:, 2])**2 - x[:, 2]**2 * x[:, 3]) / x[:, 2].sum()))
    got = {w: inside(x, what, scatter, w) for w in (.6, .7, .8, .9, 1., 1.1, 1.2, 1.35, 1.5, 1.75, 2.)}
    w = min(got, key=lambda k: abs(got[k] - .8))
    return dict(scatter=round(scatter, 3), wide=w, held=round(got[w], 3))


def final():
    where = DEST / 'check.json'
    if where.exists():
        raise SystemExit('2019-2026 has been opened already: data/rivalry/check.json')
    hand, kind = men(np.load(WORK / f'cut{FINAL[0]}.npz')['ids'])
    best, out = json.loads((DEST / 'settings.json').read_text(encoding='utf-8')), {}
    for f, F in enumerate(FMT):
        for what in WHAT:
            S = best[f'{F} {what}']
            x = scored(f, what, S, FINAL, hand, kind)
            old = x['before'] >= 100
            r = dict(meetings=len(x['o']), balls=int(x['n'].sum()), matches=int(len(np.unique(x['m']))), old=int(old.sum()),
                     both={k: lead(x, k, 'both') for k in ('batter', 'bowler')}, kind=lead(x, 'both', 'kind'), pair={k: lead(x, k, 'pair') for k in ('both', 'kind')},
                     pair_old=lead(x, 'kind', 'pair', old))
            y = yearly([(*read(c, f, what), S) for c in FINAL], hand, kind)
            r['held'], r['held_n'] = round(inside(y, what, S['wide']['scatter'], S['wide']['wide']), 3), len(y)
            one = all(v['low'] > 0 for v in r['both'].values())
            r['passed'] = dict(both=one, kind=one and r['kind']['low'] > 0, pair=one and all(v['low'] > 0 for v in r['pair'].values()), ranges=.74 <= r['held'] <= .86)
            out[f'{F} {what}'] = r
            print(F, what, json.dumps(r), flush=True)
    where.write_text(json.dumps(out, indent=1), encoding='utf-8')


if __name__ == '__main__':
    job = sys.argv[1]
    WORK.mkdir(parents=True, exist_ok=True)
    if job == 'cache':
        cache(WORK)
    elif job == 'years':
        tables([int(y) for y in sys.argv[2:]] or [*CHOOSE, *FINAL])
    elif job == 'choose':
        choose()
    elif job == 'final':
        final()
