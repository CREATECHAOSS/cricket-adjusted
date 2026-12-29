"""Do Wins Added's chances lean in recent chases, as The Rain Rule's T20 chances did (scripts/watch_check.py)?

    python scripts/heavy.py --need 1.5 scripts/wpa_lean.py fit --raw raw --work .refresh/wpa     # held-out chances, two minutes; raw/ needs supplemental/
    python scripts/wpa_lean.py look --work .refresh/wpa                                          # writes data/white-ball/wpa_lean.json

The published model is fitted on every year together, so what could go wrong is an old average laid over a changed game.
`fit` gives each match the chance of a model that never saw it (five folds by match, wb_wpa.py's own check), and keeps
one row for the start of an innings and one after every completed over. Full-length matches with a result only.

THE RULE, written and committed before any result was seen (29 December 2026)
  Miss = how often the side batting won, minus what it was given, in points out of 100. Ranges are 99%, from 2,000
  redraws of whole matches.
  Cells: chases only; T20 (IPL and T20 internationals together) and ODI; the four periods below; two measures each:
    all    every row of the chase. Is the chance right?
    start  the first ball of the chase. The credit an innings hands out adds up to the result minus this number, so a miss
           here is credit given to every chasing side, or taken from it, for nothing.
  It leans enough to matter if, in any cell, the miss is 2 points or more AND its range leaves out nought;
  or if the drift over the years (a straight line through `all` by match date) is 2 points or more from the first period's
  middle to the last's AND its range leaves out nought.
  If not, nothing is changed, and the note says how big a lean the ranges still allow.
  Shown but not part of the rule: IPL and T20 internationals apart, first innings, thirds of the chase in the last period,
  and a model fitted only on matches before the last period.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
PERIODS = {'T20': [(2005, 2012), (2013, 2017), (2018, 2021), (2022, 2026)], 'ODI': [(2002, 2009), (2010, 2014), (2015, 2019), (2020, 2026)]}
KIND = {'IPL': 'T20', 'T20I': 'T20', 'ODI': 'ODI'}
MIN, DRAWS = 2.0, 2000


def fit(raw, work, formats):
    import wb_wpa as W
    for fmt in formats:
        a, M, _, _ = W.read_format(Path(raw) / W.ZIPS[fmt], fmt)
        want = json.loads(Path('data/refresh.json').read_text(encoding='utf-8'))['facts'][fmt]['n']
        if len(M) != want:
            raise SystemExit(f'{fmt}: {len(M)} matches here, {want} on the site. Is data/baselines/supplemental/ beside the ZIPs?')
        L, par = W.BALLS[fmt], W.match_par(M, fmt)
        ref, year = float(par.mean()), M.date.str[:4].astype(int).to_numpy()
        old = year < PERIODS[KIND[fmt]][-1][0]
        parts = [('fold', W.cross_validate(L, a, M, par, ref)), ('past', W.predictions(W.WinModel(L, a, M, par, ref, old), a, M, par, ~old))]
        out = []
        for how, d in parts:
            d = d[(L - d.balls_left) % 6 == 0]
            out.append(d.assign(how=how, fmt=fmt, date=M.date.to_numpy()[d.m], mid=M.mid.to_numpy()[d.m]).drop(columns='m'))
        pd.concat(out).drop_duplicates(['how', 'mid', 'inn', 'balls_left']).to_csv(Path(work) / f'{fmt}.csv', index=False)
        print(fmt, 'done', flush=True)


def miss(d, seed=1):
    """[points, low, high, matches], redrawing whole matches."""
    g = (d.y - d.p).groupby(d.mid).agg(['sum', 'size']).to_numpy()
    pick = np.random.default_rng(seed).integers(0, len(g), (DRAWS, len(g)))
    s = g[pick].sum(axis=1)
    lo, hi = np.percentile(100 * s[:, 0] / s[:, 1], [.5, 99.5])
    return [round(float(100 * g[:, 0].sum() / g[:, 1].sum()), 2), round(float(lo), 2), round(float(hi), 2), len(g)]


def drift(d, periods, seed=2):
    """Points the miss moves from the middle of the first period to the middle of the last."""
    when = d.date.str[:4].astype(int) + (d.date.str[5:7].astype(int) - .5) / 12
    g = pd.DataFrame(dict(mid=d.mid, r=d.y - d.p, t=when)).groupby('mid').agg(r=('r', 'sum'), n=('r', 'size'), t=('t', 'first')).to_numpy()
    span = (sum(periods[-1]) - sum(periods[0])) / 2

    def line(x):
        r, n, t = x[..., 0], x[..., 1], x[..., 2]
        t = t - (n * t).sum(-1, keepdims=True) / n.sum(-1, keepdims=True)
        return 100 * span * (t * r).sum(-1) / (n * t * t).sum(-1)
    pick = np.random.default_rng(seed).integers(0, len(g), (DRAWS, len(g)))
    lo, hi = np.percentile(line(g[pick]), [.5, 99.5])
    return [round(float(line(g)), 2), round(float(lo), 2), round(float(hi), 2), len(g)]


def bad(v):
    return abs(v[0]) >= MIN and (v[1] > 0 or v[2] < 0)


def look(work):
    d = pd.concat([pd.read_csv(Path(work) / f'{f}.csv') for f in KIND])
    d['kind'], d['year'] = d.fmt.map(KIND), d.date.str[:4].astype(int)
    fold, out, fails = d[d.how == 'fold'], dict(rule=dict(points=MIN, range=99), cells={}, drift={}, shown={}), []
    chase = fold[fold.inn == 2]
    for kind, periods in PERIODS.items():
        c = chase[chase.kind == kind]
        out['cells'][kind] = []
        for lo, hi in periods:
            s = c[c.year.between(lo, hi)]
            row = dict(years=[lo, hi], all=miss(s), start=miss(s[s.start]))
            fails += [f'{kind} {lo}-{hi} {k}' for k in ('all', 'start') if bad(row[k])]
            out['cells'][kind].append(row)
        out['drift'][kind] = drift(c, periods)
        fails += [f'{kind} drift'] * bad(out['drift'][kind])
        lo, hi = periods[-1]
        last, L = c[c.year >= lo], 300 if kind == 'ODI' else 120
        third = ((L - last.balls_left) * 3 // L).clip(0, 2)
        past = d[(d.how == 'past') & (d.kind == kind) & (d.inn == 2)]
        first = fold[(fold.inn == 1) & (fold.kind == kind)]
        out['shown'][kind] = dict(thirds=[miss(last[third == k]) for k in range(3)], past=dict(all=miss(past), start=miss(past[past.start])),
                                  first=[miss(first[first.year.between(*p)]) for p in periods])
    out['shown']['apart'] = {f: [dict(years=list(p), all=miss(s), start=miss(s[s.start])) for p in PERIODS['T20'] for s in [chase[(chase.fmt == f) & chase.year.between(*p)]]] for f in ('IPL', 'T20I')}
    out['fails'], out['leans'] = fails, bool(fails)
    Path('data/white-ball/wpa_lean.json').write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(out, indent=1).replace('\n     ', ' '))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('step', choices=['fit', 'look'])
    p.add_argument('--raw', default='raw')
    p.add_argument('--work', default='.refresh/wpa')
    p.add_argument('--formats', nargs='+', default=list(KIND))
    o = p.parse_args()
    fit(o.raw, o.work, o.formats) if o.step == 'fit' else look(o.work)
