"""Perfect Innings, step 3: how many more runs does a batter get for taking more risk?

    python scripts/heavy.py --need 2.5 scripts/perfect_trade.py T20 WORK [2022]    # only matches before 2022; default all

How hard a batter tries is not on file, and batters attack more when it is easy to. So the trade is measured through reasons to
attack that have nothing to do with how easy it is that day:
  target    a chase whose target was pushed up or down by the first side's last few overs, beyond what its score before them says
  rain      a chase cut short by rain: the same ten wickets, fewer balls
  time      the innings running out, once the field restrictions have ended
  tail      better or worse batters still to come, for the same number of wickets down
  easy      fewer wickets down: NOT clean (few are down when batting is easy), shown to say how wrong the simple way is
Each gives two numbers for the same balls, extra runs and extra wickets. `power` is the per cent more runs that come with one per cent
more risk (strictly: with the odds of getting out). The standard errors allow for balls of one match being alike.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ENDS = ['dot', 'one', 'two', 'four', 'six', 'wicket']


class Trade:
    def __init__(self, g, d, F):
        live = d.faced.to_numpy() == 1
        self.g, self.d = g, d[live].reset_index(drop=True)
        self.F = F = {k: v[live] for k, v in F.items()}
        d, t20 = self.d, g == 'T20'
        dummies = lambda x: np.eye(int(x.max()) + 1, dtype='float32')[x][:, 1:]
        bend = lambda a: np.nan_to_num(np.c_[a, a**2 / np.nanstd(a, 0)]).astype('float32')
        self.bend = bend
        self.who = np.c_[bend(F['B'][:, 1:6]), bend(F['W'][:, 1:6]), np.log1p(F['nB']), np.log1p(F['nW']),
                         dummies(np.digitize(d.bf, [1, 2, 4, 7, 11, 16, 23, 31, 45] if t20 else [1, 3, 6, 11, 21, 31, 46, 71, 101]))]
        self.when = np.c_[dummies(d.year.to_numpy() - d.year.min()), dummies(d.comp.cat.codes.to_numpy())]
        self.over, self.down = dummies(d.over.to_numpy()), dummies(d.down.clip(0, 8).to_numpy())
        self.Y = np.c_[d.runs, d.k == 5, np.eye(6)[d.k]].astype('float32')
        self.out = []

    def fit(self, why, where, mask, shift, *controls):
        rows, Y, k = np.flatnonzero(mask), self.Y, sum(c.shape[1] for c in controls) + 2
        A, B = np.zeros((k, k)), np.zeros((k, 8))
        def part(r):
            return np.concatenate([shift[r, None], np.ones((len(r), 1), 'float32')] + [c[r] for c in controls], 1).astype('float64')
        cuts = np.array_split(rows, max(1, len(rows) // 60000))
        for r in cuts:
            X = part(r)
            A += X.T @ X
            B += X.T @ Y[r]
        A += np.eye(k) * 1e-6 * len(rows)
        inv = np.linalg.inv(A)
        b, m = inv @ B, self.d.m.to_numpy()
        u = np.zeros((m.max() + 1, 8))
        for r in cuts:
            X = part(r)
            h, e = X @ inv[0], Y[r] - X @ b
            for c in range(8):
                u[:, c] += np.bincount(m[r], h * e[:, c], len(u))
        mean, V = Y[rows].mean(0), u.T @ u
        rel = b[0] / mean                                            # change as a share of the usual
        risk = rel[1] / (1 - mean[1])                                # change in the log odds of a wicket
        J = np.zeros(8)
        J[0], power = 1 / mean[0] / risk, rel[0] / risk
        J[1] = -power / risk / (mean[1] * (1 - mean[1]))
        row = dict(why=why, where=where, balls=len(rows), runs=mean[0], risk=mean[1], d_runs=b[0, 0], d_runs_se=V[0, 0]**.5, d_risk=b[0, 1],
                   d_risk_se=V[1, 1]**.5, a_wicket=b[0, 0] / b[0, 1], power=power, se=(J @ V @ J)**.5, ends=(rel[2:] / risk).round(3).tolist(),
                   strong=abs(b[0, 1]) / V[1, 1]**.5)
        row = {k: (round(float(v), 5) if isinstance(v, (float, np.floating)) else v) for k, v in row.items()}
        self.out.append(row)
        print(f'{why:7s}{where:18s}{len(rows):8d} balls  runs {b[0,0]:+.4f} ± {V[0,0]**.5:.4f}  wickets {b[0,1]:+.5f} ± {V[1,1]**.5:.5f}  runs a wicket '
              f'{row["a_wicket"]:6.1f}  power {power:5.2f} ± {row["se"]:.2f}  ends {(rel[2:] / risk).round(2)}', flush=True)
        return row

    def residual(self, mask, controls):
        """Runs and wickets left over after the controls, for the rows of the mask."""
        rows, k = np.flatnonzero(mask), sum(c.shape[1] for c in controls) + 1
        A, B, cuts = np.zeros((k, k)), np.zeros((k, 2)), np.array_split(rows, max(1, len(rows) // 60000))
        part = lambda r: np.concatenate([np.ones((len(r), 1), 'float32')] + [c[r] for c in controls], 1).astype('float64')
        for r in cuts:
            X = part(r)
            A += X.T @ X
            B += X.T @ self.Y[r, :2]
        b = np.linalg.solve(A + np.eye(k) * 1e-6 * len(rows), B)
        return np.concatenate([self.Y[r, :2] - part(r) @ b for r in cuts])

    def run(self):
        d, F, t20 = self.d, self.F, self.g == 'T20'
        over, inn, full = d.over.to_numpy(), d.inn.to_numpy(), (d.blen == d.blen.max()).to_numpy()
        spans = {'T20': [(0, 6), (6, 11), (11, 16), (16, 20)], 'ODI': [(0, 10), (10, 25), (25, 40), (40, 50)]}[self.g]
        after = spans[1][0]
        within = lambda a, b: (over >= a) & (over < b)
        # target: luck in the first side's last overs, given its score before them
        cut = 16 if t20 else 42
        q = d[(d.inn == 0) & (d.over < cut)].groupby('m').agg(s=('runs', 'sum'), w=('fell', 'sum'), first=('first', 'first'), y=('year', 'first'))
        q = q[q['first'] > 0]
        X = np.c_[q.s, q.s**2 / 100, q.w, q.w**2, q.s * q.w / 10, q.y - 2015, np.ones(len(q))]
        q['luck'] = q['first'] - X @ np.linalg.lstsq(X, q['first'], rcond=None)[0]
        luck = d.m.map(q.luck).to_numpy('float32') / 10
        ok = ~np.isnan(luck) & (inn == 1) & full & (d.tgt - d.sc > 0).to_numpy()
        early = self.bend(np.nan_to_num(np.c_[d.m.map(q.s), d.m.map(q.w)]).astype('float32'))
        ground = np.nan_to_num(F['ven'])
        for a, b in spans[:3] + [(after, spans[2][1])]:
            self.fit('target', f'overs {a+1}-{b}' + ' all' * ((a, b) not in spans), ok & within(a, b), np.nan_to_num(luck), self.who, ground, early, self.when, self.over)
        lost = (d.blen.max() - d.blen).to_numpy('float32') / 60
        pitch = np.c_[ground, F['pit']]
        for a, b in ([(0, 6), (6, 20)] if t20 else [(10, 40)]):
            self.fit('rain', f'overs {a+1}-{b}', (inn == 1) & within(a, b), lost, self.who, pitch, self.when, self.over)
        for n in (0, 1):
            for a, b in spans[1:]:
                self.fit('time', f'inns {n+1} overs {a+1}-{b}', (inn == n) & full & within(a, b), over.astype('float32'), self.who, pitch, self.when)
        depth = np.nan_to_num(F['depth']) * 10
        for n in (0, 1):
            self.fit('tail', f'inns {n+1} overs {after+1}-{spans[-1][1]}', (inn == n) & ~np.isnan(F['depth']) & (over >= after) & (d.down < 7).to_numpy(), depth, self.who, pitch, self.when, self.over, self.down)
        for a, b in spans[1:3]:
            self.fit('easy', f'overs {a+1}-{b}', (inn == 0) & within(a, b), -d.down.to_numpy('float32'), self.who, self.when, self.over)
        return self.out


def pool(rows, whys, least=3):
    """Inverse-variance average, and how much the estimates differ beyond their errors (DerSimonian-Laird)."""
    r = [x for x in rows if x['why'] in whys and x['strong'] > least and 'all' not in x['where']]
    if not r:
        return dict(power=None, se=None, spread=None, ends=None, n=0)
    v, s = np.array([x['power'] for x in r]), np.array([x['se'] for x in r])
    w = s**-2.
    mean = (w * v).sum() / w.sum()
    tau2 = max(0, ((w * (v - mean)**2).sum() - len(r) + 1) / (w.sum() - (w**2).sum() / w.sum())) if len(r) > 1 else 0
    w = 1 / (s**2 + tau2)
    mean = (w * v).sum() / w.sum()
    ends = sum(a * np.array(x['ends']) for a, x in zip(w, r)) / w.sum()
    return dict(power=round(float(mean), 3), se=round(float(w.sum()**-.5), 3), spread=round(float(tau2**.5), 3), ends=ends.round(3).tolist(), n=len(r))


if __name__ == '__main__':
    g, work, before = sys.argv[1], Path(sys.argv[2]), int((sys.argv + ['9999'])[3])
    d, F = pd.read_parquet(work / f'{g}.parquet'), dict(np.load(work / f'{g}.npz'))
    keep = (d.year < before).to_numpy()
    t = Trade(g, d[keep], {k: v[keep] for k, v in F.items()})
    del d, F
    rows = t.run()
    res = dict(rows=rows, **{w: pool(rows, [w]) for w in ('target', 'rain', 'time', 'tail', 'easy')}, clean=pool(rows, ['target', 'rain', 'time']))
    for w, v in res.items():
        if w != 'rows':
            print(w, v)
    (work / f'{g}_trade_{before}.json').write_text(json.dumps(res))
