"""Perfect Innings, step 5: is the plan any good on seasons it never saw?

    python scripts/heavy.py --need 2.5 scripts/perfect_test.py T20 WORK 2022
    python scripts/heavy.py --need 2.5 scripts/perfect_test.py ODI WORK 2022

The rule, written on 27 December 2026 before this was run on any match from 2022 on. Everything fitted (the trade between risk and runs,
the solver's tables, how far luck moves a chase) comes from matches before 2022, and is judged on 2022 to 2026. A format's chases or
first innings are published only if every test that bears on them passes. An interval is 90%, from resampling whole matches or errors
clustered by match.

  1 curve   In the judged seasons alone, clean reasons to attack (target, rain, time) must give a trade whose interval is above 0; and
            in chases whose target was moved by luck, runs AND wickets must be better foretold by the old curve than by a flat one
            (nothing changes), ball by ball, each with an interval above 0. For chases and first innings.
  2 plan    Do sides that bat closer to the plan do better than strength, venue and state would expect? A side's own choice can't answer
            that, because choosing to attack goes with an easy day. So use sides pushed towards or away from the plan by luck: the last
            overs of the first innings move the target. The plan says what that push is worth in each state, in runs less the price of
            wickets (worth more with wickets in hand, less than nothing with seven down). Runs less wickets actually made, over players'
            records, ground, season and state, must rise with it: the slope's interval must be above 0. 1 is a perfect plan. For chases.
  3 tail    The same for first innings, where the push is a better or worse tail still to come. For first innings.
  4 level   From the score at the end of each over, the solver must foretell the final total (first innings) with a smaller squared error
            than the average runs still to come at that point, and the winner (chases) with a lower log loss than a plain logistic on
            runs needed, balls left and wickets. For each its own.
  5 direct  Reported, not a condition: attack read off half the balls of an innings against the value of the other half. On the
            seasons before 2022 it had no power in T20 (slope 0.3 ± 1.1) and pointed the wrong way in ODIs (-0.7 ± 0.25), because
            sides hardly differ from day to day in how much risk they take, and what does differ is mostly how easy the day is.

Result, 27 December 2026: T20 passed 1's trade and runs, 2 (1.09 ± 0.23), 3 (2.58 ± 0.84) and both halves of 4, but NOT the wickets half
of 1 (interval -0.00035 to +0.00111 a ball), so by this rule neither T20 innings is published. ODIs failed 1 and the chases' half of 4.

The wickets half was badly built. It fails on the very seasons it was fitted on (-0.0001 to +0.0011), so no true model could pass: one
size of push, measured in overs 7 to 16, was used for the whole chase, though luck moves the first and the last overs half as much. That
should have been checked before the run. Matches already judged can't be judged again with a mended test, so:

The second rule, written on 27 December 2026 before any of these matches was looked at. `python scripts/perfect_test.py T20 WORK 2022 --second`
judges the same T20 plan, fitted before 2022 as before, on the men's T20 internationals with at least one associate side (about 2,500, in
no other file of this project; the T20A step of perfect_data.py). Tests 1 to 4 as above with one change: the push is measured on the old
seasons for overs 1-6, 7-11, 12-16 and 17-20 apart. On the old seasons the mended wickets half gives +0.0006 to +0.0014. T20 chases are published
only if tests 1, 2 and the chases' half of 4 all pass here too, first innings only if 1, 3 and their half of 4 do; and the page and the
README must say that the first rule was failed.

Result, 27 December 2026: FAILED. Chasers with a bigger target took more risk but made no more runs (1), and the plan's slope was
-0.23 ± 0.29 (2). Test 3 (4.03 ± 1.18) and both halves of 4 passed. Nothing is published. perfect_placebo.py, run afterwards, says why the
push may have been no luck there: chasers who faced a bigger one were weaker in their other matches too.

The third and last rule, for matches not yet played: once 1,500 full-length chases from 1 January 2027 on are on file (about the end of
2029), run `python scripts/perfect_test.py T20 WORK 2022 --second --since 2027` once. The numbers are frozen in
data/forecasts/perfect_innings.json. Publishing needs the same tests as the second rule.

Before 2022, where all this was worked out, test 2 gave 0.88 ± 0.18 (standard error) in T20 and 0.55 ± 0.37 in ODIs, and test 3
0.60 ± 0.73 and -1.6 ± 1.0. ODIs have a quarter of the judged balls, so they are likely to fail for want of matches.
"""
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from perfect_plan import BEST_DAY, EASE, RUNS, STEPS, Plan, chase_policy, chasing, contrast, easier, settings
from perfect_trade import Trade, pool

warnings.filterwarnings('ignore', category=FutureWarning)
W = 5
FROZEN = Path(__file__).resolve().parent.parent / 'data' / 'forecasts' / 'perfect_innings.json'


def luck_of(f, g):
    """Runs the first side made in its last overs beyond what its score before them says, in tens. By match."""
    cut = 16 if g == 'T20' else 42
    q = f[(f.inn == 0) & (f.over < cut)].groupby('m').agg(s=('runs', 'sum'), w=('fell', 'sum'), first=('first', 'first'), y=('year', 'first'))
    q = q[q['first'] > 0]
    X = np.c_[q.s, q.s**2 / 100, q.w, q.w**2, q.s * q.w / 10, q.y - 2015, np.ones(len(q))]
    q['luck'] = (q['first'] - X @ np.linalg.lstsq(X, q['first'], rcond=None)[0]) / 10
    return q


def numbers(g, work, judged):
    """What the old seasons say: the trade, and how far a push of 10 runs (k) or a tail 0.1 runs a ball better (kt) moves the log odds of a wicket."""
    old = json.loads((work / f'{g}_trade_{judged}.json').read_text())
    shift = lambda keep: float(np.mean([x['d_risk'] / x['risk'] / (1 - x['risk']) for x in old['rows'] if keep(x)]))
    return dict(power=old['clean']['power'], ends=old['clean']['ends'], k=shift(lambda x: x['why'] == 'target' and 'all' in x['where']), kt=shift(lambda x: x['why'] == 'tail'))


class Judge:
    def __init__(self, g, work, judged, frozen=None, since=None):
        self.g, self.J, self.t20, self.since = g, judged, g == 'T20', since or judged
        self.d, self.F = pd.read_parquet(work / f'{g}.parquet'), dict(np.load(work / f'{g}.npz'))
        self.fresh = None                                           # second rule: where the matches never used before are
        x = frozen or numbers(g, work, judged)
        self.power, self.ends, self.k, self.kt = x['power'], x['ends'], x['k'], x['kt']
        self.ks = x.get('ks')                                       # second rule: how far luck moves each part of a chase, from the old seasons
        self.recent = range(judged - (3 if self.t20 else 6), judged)
        self.u = settings(self.d[self.d.year < judged], g, self.recent)
        self.plan = Plan(g, self.u, self.ends, self.power)
        self.usual = self.plan.first('usual')
        self.phases = [0, 6, 11, 16, 20] if self.t20 else [0, 10, 25, 40, 50]

    def part(self, new=True):
        if new and self.fresh:
            return pd.read_parquet(self.fresh / 'T20A.parquet'), dict(np.load(self.fresh / 'T20A.npz'))
        q = (self.d.year >= self.since if new else self.d.year < self.J).to_numpy()
        return self.d[q].reset_index(drop=True), {k: v[q] for k, v in self.F.items()}

    def gain(self, f):
        """What a unit more attack is worth here, in runs less the price of wickets, by the plan; and that price."""
        n = self.u['balls']
        s, b, w = np.digitize(f.bf, STEPS[self.g]), (n - f.left).clip(0, n - 1).to_numpy(), f.down.clip(0, 9).to_numpy()
        P, C = self.u['P'][b // 6, w, s], self.usual['price'][b, w, s, 2]
        r, q = P @ RUNS, P[:, W]
        return r * self.power - q * (1 - q) * C, C, r, q

    def pushes(self, new=True):
        d, F = self.part(new)
        t = Trade(self.g, d, F)
        del d, F
        out = {}
        rows = t.run()
        clean = pool(rows, ['target', 'rain', 'time'])
        out['trade'] = dict(clean=clean, easy=pool(rows, ['easy'], least=0), rows=rows)
        f, n, m = t.d, self.u['balls'], t.d.m.to_numpy()
        gain, C, r, q = self.gain(f)
        L = f.m.map(luck_of(f, self.g).luck).to_numpy('float32')
        ok = ~np.isnan(L) & ((f.inn == 1) & (f.blen == n) & (f.tgt > f.sc)).to_numpy()
        L = np.nan_to_num(L)
        base = [np.c_[gain, gain**2].astype('float32'), t.who, np.nan_to_num(t.F['ven']), self.early(f, t), t.when, t.over, t.down]
        # 1b: old curve against flat, runs and wickets of whole chases
        rest = t.residual(ok, base[1:])
        o, k = f.over.to_numpy(), self.k
        if not new:                                                 # measured here for the second rule
            rows = [t.fit('push', f'k, overs {a+1}-{b}', ok & (o >= a) & (o < b), L, *base[1:]) for a, b in zip(self.phases, self.phases[1:])]
            out['ks'] = {'k': [x['d_risk'] / x['risk'] / (1 - x['risk']) for x in rows]}
            self.ks = out['ks']['k'] if '--second' in sys.argv else None
        if self.ks:
            k = np.array(self.ks)[np.digitize(o, self.phases[1:-1])]
        said = np.stack([self.power * k * L * r, k * L * q * (1 - q)], 1)[ok]
        own = pd.factorize(m[ok])[0]
        by = lambda x: np.stack([np.bincount(own, x[:, c]) for c in (0, 1)], 1)
        better = by(rest**2 - (rest - said)**2)                      # squared error saved a chase, ball by ball
        slope = (said * rest).sum(0) / (said**2).sum(0)
        rng = np.random.default_rng(0)
        boot = np.stack([better[rng.integers(0, len(better), len(better))].mean(0) for _ in range(2000)])
        for c, name in enumerate(('runs', 'wickets')):
            out[f'curve_{name}'] = dict(better=better[:, c].mean().round(5), low=np.quantile(boot[:, c], .05).round(5), high=np.quantile(boot[:, c], .95).round(5),
                                        slope=slope[c].round(3), matches=len(better))
        # 2: the push times what the plan says it is worth
        t.Y[:, 0] = f.runs - C * (f.k == W).to_numpy()
        hi, mid = self.u['over'], (6, 16) if self.t20 else (10, 40)
        o = f.over.to_numpy()
        for name, a, b in (('plan', 0, hi), ('plan_middle', *mid)):
            x = t.fit('push', f'overs {a+1}-{b}', ok & (o >= a) & (o < b), (L * self.k * gain).astype('float32'), *base)
            out[name] = self.slope(x)
        # 3: a better tail to come, first innings
        dep = t.F['depth'] * 10
        ok1 = ~np.isnan(dep) & ((f.inn == 0) & (f.down < 8)).to_numpy() & (o >= mid[0])
        dep, dn = np.nan_to_num(dep), f.down.clip(0, 9).to_numpy()
        dep = dep - (np.bincount(dn[ok1], dep[ok1], 10) / np.maximum(np.bincount(dn[ok1], minlength=10), 1))[dn]
        x = t.fit('tail', f'overs {mid[0]+1}-{hi}', ok1, (dep * self.kt * gain).astype('float32'), base[0], t.who, np.c_[np.nan_to_num(t.F['ven']), t.F['pit']], t.when, t.over, t.down)
        out['tail'] = self.slope(x)
        return out

    @staticmethod
    def slope(x):
        return dict(slope=round(x['d_runs'], 3), se=round(x['d_runs_se'], 3), low=round(x['d_runs'] - 1.645 * x['d_runs_se'], 3), high=round(x['d_runs'] + 1.645 * x['d_runs_se'], 3), balls=x['balls'])

    def early(self, f, t):
        q = luck_of(f, self.g)
        return t.bend(np.nan_to_num(np.c_[f.m.map(q.s), f.m.map(q.w)]).astype('float32'))

    def level(self):
        d, g, n = self.d, self.g, self.u['balls']
        e = self.part()[0]
        end = lambda x: (x.legal % 6 == 0) & (x.legal > 0) & (x.faced == 1)
        out = {}
        # first innings: runs still to come
        a, b = d[d.year.isin(self.recent) & end(d) & (d.inn == 0)], e[end(e) & (e.inn == 0)]
        a, b = (x.drop_duplicates(['m', 'legal']) for x in (a, b))
        usual = (a.final - a.sc).groupby(a.legal).mean()
        s = np.digitize(b.bf, STEPS[g])
        V = self.usual['V'][n - b.legal, b.down.clip(0, 9), s, 1]
        rem = (b.final - b.sc).to_numpy(float)
        out['total'] = self.beats((rem - b.legal.map(usual).to_numpy())**2, (rem - V)**2, b.m.to_numpy())
        out['total'].update(rmse=float(((rem - V)**2).mean()**.5), rmse_simple=float(((rem - b.legal.map(usual))**2).mean()**.5), bias=float((rem - V).mean()))
        # chases: who wins
        from sklearn.linear_model import LogisticRegression
        q = lambda d: end(d) & (d.inn == 1) & (d.blen == n) & (d.winner != '') & (d.tgt > d.sc) & (d.left > 0)
        a, b = (x.drop_duplicates(['m', 'legal']) for x in (d[(d.year < self.J) & q(d)], e[q(e)]))
        X = lambda x: np.c_[(rr := 6 * (x.tgt - x.sc) / x.left).clip(0, 36) / 6, x.left / n, x.down / 5, rr.clip(0, 36) / 6 * x.left / n, x.down / 5 * x.left / n]
        won = lambda x: (x.bat.astype(str) == x.winner.astype(str)).to_numpy()
        simple = LogisticRegression(max_iter=1000).fit(X(a), won(a)).predict_proba(X(b))[:, 1].clip(.003, .997)
        odds = Odds(g, d[d.year < self.J], self.u, self.ends, self.power, self.recent)
        v = odds.of(b).clip(.003, .997)
        y = won(b)
        loss = lambda p: -np.where(y, np.log(p), np.log(1 - p))
        out['winner'] = self.beats(loss(simple), loss(v), b.m.to_numpy())
        out['winner'].update(loss=float(loss(v).mean()), loss_simple=float(loss(simple).mean()),
                             said_won=[(round(float(v[z].mean()), 3), round(float(y[z].mean()), 3), int(z.sum())) for k in range(10) if (z := (v >= k / 10) & (v < (k + 1) / 10)).any()])
        return out

    @staticmethod
    def beats(simple, ours, m):
        c = pd.factorize(m)[0]
        n, x = np.bincount(c), np.bincount(c, simple - ours)
        rng = np.random.default_rng(0)
        boot = [x[j].sum() / n[j].sum() for j in (rng.integers(0, len(n), len(n)) for _ in range(2000))]
        return dict(better=float(x.sum() / n.sum()), low=float(np.quantile(boot, .05)), high=float(np.quantile(boot, .95)), matches=len(n))

    def direct(self, work):
        """Test 5: attack read off alternate balls, against what the other balls were worth."""
        P = np.load(work / f'{self.g}_usual_{self.J}.npy')
        q = ((self.d.year >= self.J) & (self.d.faced == 1)).to_numpy()
        f, P = self.d[q].reset_index(drop=True), P[q].astype(float)
        P /= P.sum(1, keepdims=True)
        con = contrast(self.ends, EASE, P.mean(0))
        R = np.eye(6)[f.k] - P
        s, h = R @ con.T, np.arange(len(f)) % 2
        gain, C, _, _ = self.gain(f)
        net = f.runs.to_numpy() - P @ np.array([0, 1, 2.1, 4, 6, 0]) - C * R[:, W]
        c = pd.factorize(f.i)[0]
        half = lambda x, z: np.bincount(c, x * (h == z))
        n = [half(np.ones(len(f)), z) for z in (0, 1)]
        ok = (n[0] > 10) & (n[1] > 10)
        A = [np.stack([half(s[:, j], z) / np.maximum(n[z], 1) for j in (0, 1)], 1) for z in (0, 1)]
        var = max((A[0][ok, 0] * A[1][ok, 0]).mean(), 0)
        noise = ((A[0][ok, 0] - A[1][ok, 0])**2).mean() / 2
        G = np.r_[tuple((A[z][:, 0] * var / (var + noise) * half(gain, 1 - z))[ok] for z in (0, 1))]
        E = np.r_[tuple(A[z][ok, 1] for z in (0, 1))]
        Y = np.r_[tuple(half(net, 1 - z)[ok] for z in (0, 1))]
        who = np.r_[np.flatnonzero(ok), np.flatnonzero(ok)]
        X = np.c_[G, E, np.ones(len(G))]
        inv = np.linalg.inv(X.T @ X)
        b = inv @ X.T @ Y
        u = np.bincount(who, (X @ inv[0]) * (Y - X @ b))
        return dict(slope=round(b[0], 2), se=round((u @ u)**.5, 2), spread_of_attack=round(var**.5, 3), innings=int(ok.sum()))


class Odds:
    """Chance of winning a chase under usual and best batting, on a ground as easy as the target suggests."""
    def __init__(self, g, d, u, ends, power, recent, most=None):
        self.g, self.grid = g, np.linspace(-.5, .5, 5)
        self.par = float(d[(d.inn == 0) & d.year.isin(recent)].groupby('m').final.first().mean())
        self.most = most or (260 if g == 'T20' else 420)
        table, day = chasing(d, u, g, ends, power), BEST_DAY[g]
        plans = [Plan(g, easier(u, day * z), ends, power) for z in (self.grid if day else [0])]
        self.V = [p.chase(self.most, chase_policy(table, g))['V'] for p in plans]

    def of(self, c):
        x, s, w = (c.tgt - c.sc).clip(0, self.most).to_numpy(), np.digitize(c.bf, STEPS[self.g]), c.down.clip(0, 9).to_numpy()
        at = lambda V: V[c.left, w, s, x].astype(float)
        if len(self.V) == 1:
            return at(self.V[0])
        z = (np.log(c.tgt / self.par).clip(-.5, .5).to_numpy() + .5) / .25
        j = np.clip(z.astype(int), 0, 3)
        return sum(np.where(j == q, 1 - z + j, np.where(j + 1 == q, z - j, 0)) * at(V) for q, V in enumerate(self.V))


def verdict(r):
    up = lambda x: x['low'] > 0
    curve = r['trade']['clean']['power'] - 1.645 * r['trade']['clean']['se'] > 0 and up(r['curve_runs']) and up(r['curve_wickets'])
    return dict(curve=curve, plan=up(r['plan']), tail=up(r['tail']), total=up(r['total']), winner=up(r['winner']),
                chases=curve and up(r['plan']) and up(r['winner']), first_innings=curve and up(r['tail']) and up(r['total']))


if __name__ == '__main__':
    g, work, judged = sys.argv[1], Path(sys.argv[2]), int(sys.argv[3])
    new, second = '--old' not in sys.argv, '--second' in sys.argv
    since = int(sys.argv[sys.argv.index('--since') + 1]) if '--since' in sys.argv else None
    j = Judge(g, work, judged, json.loads(FROZEN.read_text()) if second and new else None, since)
    if new and second and not since:
        j.fresh = work
    r = dict(j.pushes(new), **(j.level() if new else {}))
    if new:
        r['direct'] = j.direct(work) if not second else {}
        r['verdict'] = {k: bool(v) for k, v in verdict(r).items()}
    (work / f'{g}_test_{judged}{"_second" * second if new else "_old"}.json').write_text(json.dumps(r, default=float))
    for k, v in r.items():
        print(k, {a: b for a, b in v.items() if a != 'rows'})
