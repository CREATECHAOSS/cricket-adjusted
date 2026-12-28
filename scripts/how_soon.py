"""How soon can you tell? What a man's first 5, 10, 20 and 50 innings or spells say about the rest of his career.

    python scripts/heavy.py scripts/wins_data.py              # first: .refresh/wins, every man's match since 1877
    python scripts/heavy.py --need 1 scripts/how_soon.py dev  # building careers only
    ... how_soon.py final                                     # later careers. Looked at ONCE
    ... how_soon.py facts                                     # plain counts for the README

THE RULES, written on 28 December 2026 before any model was fitted.

Question. After his first k innings (or spells), k = 5, 10, 20, 50: what will he do in the rest of his career, and how will he end up?
Formats. Tests and ODIs between full members, T20Is as wins_data.py files them, and the IPL. Other T20 leagues are left out: their files begin
in the middle of many careers, so a first innings on file isn't a debut.
Numbers. Batters: average and strike rate. Bowlers: average and runs an over. Each is divided by what was usual in that format over the matches
just before, so eras compare. Test strike rates are left out (balls faced are missing for most Tests before 1970): 15 numbers in all.
Who. At k he has batted at 7.5 or higher on average, or bowled 10, 5 or 2 overs a spell on average (Tests, ODIs, T20s).

Building careers: Tests and ODIs, matches up to the end of 2005. T20Is and IPL, matches up to the end of 2014.
Verdict careers: first match in 2006 or later (T20s 2015 or later), up to the last match on file. Everything the model knows comes from the building years.

The trap. Men who start badly are dropped, so those left after 50 innings started well, partly by luck, and their later average is not a fair sample of
anybody's. So the model is fitted on every innings of every man, the one-Test men too, always forecasting the next innings from those before it. Who gets
that innings was decided by what came before, which the model has seen. Nothing is ever fitted only on men who lasted.

The verdict for each number, on men who played at least 10 more:
1. Its typical miss (the mean of absolute misses, in each man's rest-of-career number) is smaller than both (a) his number so far and (b) the usual
   rest-of-career number for earlier men of his role who got as far as k. All four k together, resampling men: 99% range of both leads above nothing.
2. At no k is the miss more than 2% bigger than the better of the two.
3. Honest ranges: the 80% range holds 72% to 88% of men over all k, and 68% to 92% at every k with 40 men or more; the 50% range holds 42% to 58%.
A k with fewer than 40 men is shown as not judged and counts only in the total.
Also reported, not needed to pass: a rival that pulls everyone towards his role by one amount per k, learnt from building careers.

How he ends up, for each format and each of batting and bowling: gone (fewer than 50 innings or spells), regular (50 or more) or great (50 or more, and a
number among the best 15% of building men with 50). Batting is judged by average in Tests, and by average times strike rate in the shorter formats;
bowling by average, and by average times runs an over. Judged on verdict careers that began at least 8 years before the end, at k = 5, 10 and 20:
4. The three-way log-loss beats the share of earlier men at the same k and format who ended each way: 99% range of the lead above nothing.
5. Said and happened differ by no more than 6 points for each ending, and the 99% range of each miss includes nothing.

The page needs the average to pass for Test batters and at least 8 of the 15 numbers to pass. Numbers and endings that fail are named on the page as
failures, and no forecast is shown for them. Otherwise there is no page and this is written up as a failure.
Changes after this line go in CHANGES.
"""
CHANGES = ['28 December 2026, before the later careers were opened: design frozen. Chosen on building careers only, by rehearsals that stop earlier (Tests from 1970 and 1986, '
           'ODIs from 1990 and 1994, T20s from 2011). Kept: the estimate pulled to what is usual for his role, his age at the start and his side; his other number (runs an over says '
           'something about a bowling average); innings counting half after 12 years; early innings weighted up so that long careers do not decide everything; T20Is and the IPL learning together. '
           'Dropped: equal weight for all years, no growth with experience.',
           '28 December 2026, before the later careers were opened: how T20I and IPL careers end cannot be judged. By the end of 2014 nobody there had an IPL career eight years old, and few '
           'a T20I one, so there is nothing to learn from. No chances of an ending are given for them.']

from collections import defaultdict
import csv
import json
from pathlib import Path
import sys
import zipfile
import io

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

ROOT = Path(__file__).resolve().parent.parent
WINS, OUT = ROOT / '.refresh' / 'wins', ROOT / '.refresh' / 'soon'
KS, MORE, LONG = (5, 10, 20, 50), 10, 50
FORMATS = {'TEST': ('TEST', 'TEST'), 'ODI': ('ODI', 'ODI'), 'T20I': ('T20', 'T20I'), 'IPL': ('T20', 'IPL')}
CUT = {'TEST': '2006', 'ODI': '2006', 'T20I': '2015', 'IPL': '2015'}                 # building careers end here, verdict careers start here
SPELL = {'TEST': 60, 'ODI': 30, 'T20I': 12, 'IPL': 12}
WINDOW = {'TEST': 40, 'ODI': 80, 'T20I': 60, 'IPL': 60}                              # matches that set what is usual
NUMBERS = [(f, j, n) for f in FORMATS for j, ns in (('bat', ('average', 'rate')), ('bowl', ('average', 'rate'))) for n in ns if (f, j, n) != ('TEST', 'bat', 'rate')]


def born():
    """{player id: birth date in decimal years}, from the scorecard archives already on this machine."""
    sys.path.insert(0, str(ROOT / 'scripts'))
    from every_ball import root
    dec = lambda t: int(t[:4]) + (int(t[5:7]) - 1) / 12 + int(t[8:10]) / 365
    out = {}
    for z in ('archive (2).zip', 'archive (3).zip'):
        with zipfile.ZipFile(Path(root()) / 'historical' / z) as a, a.open('players_info.csv') as f:
            for r in csv.DictReader(io.TextIOWrapper(f, 'utf-8')):
                if r['dob'] and r['gender'] == 'M':
                    out[f'k:{int(float(r["player_id"]))}'] = dec(r['dob'])
    return out


def usual(m, d, num, den, w):
    """What was usual over the last w matches before each one: sum of num over sum of den. The first matches of all share the first window."""
    s = d.groupby('mk')[[num, den]].sum().reindex(m.index).fillna(0).cumsum()
    lag = s.shift(w).fillna(0)
    r = ((s - lag)[num] / (s - lag)[den]).shift(1)
    first = s[num].iloc[w - 1] / s[den].iloc[w - 1]
    r.iloc[:w] = first
    return r


def table(fmt, job):
    """One row an innings or spell, in order: x and d (the number is sum x / sum d) for the average and for the rate, already divided by what was usual."""
    name, comp = FORMATS[fmt]
    m = pd.read_parquet(WINS / f'{name}_match.parquet')
    m = m[m.comp == comp].sort_values(['date', 'mk']).set_index('mk')
    d = pd.read_parquet(WINS / f'{name}_{job}.parquet')
    d = d[d.mk.isin(m.index)].copy()
    if job == 'bowl':
        d = d[d.balls > 0]
        d['x'], d['d'], role = d.conc.astype(float), d.wkts.astype(float), d.balls.astype(float)
        top = d
    else:
        d['x'], d['d'], role = d.runs.astype(float), d.outs.astype(float), d.pos.astype(float)
        top = d[d.pos <= 7]
    d['role'] = role
    d['u'] = d.mk.map(usual(m, top, 'x', 'd', WINDOW[fmt]))
    d['raw'] = d.x
    d['x'] = d.x / d.u
    if (fmt, job, 'rate') in NUMBERS:                                    # runs a ball: against the same overs of an innings in T20
        run = 'runs' if job == 'bat' else 'conc'
        d['par'] = (d.pr if name == 'T20' else d.balls).astype(float).fillna(0)
        v = d.mk.map(usual(m, d.assign(r=d[run].astype(float)), 'r', 'par', WINDOW[fmt]))
        d['rx'], d['rd'] = d[run].astype(float), d.par * v
        d.loc[~(d.rd > 0), ['rx', 'rd']] = 0.
    d['date'] = d.mk.map(m.date)
    t = np.where(d.side == 0, d.mk.map(m.t0), d.mk.map(m.t1))
    d['team'] = t
    d = d.sort_values(['pid', 'date', 'mk', 'inn']).reset_index(drop=True)
    d['j'] = d.groupby('pid').cumcount()
    d['first'] = d.groupby('pid').date.transform('min')
    b = born()
    yr = d['first'].str[:4].astype(int) + d['first'].str[5:7].astype(int) / 12
    age = yr - d.pid.map(b)
    d['age'] = age.where(age.between(14, 45))
    g = d.groupby('pid')
    for c in ('x', 'd', 'role') + (('rx', 'rd') if 'rx' in d else ()):
        d['c' + c] = g[c].cumsum() - d[c]                                # before this innings
    # his side: how it batted or bowled over its last 20 matches or so, before this one, against what was usual
    q = d.groupby(['team', 'mk']).agg(date=('date', 'first'), x=('x', 'sum'), d=('d', 'sum')).reset_index().sort_values(['date', 'mk'])
    g2 = q.groupby('team')
    for c in 'xd':
        q['s' + c] = g2[c].transform(lambda v: v.shift(1).rolling(20, min_periods=1).sum()).fillna(0)
    q['side'] = np.log((q.sx + 100) / (q.sd + 100))
    d = d.merge(q[['team', 'mk', 'side']].rename(columns={'side': 'ts'}), on=['team', 'mk'], how='left').sort_values(['pid', 'j']).reset_index(drop=True)
    # how much his side plays (matches in the three years before) and how often he is picked (his side's matches since his first)
    count = {}
    for t0, g3 in pd.concat([m[['date', c]].rename(columns={c: 'team'}) for c in ('t0', 't1')]).groupby('team'):
        count[t0] = np.sort(pd.to_datetime(g3.date).to_numpy())
    day, start = pd.to_datetime(d.date).to_numpy(), pd.to_datetime(d['first']).to_numpy()
    d['pace'], d['since'] = 0., 0.
    for t0, c in count.items():
        i = (d.team == t0).to_numpy()
        now = np.searchsorted(c, day[i])
        d.loc[i, 'pace'] = now - np.searchsorted(c, day[i] - np.timedelta64(1096, 'D'))
        d.loc[i, 'since'] = now - np.searchsorted(c, start[i])
    d['fmt'] = fmt
    d['crole'] = np.where(d.j > 0, d.crole / d.j.clip(lower=1), d.role)
    return d


OTHER = {'TEST': .5, 'ODI': .8, 'T20I': 1.2, 'IPL': 1.2}                         # runs a ball, about: rates are counted in runs
EXTRA = dict(side=True, other=True, kin=True, grow=True, old=12, early=10)


def shape(r, job, fmt, which='average'):
    """What the model knows of a man besides his figures: his role so far and his age at the start."""
    if job == 'bat':
        s = [np.minimum(r.crole, 3.5), np.clip(r.crole - 3.5, 0, 3.5), np.clip(r.crole - 7, 0, 5)]
    else:
        q = r.crole / r.fmt.map(SPELL)
        s = [np.minimum(q, 1), np.clip(q - 1, 0, 2)]
    a = ((r.age - 24) / 5).clip(-1.6, 2)
    more = []
    if EXTRA['side']:
        more.append(r.ts)
    if EXTRA['other'] and 'crx' in r:                                    # his other number so far, pulled well in
        more.append(np.log((r.crx + 200 * OTHER[r.fmt.iloc[0]]) / (r.crd + 200 * OTHER[r.fmt.iloc[0]])) * 3 if which == 'average' else np.log((r.cx + 15) / (r.cd + 15)))
    if r.fmt.nunique() > 1 or fmt in ('T20I', 'IPL'):
        more.append((r.fmt == 'IPL') * 1.)
    return np.column_stack([np.ones(len(r)), *s, a.fillna(0), a.isna(), *more]).astype(float)


class Number:
    """so-far figure pulled to his role's: est = usual(role, age) x growth(j) x ((A + x) / (A + d)), one step ahead over every innings of every man."""

    def __init__(self, d, fmt, job, which):
        self.fmt, self.job, self.X, self.D = fmt, job, *(('x', 'd') if which == 'average' else ('rx', 'rd'))
        self.which = which
        z, x, w = shape(d, job, fmt, which), d[self.X].to_numpy(), d[self.D].to_numpy()
        cx, cd, j = d['c' + self.X].to_numpy(), d['c' + self.D].to_numpy(), d.j.to_numpy()
        self.scale = 1. if which == 'average' else 1 / np.mean(w[w > 0])
        lj = np.log1p(np.minimum(j, 60)) / 4 * EXTRA['grow']
        yr = d.date.str[:4].astype(int).to_numpy()
        v = .5 ** ((yr.max() - yr) / EXTRA['old']) if EXTRA['old'] else np.ones(len(d))
        v = v / (j + EXTRA['early']) if EXTRA['early'] else v            # so the 5th innings counts for as much as the 50th, in all; j is known beforehand
        v = v / v.mean()

        def loss(p):
            m = np.exp(np.clip(z @ p[:-3], -3, 3))
            e = np.maximum(self.pull(m, cx, cd, p) * np.exp(p[-1] * lj), 1e-3)
            # average: wickets are chances per run, so men not out count properly; rate: runs are counts
            q = (w * np.log(e) + x / e) if which == 'average' else (e * w - x * np.log(e))
            return (q * v).mean() + 1e-4 * (p[1:-3] ** 2).sum()
        p0 = np.r_[np.zeros(z.shape[1]), np.log(15. if which == 'average' else 100 / self.scale / 5), 0., 0.]
        self.p = minimize(loss, p0, method='BFGS', options=dict(maxiter=400)).x

    def pull(self, m, cx, cd, p):
        a = np.exp(np.clip(p[-3], -3, 12))
        g = 1 / (1 + np.exp(-p[-2] - 2))                                   # skill itself moves on: even a long record isn't believed whole
        w = g * cd / (cd + a)
        return m * (1 - w) + w * np.where(cd > 0, cx / np.maximum(cd, 1e-9), m)

    def usual(self, r):
        return np.exp(np.clip(shape(r, self.job, self.fmt, self.which) @ self.p[:-3], -3, 3))

    def say(self, r):
        cd, cx = r['c' + self.D].to_numpy(), r['c' + self.X].to_numpy()
        return self.pull(self.usual(r), cx, cd, self.p) * np.exp(self.p[-1] * EXTRA['grow'] * np.log1p(np.minimum(r.j, 60)) / 4)

    def belief(self, r):
        cd = r['c' + self.D].to_numpy()
        return cd / (cd + np.exp(self.p[-3])) / (1 + np.exp(-self.p[-2] - 2))


def at(d, k):
    """Each man after k innings: one row, with what he went on to do."""
    r = d[d.j == k].copy()
    t = d[d.j >= k].groupby('pid')
    r['more'] = r.pid.map(t.size())
    for c in ('x', 'd') + (('rx', 'rd') if 'rx' in d else ()):
        r['f' + c] = r.pid.map(t[c].sum())
    r['k'] = k
    return r


def roles(r, fmt, job):
    return r[r.crole <= 7.5] if job == 'bat' else r[r.crole >= r.fmt.map(SPELL)]


def lasted(d, fmt, job, ks=KS):
    return pd.concat([roles(at(d, k), fmt, job).query('more >= @MORE') for k in ks], ignore_index=True)


class Judge:
    """A Number with its range, and the rivals, all from the building careers."""

    def __init__(self, d, fmt, job, which):
        self.n = n = Number(d, fmt, job, which)
        r = lasted(d, fmt, job, (5, 10, 15, 20, 30, 40, 50, 70))
        r = r[r['f' + n.D] > 0]
        e, y = np.log(n.say(r)), np.log(np.maximum(r['f' + n.X] / r['f' + n.D], .02))
        # men who play on do a little better than those let go: how much is learnt here, on the building years
        ex = self.width(r)
        w = 1 / r.groupby('pid').pid.transform('size').to_numpy()

        def loss(p):
            v = ex @ np.exp(np.clip(p[:3], -12, 5))
            return (w * (np.log(v) + (y - e - p[3]) ** 2 / v)).sum() / 2 + .01 * (p[:3] + 3).clip(-9, 0).sum() * 0
        self.p = minimize(loss, [0., 0., -4., 0.], method='Nelder-Mead', options=dict(maxiter=4000, maxfev=4000, xatol=1e-4, fatol=1e-4)).x
        s = lasted(d, fmt, job)
        s = s[s['f' + n.D] > 0]
        s['y'] = s['f' + n.X] / s['f' + n.D]
        self.role = {}
        self.simple = {}
        for k in KS:
            q = s[s.k == k]
            if len(q) >= 25:                                               # the usual rest of a career for his role, among men who got as far
                z = self.zed(q)
                self.role[k] = np.linalg.lstsq(z, q.y, rcond=None)[0]
                m, f = z @ self.role[k], self.sofar(q)
                self.simple[k] = float(np.clip(((q.y - m) * (f - m)).sum() / ((f - m) ** 2).sum(), 0, 1))

    def zed(self, r):
        c = r.crole / (1 if self.n.job == 'bat' else r.fmt.map(SPELL))
        return np.column_stack([np.ones(len(r)), c, c ** 2]).astype(float)

    def width(self, r):
        n = self.n
        per = (r['c' + n.D] + r.j.mean() * 0 + 3 * (r['f' + n.D].sum() / r.more.sum())) / (r.j + 3)       # chances an innings, as known at k
        return np.column_stack([1 / np.maximum(per * r.more, .5) * (1 if n.which == 'average' else 1 / n.scale),
                                1 / (np.exp(n.p[-3]) + r['c' + n.D]) * (1 if n.which == 'average' else 1 / n.scale), np.ones(len(r))])

    def sofar(self, r):
        n = self.n
        d = r['c' + n.D].to_numpy()
        return np.where(d > 0, r['c' + n.X] / np.maximum(d, 1e-9), np.maximum(r['c' + n.X], self.n.usual(r)))

    def say(self, r):
        return self.n.say(r) * np.exp(self.p[3]), np.sqrt(self.width(r) @ np.exp(np.clip(self.p[:3], -12, 5)))

    def rivals(self, r):
        out = np.full((len(r), 3), np.nan)
        for k in self.role:
            i = (r.k == k).to_numpy()
            m, f = self.zed(r[i]) @ self.role[k], self.sofar(r[i])
            out[i] = np.column_stack([f, m, m + self.simple[k] * (f - m)])
        return out


def resample(pid, v, n=4000, q=(.5, 99.5), seed=1):
    """Mean of each column of v, resampling men."""
    _, g = np.unique(pid, return_inverse=True)
    s, c = np.stack([np.bincount(g, x) for x in v.T], 1), np.bincount(g)
    w = np.random.default_rng(seed).multinomial(len(c), np.full(len(c), 1 / len(c)), n)
    b = (w @ s) / (w @ c)[:, None]
    return np.column_stack([v.mean(0), *np.percentile(b, q, axis=0)])


def verdict(J, r):
    r = r[(r['f' + J.n.D] > 0) & r.k.isin(J.role)].reset_index(drop=True)
    y = (r['f' + J.n.X] / r['f' + J.n.D]).to_numpy()
    e, s = J.say(r)
    miss = np.abs(np.column_stack([e, J.rivals(r)]) - y[:, None])
    z = (np.log(np.maximum(y, .02)) - np.log(e)) / s
    lead = resample(r.pid, miss[:, 1:] - miss[:, :1])
    in80, in50 = np.abs(z) < norm.ppf(.9), np.abs(z) < norm.ppf(.75)
    by = {}
    for k in KS:
        i = (r.k == k).to_numpy()
        if i.sum():
            by[k] = dict(n=int(i.sum()), miss=[round(float(x), 4) for x in miss[i].mean(0)], in80=round(100 * float(in80[i].mean()), 1), high=round(100 * float((z[i] > 0).mean()), 1))
    big = {k: v for k, v in by.items() if v['n'] >= 40}
    rules = [bool((lead[:2, 1] > 0).all()), all(v['miss'][0] <= 1.02 * min(v['miss'][1:3]) for v in big.values()),
             bool(72 <= 100 * in80.mean() <= 88 and 42 <= 100 * in50.mean() <= 58 and all(68 <= v['in80'] <= 92 for v in big.values()))]
    return dict(men=int(r.pid.nunique()), rows=len(r), miss=[round(float(x), 4) for x in miss.mean(0)], lead=[[round(float(x), 4) for x in v] for v in lead],
                in80=round(100 * float(in80.mean()), 1), in50=round(100 * float(in50.mean()), 1), by=by, rules=rules, passed=all(rules))


def show(name, v):
    print(f"{'PASS' if v['passed'] else 'fail'} {name:18} men {v['men']:3} miss us/sofar/role/simple {v['miss']} leads {[v['lead'][i][:2] for i in range(3)]} in80 {v['in80']} in50 {v['in50']} {v['rules']}")
    print('     ', ' | '.join(f"{k}: n{b['n']} {b['miss']} {b['in80']} hi{b['high']}" for k, b in v['by'].items()))


RIDGE = 8.
GREAT, KNOWN, ENDINGS = 15, 8, ('gone', 'regular', 'great')


def index(r, fmt, job, pre):
    """The number a career is ranked by, higher is better: average, times runs a ball in the shorter formats; for bowlers one over that."""
    v = r[pre + 'x'] / r[pre + 'd'].clip(lower=.5)
    if fmt != 'TEST':
        v = v * r[pre + 'rx'] / r[pre + 'rd'].clip(lower=1)
    return v if job == 'bat' else 1 / v.clip(lower=1e-6)


def finished(d, until):
    """Every man whose first match was KNOWN years before the end: his innings in all and his index."""
    t = d.groupby('pid').agg(first=('first', 'first'), n=('j', 'size'), **{c: (c, 'sum') for c in ('x', 'd', 'rx', 'rd') if c in d})
    t = t[t['first'].str[:4].astype(int) + KNOWN <= int(until[:4])]
    fmt = d.fmt.iloc[0]
    t['index'] = index(t, fmt, 'bat', '')
    return t


class Ending:
    """Two steps: does he get to 50, and if so is he one of the best. Both read the fair estimate, how sure it is, his age, his role and his side."""

    def __init__(self, d, fmt, job, until, judges):
        self.fmt, self.job, self.J = fmt, job, judges
        r = self.rows(d, until)
        t = finished(d, until)
        ix = t['index'] if job == 'bat' else 1 / t['index']
        self.bar = float(np.percentile(ix[t.n >= LONG], 100 - GREAT))
        y = self.ends(r, d, until)
        w = .5 ** ((r['first'].str[:4].astype(int).max() - r['first'].str[:4].astype(int)) / 25).to_numpy()
        z = self.zed(r)
        self.mu, self.sd = z.mean(0), z.std(0) + 1e-9
        self.a = self.fit(z, (y > 0) * 1., w)
        self.b = self.fit(z[y > 0], (y[y > 0] == 2) * 1., w[y > 0])
        self.base = {k: np.bincount(y[(r.k == k).to_numpy()], minlength=3) / (r.k == k).sum() for k in KS[:3]}

    def rows(self, d, until):
        r = pd.concat([roles(at(d, k), self.fmt, self.job) for k in KS[:3]], ignore_index=True)
        return r[r['first'].str[:4].astype(int) + KNOWN <= int(until[:4])].reset_index(drop=True)

    def ends(self, r, d, until):
        t = finished(d, until)
        ix = t['index'] if self.job == 'bat' else 1 / t['index']
        e = np.where(t.n < LONG, 0, np.where(ix >= self.bar, 2, 1))
        return r.pid.map(pd.Series(e, t.index)).to_numpy()

    def zed(self, r):
        s = 0
        for J in self.J:
            s = s + np.log(J.n.say(r)) * (1 if self.job == 'bat' else -1)
        lk = np.log(r.k / 10)
        A = shape(r, self.job, self.fmt)[:, 1:]
        base = sum(np.log(J.n.usual(r)) for J in self.J) * (1 if self.job == 'bat' else -1)
        return np.column_stack([s, s * lk, lk, lk ** 2, base, A[:, :(3 if self.job == 'bat' else 2) + 2], r.ts, np.log(r.pace + 3), np.log((r.k + 2) / (r.since + 3)).clip(-2, 1)])

    def fit(self, z, y, w):
        x = np.column_stack([np.ones(len(z)), (z - self.mu) / self.sd])
        f = lambda p: (w * np.logaddexp(0, -(2 * y - 1) * (x @ p))).sum() + RIDGE * (p[1:] ** 2).sum()
        return minimize(f, np.zeros(x.shape[1]), method='BFGS').x

    def say(self, r):
        x = np.column_stack([np.ones(len(r)), (self.zed(r) - self.mu) / self.sd])
        on, top = 1 / (1 + np.exp(-x @ self.a)), 1 / (1 + np.exp(-x @ self.b))
        return np.column_stack([1 - on, on * (1 - top), on * top])


def endings(E, d, until, first):
    r = E.rows(d[d['first'] >= first], until)
    y, P = E.ends(r, d, until), E.say(r)
    B = np.array([E.base[k] for k in r.k])
    i = np.arange(len(r))
    lead = resample(r.pid, (np.log(P[i, y]) - np.log(np.maximum(B[i, y], .002)))[:, None])[0]
    miss = resample(r.pid, 100 * (np.eye(3)[y] - P))
    rules = [bool(lead[1] > 0), bool((np.abs(miss[:, 0]) <= 6).all() and (miss[:, 1] <= 0).all() and (miss[:, 2] >= 0).all())]
    return dict(men=int(r.pid.nunique()), rows=len(r), loss=round(float(-np.log(P[i, y]).mean()), 4), base=round(float(-np.log(np.maximum(B[i, y], .002)).mean()), 4),
                lead=[round(float(x), 4) for x in lead], said=[round(100 * float(x), 1) for x in P.mean(0)], was=[round(100 * float((y == e).mean()), 1) for e in range(3)],
                miss=[[round(float(x), 1) for x in v] for v in miss], rules=rules, passed=all(rules))


def models(T, before):
    """Everything learnt from innings before the given dates: {(format, job, number): Judge}, {(format, job): Ending}."""
    J = {(f, j, w): Judge(building(T[j], f, before[f]), f, j, w) for f, j, w in NUMBERS}
    E = {(f, j): Ending(building(T[j], f, before[f]), f, j, before[f], [J[k] for k in J if k[:2] == (f, j)]) for f in ('TEST', 'ODI') for j in ('bat', 'bowl')}
    return J, E


def tables():
    return {j: {f: table(f, j) for f in FORMATS} for j in ('bat', 'bowl')}


def final():
    T = tables()
    J, E = models(T, CUT)
    out = dict(numbers={}, endings={}, bars={})
    for (f, j, w), judge in J.items():
        d = T[j][f]
        v = verdict(judge, lasted(d[d['first'] >= CUT[f]], f, j))
        out['numbers'][f'{f} {j} {w}'] = v
        show(f'{f} {j} {w}', v)
    for (f, j), e in E.items():
        d = T[j][f]
        out['endings'][f'{f} {j}'] = v = endings(e, d.assign(pid=d.pid + f[0]), d.date.max(), CUT[f])
        out['bars'][f'{f} {j}'] = round(e.bar, 3)
        print(f, j, v)
    n = sum(v['passed'] for v in out['numbers'].values())
    out['passed'] = bool(out['numbers']['TEST bat average']['passed'] and n >= 8)
    print(n, 'of 15 numbers pass; page:', out['passed'])
    (OUT / 'final.json').write_text(json.dumps(out, indent=1))


DEV = {'TEST': ('1986', '2006'), 'ODI': ('1994', '2006'), 'T20I': ('2011', '2015'), 'IPL': ('2011', '2015')}      # a dress rehearsal inside the building years


def building(tables, fmt, before):
    """The innings a model may learn from. T20Is and the IPL learn together: neither has many careers of its own yet."""
    kin = ['T20I', 'IPL'] if EXTRA['kin'] and fmt in ('T20I', 'IPL') else [fmt]
    d = pd.concat([tables[f][tables[f].date < before] for f in kin], ignore_index=True)
    d['pid'] = d.pid + d.fmt.str[0]
    return d


def dev_ends():
    for fmt in ('TEST', 'ODI'):
        for job in ('bat', 'bowl'):
            d, (a, _) = table(fmt, job), DEV[fmt]
            d, until = d[d.date < CUT[fmt]], CUT[fmt]
            b = building({fmt: d}, fmt, a)
            J = [Judge(b, fmt, job, w) for f, j, w in NUMBERS if (f, j) == (fmt, job) and (w == 'average' or fmt != 'TEST')]
            E = Ending(b, fmt, job, a, J)
            print(fmt, job, 'bar', round(E.bar, 3), 'base', {k: v.round(2) for k, v in E.base.items()}, endings(E, d.assign(pid=d.pid + fmt[0]), until, a))


def dev(only=()):
    T = tables()
    for fmt, job, which in NUMBERS:
        if only and fmt not in only:
            continue
        d = T[job][fmt]
        d = d[d.date < CUT[fmt]]
        a, b = DEV[fmt]
        J = Judge(building(T[job], fmt, a), fmt, job, which)
        show(f'{fmt} {job} {which}', verdict(J, lasted(d[d['first'] >= a], fmt, job)))
        print('      p', np.round(J.n.p, 2), 'width', np.round(J.p, 2), 'simple', {k: round(v, 2) for k, v in J.simple.items()})


def facts():
    """Two plain counts for the README, no model: how men who were kept had started, and what became of the best and worst starts."""
    for f, j in (('TEST', 'bat'), ('ODI', 'bat'), ('TEST', 'bowl')):
        d = table(f, j)
        d = d[d['first'] >= '1946']
        n = d.groupby('pid').j.transform('size')
        r = roles(at(d, 10), f, j)
        for lo, hi in ((0, 20), (20, 50), (50, 999)):
            q = d[(n >= lo) & (n < hi) & d.pid.isin(r.pid)]
            a, b = q[q.j < 10], q[q.j >= 10]
            print(f, j, f'{lo}-{hi} innings: {q.pid.nunique()} men, first ten {a.x.sum() / a.d.sum():.2f}, after {b.x.sum() / b.d.sum():.2f}')
        r = r[r.more >= MORE]
        a = r.cx / r.cd.clip(lower=1)
        for name, s in (('highest quarter of starts', r[a >= a.quantile(.75)]), ('lowest', r[a <= a.quantile(.25)])):
            print('   kept on,', name, len(s), f'men: first ten {s.cx.sum() / s.cd.sum():.2f}, rest {s.fx.sum() / s.fd.sum():.2f}')


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    {'dev': lambda: dev(sys.argv[2:]), 'ends': dev_ends, 'final': final, 'facts': facts}[sys.argv[1]]()
