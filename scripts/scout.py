"""The Scout: the chance that a newcomer becomes an established international, and a star, within five years.

    python scripts/heavy.py scripts/scout.py dev          # building years only: capped men 1995-2010, league men 2010-2014
    python scripts/heavy.py scripts/scout.py final        # once: 2013-2022 and 2017-2022

A ridge logistic regression on what was on file on 1 January (scout_data.py), fitted afresh for each year on earlier years whose five years
were already over. Each man counts once however many years he appears in.

THE RULE, written on 28 December 2026 before any of the held-out years was scored:
  established   30 internationals or more for a full member in the next five years, all formats together
  star          established, and among the world's 20 best batters or 20 best bowlers in Tests, ODIs or T20Is over those five years, by runs
                better than an average man in the same matches, added up
  picked        5 internationals or more (league men only)
  good          asked only of men who go on to play 15: in the best quarter of all such men a match. "Will he be good", apart from "will he be picked"
A forecast is published for a group of men (young: under 24 and capped in a Test or an ODI in the last three years; late: the same but 24 or over;
league: uncapped, first seen in a T20 league in the last three years) only if, on the held-out years,
  1. it ranks them better than each simple way (youngest first, record so far, matches so far, formats capped in; league: record, matches, in the
     IPL): the 95% range of its lead in AUC, resampling men, is above zero against every one;
  2. its chances miss by less (log-loss) than each simple way's do, and clearly less than giving everyone the same chance: 95% range above zero;
  3. the average chance it gave is within a third of the share who made it.
The page is built if `est` or `star` passes for the young. Any group or question that fails is named on the page and has no figures of its own there.
Corrected after the held-out years were opened: the first scoring also counted ODIs for associate countries, against the words "for a full member"
above. Both scorings are kept (test_final.json, test_final_first.json) and the README gives both.
Building years: 1995-2010 (league 2010-2014). Held out: 2013-2022 (league 2017-2022), whose five years end in December 2026. No man is in both.
"""
import json
import sys

import numpy as np
import pandas as pd

from scout_data import NEW, ROOT, WINDOW, load, stand, stands

DEV = dict(capped=range(1995, 2011), league=range(2010, 2015))
HELD = dict(capped=range(2013, 2023), league=range(2017, 2023))
FIRST = dict(capped=1975, league=2010)
YOUNG = 24
C = .03                                     # ridge, chosen on the building years
TARGETS = dict(capped=('est', 'star', 'good'), league=('picked', 'est', 'star'))


def shape(d, group, drop=()):
    """The columns the model reads."""
    x = pd.DataFrame(index=d.index)
    bb, bw = d[['zb_long', 'zb_t20']], d[['zw_long', 'zw_t20']]
    x['bat'], x['bowl'] = bb.max(axis=1), bw.max(axis=1)
    x['best'] = np.maximum(x.bat, x.bowl)
    x['bowler'] = np.log((d.balls + 30) / (d.faced + 30))
    x['played'] = np.log1p(d.ints if group == 'capped' else d.lg)
    x['lately'] = np.log1p(d.year1)
    x['since'] = d.since
    if group == 'capped':
        age = d.age.fillna(26).clip(17, 36)                     # not known: the usual age, so that not knowing says nothing
        x['age'], x['age2'] = age, (age - 24) ** 2
        x['long'] = d.zb_long + d.zw_long
        x['share'], x['fixtures'], x['formats'] = d.share.clip(0, 1), np.log(d.fixtures + 3), d.formats
    else:
        x['comps'], x['ipl'] = d.comps, d.ipl
        x['t20bat'], x['t20bowl'] = d.zb_t20, d.zw_t20
    return x.drop(columns=[k for k in drop if k in x])


def plain(d, group):
    """The simple ways to rank them: each is one number, turned into a chance by the same regression."""
    n = (d.ints if group == 'capped' else 0) + d.lg
    raw = np.maximum(d.zb_long * (d.long + 15) / d.long.clip(lower=5), d.zw_long * (d.long + 15) / d.long.clip(lower=5)) if group == 'capped' else \
        np.maximum(d.zb_t20 * (n + 15) / n.clip(lower=5), d.zw_t20 * (n + 15) / n.clip(lower=5))
    out = {'record so far': raw, 'matches so far': np.log1p(d.ints if group == 'capped' else d.lg)}
    if group == 'capped':
        out = {'youngest': -d.age.fillna(26), **out, 'formats capped in': d.formats}
    else:
        out['in the IPL'] = d.ipl
    return {k: pd.DataFrame({k: v}) for k, v in out.items()}


def fit(x, y, w, c=C):
    m, s = np.average(x, axis=0, weights=w), x.std(axis=0).to_numpy() + 1e-9
    A = lambda z: np.column_stack([np.ones(len(z)), (z - m) / s])
    X, t, b = A(x), np.asarray(y, float), np.zeros(x.shape[1] + 1)
    pull = np.r_[1e-6, np.full(x.shape[1], 1 / c)]
    for _ in range(40):                                     # Newton's steps; w adds up to the number of men
        q = 1 / (1 + np.exp(-X @ b))
        step = np.linalg.solve((X * (w * q * (1 - q))[:, None]).T @ X + np.diag(pull), X.T @ (w * (t - q)) - pull * b)
        b += step
        if abs(step).max() < 1e-8:
            break
    out = lambda z: 1 / (1 + np.exp(-A(z) @ b))
    out.weights = dict(zip(['base', *x.columns], b.round(3)))
    return out


def forecast(d, group, years, target, c=C, drop=()):
    """Every man in `years`, each year from models that had only finished five-year spells to learn from."""
    d = d[d[target].notna()].reset_index(drop=True)
    ways = {'model': shape(d, group, drop), **plain(d, group), 'the same for all': pd.DataFrame({'one': np.zeros(len(d))})}
    out = []
    for y in years:
        now = d.y == y
        old = d.y <= y - WINDOW if group == 'capped' or y >= FIRST['league'] + WINDOW + 2 else None
        if old is None:                                       # the league's building years have no finished past: other men instead
            fold = d.pid.map(lambda p: sum(map(ord, p)) % 5)
            r = d[now][['pid', 'name', 'y', 'age', target]].copy()
            for k, x in ways.items():
                r[k] = np.nan
                for i in range(5):
                    tr, te = (fold != i) & d.y.isin(years), now & (fold == i)
                    if te.any():
                        w = 1 / d[tr].groupby('pid').pid.transform('size').to_numpy()
                        r.loc[te[now].to_numpy(), k] = fit(x[tr], d[target][tr], w, c)(x[te])
        else:
            w = 1 / d[old].groupby('pid').pid.transform('size').to_numpy()
            r = d[now][['pid', 'name', 'y', 'age', target]].copy()
            for k, x in ways.items():
                r[k] = fit(x[old], d[target][old], w, c)(x[now])
        out.append(r)
    return pd.concat(out, ignore_index=True), list(ways)


def auc(p, y, w):
    o = np.argsort(p, kind='stable')
    p, y, w = p[o], y[o], w[o]
    pos, neg = (w * y), (w * (1 - y))
    u, i = np.unique(p, return_inverse=True)
    P, N = np.bincount(i, pos), np.bincount(i, neg)
    return (P * (np.cumsum(N) - N / 2)).sum() / max(P.sum() * N.sum(), 1e-9)


def loss(p, y, w):
    p = p.clip(1e-4, 1 - 1e-4)
    return -np.average(y * np.log(p) + (1 - y) * np.log(1 - p), weights=w)


def score(r, target, ways, n=2000, seed=1):
    """AUC (how often a man who made it is ranked above one who didn't) and log-loss, with the model's lead over each; men are resampled."""
    y, base = r[target].to_numpy(float), 1 / r.groupby('pid').pid.transform('size').to_numpy()
    _, i = np.unique(r.pid, return_inverse=True)
    rng = np.random.default_rng(seed)
    P = {k: r[k].to_numpy() for k in ways}
    a, l = {k: auc(P[k], y, base) for k in ways}, {k: loss(P[k], y, base) for k in ways}
    lead = {k: [] for k in ways[1:]}
    for _ in range(n):
        w = base * np.bincount(rng.integers(0, i.max() + 1, i.max() + 1), minlength=i.max() + 1)[i]
        A, L = auc(P['model'], y, w), loss(P['model'], y, w)
        for k in lead:
            lead[k].append((A - auc(P[k], y, w), loss(P[k], y, w) - L))
    q = lambda v: [round(float(x), 4) for x in np.percentile(v, [2.5, 97.5])]
    return dict(men=int(r.pid.nunique()), rows=len(r), made=int(r.groupby('pid')[target].max().sum()), said=round(float(np.average(P['model'], weights=base)), 4), happened=round(float(np.average(y, weights=base)), 4),
                auc={k: round(float(v), 3) for k, v in a.items()}, loss={k: round(float(v), 4) for k, v in l.items()},
                lead={k: dict(auc=q([v[0] for v in V]), loss=q([v[1] for v in V])) for k, V in lead.items()})


def run(mode, src=None):
    src, res = src or load(), []
    span = DEV if mode == 'dev' else HELD
    for group in ('capped', 'league'):
        d = stands(group, range(FIRST[group], span[group][-1] + 1), src)
        for target in TARGETS[group]:
            r, ways = forecast(d, group, span[group], target)
            young = r.age < YOUNG
            for who, m in ((('young', young), ('late', ~young)) if group == 'capped' else (('league', young | True),)):
                q = r[m].reset_index(drop=True)
                x = score(q, target, ways)
                x['passed'] = all(v[k][0] > 0 for n, v in x['lead'].items() for k in ['auc'] + ['loss'] * (n == 'the same for all')) and all(x['loss']['model'] < v for n, v in x['loss'].items() if n != 'model') and abs(x['said'] - x['happened']) < x['happened'] / 3
                res.append(dict(group=who, target=target, **x))
                print(who, target, x['men'], 'men', x['made'], 'made it; said', x['said'], 'happened', x['happened'], x['auc'], '| lead', {k: (v['auc'], v['loss']) for k, v in x['lead'].items()}, 'PASSED' if x['passed'] else 'failed')
    out = ROOT / 'data' / 'scout'
    out.mkdir(parents=True, exist_ok=True)
    (out / f'test_{mode}.json').write_text(json.dumps(res, indent=1), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    run(sys.argv[1])
