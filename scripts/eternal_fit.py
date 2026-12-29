"""The Eternal Cup's match engine: its tables, from every ball of the ODIs between full members from July 2015 to 2020.

    python scripts/heavy.py --need 1.5 scripts/eternal_fit.py        # writes data/eternal/engine.json and, for the check, .refresh/eternal/*.json

A ball ends in 0, 1, 2, 3, 4, 6 or a wicket. The log of each one's chance adds up from the over, wickets down (by stage of the innings), where the
batter bats, how long he has been in, what a chase still needs, and how far his side leads the other on Greatest Sides' rating. Wides, no-balls,
byes and run-outs come at their usual rates. scripts/eternal_engine.js plays it.
"""
import json
from pathlib import Path
import pickle
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).resolve().parent))
import eternal_check as rule  # noqa: E402
from every_ball import BOWLERS, root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK, OUT = ROOT / '.refresh' / 'eternal', ROOT / 'data' / 'eternal'
OVERS = [2, 5, 10, 15, 20, 25, 30, 35, 40, 43, 46, 48, 49]                       # where one group of overs ends and the next begins
STAGE, SPOT, IN = [10, 25, 40, 46], [2, 4, 5, 6, 7, 8], [5, 15, 30, 60]            # stage of the innings (overs), batting place (0 to 10), balls faced
NEED, LEFT = [2, 3.5, 4.5, 5.5, 6.5, 8, 10, 13], [30, 90, 180]                    # a chase: runs an over needed, balls left
RUNS = np.array([0, 1, 2, 3, 4, 6, 0])
WINDOW, PULL = 4, dict(bat=400, out=12, econ=600, wkt=15)                        # years of a man's record, and the balls or wickets of an average man added to it
cut = lambda c, x: np.searchsorted(c, x, side='right')


def tracked():
    """Greatest Sides' run over every ODI, kept so that this and eternal.py don't both do it."""
    f = WORK / 'track.pkl'
    src = ROOT / '.refresh' / 'sides' / 'ODI_match.parquet'
    WORK.mkdir(parents=True, exist_ok=True)
    if not f.exists() or f.stat().st_mtime < src.stat().st_mtime:
        import sides
        f.write_bytes(pickle.dumps(sides.track('ODI')))
    return pickle.loads(f.read_bytes())


def matches(H, P):
    """Greatest Sides' matches, with the lead its odds stand for (log odds)."""
    m = H.m[['mk', 'date', 'year', 't0', 't1', 'venue']].copy()
    m['date'] = m.date.astype(str).str[:10]
    m['res'], m['p'] = H.res, P[:, 0]
    m['lead'] = np.log(m.p / (1 - m.p))
    m['key'] = m.date + m[['t0', 't1']].min(axis=1) + m[['t0', 't1']].max(axis=1)
    return m


def balls(m):
    """Every ball from July 2015 on, of the matches in m."""
    cols = 'mid date inn bat bowl over ball legal striker_id bowler_id runs extras wide nb kind target_runs target_overs overs'.split()
    d = pq.read_table(root() / 'every_ball' / 'ODI.parquet', columns=cols, filters=[('date', '>=', rule.BUILT_FROM)]).to_pandas()
    d['key'] = d.date.str[:10] + np.minimum(d.bat, d.bowl) + np.maximum(d.bat, d.bowl)
    d = d.merge(m[m.p.notna()][['key', 'mk', 't0', 'lead', 'res']], on='key')
    g = d.groupby('mk')
    full = (g.overs.max() == 50) & ~(g.target_overs.max() < 50) & (g.inn.max() == 1)
    d['full'] = d.mk.map(full)
    d['lead'] = np.where(d.bat == d.t0, d.lead, -d.lead)
    d = d.sort_values(['mk', 'inn', 'over', 'ball'], kind='stable').reset_index(drop=True)
    d['tot'], d['W'] = d.runs + d.extras, (d.kind != '').astype(int)
    d['fair'] = ~(d.wide | d.nb)
    k = d.groupby(['mk', 'inn'], sort=False)
    d['score'], d['down'] = k.tot.cumsum() - d.tot, k.W.cumsum() - d.W
    d['bowled'] = k.fair.cumsum() - d.fair
    first = d.drop_duplicates(['mk', 'inn', 'striker_id'])
    d = d.merge(first.assign(spot=first.groupby(['mk', 'inn']).cumcount())[['mk', 'inn', 'striker_id', 'spot']], on=['mk', 'inn', 'striker_id'])
    d = d.sort_values(['mk', 'inn', 'over', 'ball'], kind='stable').reset_index(drop=True)
    d['faced'] = d.groupby(['mk', 'inn', 'striker_id']).fair.cumsum() - d.fair
    top = d[d.inn == 0].groupby('mk').tot.sum()
    d['need'] = d.mk.map(top) + 1 - d.score
    return d


def rows(d):
    """Each ball's place in the tables."""
    left = np.maximum(300 - d.bowled.to_numpy(), 1)
    x = pd.DataFrame(dict(over=cut(OVERS, d.over), wk=cut(STAGE, d.over) * 10 + np.minimum(d.down, 9), spot=cut(SPOT, d.spot), seen=cut(IN, d.faced),
                          chase=np.where(d.inn == 0, 0, 1 + cut(LEFT, left) * (len(NEED) + 1) + cut(NEED, 6 * d.need / left))))
    x['lead'] = (d.lead / .2).round().clip(-15, 15) * .2
    r = d.runs.clip(0, 6).replace(5, 4)
    x['y'] = np.where(d.W == 1, 6, r.map({0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 6: 5}))
    return x


SIZES = dict(over=len(OVERS) + 1, wk=(len(STAGE) + 1) * 10, spot=len(SPOT) + 1, seen=len(IN) + 1, chase=1 + (len(LEFT) + 1) * (len(NEED) + 1))


def fit(x):
    keys = list(SIZES)
    g = x.groupby([*keys, 'lead', 'y']).size().unstack(fill_value=0).reindex(columns=range(7), fill_value=0)
    Y, I = g.to_numpy(float), g.index.to_frame(index=False)
    n, lead = Y.sum(1), I.lead.to_numpy()
    at = np.cumsum([0, *SIZES.values()])
    idx = [I[k].to_numpy(int) + at[j] for j, k in enumerate(keys)]
    N = at[-1]

    def f(v):
        B = v.reshape(N + 2, 7)
        e = B[N] + lead[:, None] * B[N + 1] + sum(B[i] for i in idx)
        e -= e.max(1, keepdims=True)
        p = np.exp(e)
        s = p.sum(1, keepdims=True)
        p /= s
        ll = (Y * np.log(p)).sum()
        G = Y - n[:, None] * p
        D = np.zeros_like(B)
        for i in idx:
            for k in range(7):
                D[:, k] += np.bincount(i, G[:, k], N + 2)
        D[N], D[N + 1] = G.sum(0), lead @ G
        pen = np.full((N + 2, 1), 3.)                                            # a light pull to nothing, so rare cells stay sane
        pen[N:] = .01
        return -ll + (pen * B * B).sum() / 2, (pen * B - D).ravel()

    B = minimize(f, np.zeros((N + 2) * 7), jac=True, method='L-BFGS-B', options=dict(maxiter=400)).x.reshape(N + 2, 7)
    B -= B.mean(1, keepdims=True)
    out = {k: np.round(B[at[j]:at[j + 1]], 4).tolist() for j, k in enumerate(keys)}
    out['base'], out['lead'] = np.round(B[N], 4).tolist(), np.round(B[N + 1], 4).tolist()
    return out


class Men:
    """What a man had done by a day, against what was usual for his place in the order (or for a bowler) in those years."""

    def __init__(self, H):
        src = ROOT / '.refresh' / 'sides'
        m = H.m[['mk', 'date', 't0', 't1']].copy()
        m['day'] = H.day
        big = set('Australia|England|India|Pakistan|West Indies|New Zealand|Sri Lanka|South Africa|Zimbabwe|Bangladesh|Ireland|Afghanistan'.split('|'))
        m['top'] = m.t0.isin(big) & m.t1.isin(big)
        a = pd.read_parquet(src / 'ODI_bat.parquet').merge(m[['mk', 'day', 'top']], on='mk')
        w = pd.read_parquet(src / 'ODI_bowl.parquet').merge(m[['mk', 'day', 'top']], on='mk')
        x = pd.read_parquet(src / 'ODI_xi.parquet').merge(m[['mk', 'day']], on='mk')
        a['pos'] = a.pos.clip(1, 11)
        self.a, self.w, self.x = a, w, x
        era = lambda d: (d / 365.25 / 3).astype(int)                            # what was usual, in blocks of three years
        g = a[a.top].groupby([era(a[a.top].day), 'pos'])[['runs', 'balls', 'outs']].sum()
        a = a.join(pd.DataFrame(dict(rpb=g.runs / g.balls, opb=g.outs / g.balls)), on=[era(a.day).rename('day'), 'pos'])
        a['xr'], a['xo'] = a.balls * a.rpb, a.balls * a.opb
        self.a = a
        g = w[w.top].groupby(era(w[w.top].day))[['conc', 'balls', 'wkts']].sum()
        w['xr'], w['xo'] = w.balls * era(w.day).map(g.conc / g.balls), w.balls * era(w.day).map(g.wkts / g.balls)
        self.w = w

    def eleven(self, pids, lo, hi):
        """-> one row a man: usual place, runs and outs a ball against usual (logs), balls bowled a match, runs and wickets a ball against usual (logs)."""
        on = lambda t: t[(t.day >= lo) & (t.day < hi) & t.pid.isin(pids)]
        a, w, x = (on(t) for t in (self.a, self.w, self.x))
        A, B, n = a.groupby('pid')[['runs', 'balls', 'outs', 'xr', 'xo']].sum(), w.groupby('pid')[['balls', 'conc', 'wkts', 'xr', 'xo']].sum(), x.groupby('pid').size()
        pos, out = a.groupby('pid').pos.mean(), []
        for p in pids:
            r = [None, 0, 0, 0, 0, 0]
            if p in A.index:
                q = A.loc[p]
                kr, ko = PULL['bat'] * .85, PULL['out']
                r[:3] = pos[p], np.log((q.runs + kr) / (q.xr + kr)), np.log((q.outs + ko) / (q.xo + ko))
            if p in B.index:
                q = B.loc[p]
                kr, ko = PULL['econ'] * .85, PULL['wkt']
                r[3:] = q.balls / n[p], np.log((q.conc + kr) / (q.xr + kr)), np.log((q.wkts + ko) / (q.xo + ko))
            out.append(r)
        have = [r[0] for r in out if r[0]]
        for r in out:                                                            # a man with no innings to go by comes in where there is room
            r[0] = 9.5 if r[0] is None else r[0]
        return [[round(float(v), 3) for v in r] for r in out] if have else [[i + 1, 0, 0, 0 if i < 5 else 48, 0, 0] for i in range(len(pids))]


def spread(d):
    """The rates that don't depend on the men: wides and no-balls, byes, run-outs, and how the balls of an innings are shared by batting place."""
    s = cut(STAGE, d.over)
    bad = d[~d.fair]
    e = bad.tot.clip(1, 7).value_counts(normalize=True).sort_index()
    good = d[d.fair]
    b = good.extras[good.extras > 0].clip(1, 4).value_counts(normalize=True).sort_index()
    out = d[d.W == 1]
    return dict(wide=[round(float(v), 4) for v in (~d.fair).groupby(s).mean()], wideRuns=[[int(k), round(float(v), 4)] for k, v in e.items()],
                bye=round(float((good.extras > 0).mean()), 4), byeRuns=[[int(k), round(float(v), 4)] for k, v in b.items()],
                runOut=[round(float(v), 3) for v in (~out.kind.isin(BOWLERS)).groupby(cut(STAGE, out.over)).mean()],
                share=[round(float(v), 4) for v in d.fair.groupby(d.spot.clip(0, 10)).sum() / d.fair.sum()])


def games(d, m, M, H):
    """The matches the engine is marked on: what it is told, and what happened."""
    k, xi = m.set_index('mk'), M.x.groupby(['mk', 'side']).pid.apply(list)
    day, out = dict(zip(H.m.mk, H.day)), []
    for mk, g in d.groupby('mk', sort=False):
        q = k.loc[mk]
        if not np.isfinite(q.res) or q.res == .5:
            continue
        a = g[g.inn == 0]
        first = 0 if a.bat.iloc[0] == q.t0 else 1
        r = dict(mk=mk, y=int(q.year), lead=round(float(q.lead), 4), res=int(q.res), first=first, full=bool(g.full.iloc[0]),
                 xi=[M.eleven(xi[mk, s][:11], day[mk] - WINDOW * 365.25, day[mk]) for s in (0, 1)])
        if r['full']:
            b, t = g[g.inn == 1], [int(g[g.inn == i].tot.sum()) for i in (0, 1)]
            r['t'], r['w'], r['left'] = t, [int(a.W.sum()), int(b.W.sum())], int(300 - b.fair.sum())
            r['card'] = [[int(z.groupby('striker_id').runs.sum().max()), int(z[z.kind.isin(BOWLERS)].groupby('bowler_id').size().max() if z.kind.isin(BOWLERS).any() else 0)] for z in (a, b)]
        out.append(r)
    return out


def main():
    H, P, *_ = tracked()
    m = matches(H, P)
    d = balls(m)
    b = d[(d.date < f'{rule.BUILT + 1}') & d.full]
    print(b.mk.nunique(), 'matches,', len(b), 'balls to build from')
    T = fit(rows(b[b.fair]))
    print('lead', T['lead'])
    T.update(spread(b), cuts=dict(over=OVERS, stage=STAGE, spot=SPOT, seen=IN, need=NEED, left=LEFT))
    OUT.mkdir(parents=True, exist_ok=True)
    f = OUT / 'engine.json'
    old = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    T['day'] = old.get('day', dict(pitch=.6, innings=.6, stretch=1, bat=0, ball=0))            # set by eternal_check.py --tune
    f.write_text(json.dumps(T, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    G = games(d, m, Men(H), H)
    for name, on in (('build', lambda g: g['y'] <= rule.BUILT), ('test', lambda g: g['y'] >= rule.FROM)):
        (WORK / f'{name}.json').write_text(json.dumps([g for g in G if on(g)]), encoding='utf-8')
        print(name, sum(on(g) for g in G))


if __name__ == '__main__':
    main()
