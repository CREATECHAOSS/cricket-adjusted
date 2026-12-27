"""Myth Lab: run the trials written down in scripts/myth_claims.py.

    python scripts/heavy.py scripts/myths.py look ODI [id ...]       # one part, one format -> .refresh/myths/look_ODI.json
    python scripts/heavy.py scripts/myths.py confirm ODI
    python scripts/myths.py verdicts                                 # all of them -> data/myths/results.json

Every estimate above zero means the belief points the right way. Needs scripts/myth_data.py's tables.
"""
import functools
import json
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from every_ball import FULL_MEMBERS
from myth_claims import CLAIMS
from myth_data import ASIA, OUT

ROOT = Path(__file__).resolve().parent.parent
SENA = {'South Africa', 'England', 'New Zealand', 'Australia'}
PLACE = {'SMA': 'India', 'NTB': 'England', 'MLC': 'USA', 'BBL': 'Australia', 'IPL': 'India', 'BPL': 'Bangladesh', 'LPL': 'Sri Lanka', 'SAT': 'South Africa'}
COPIES = 40


# ------------------------------------------------------------------------------------------------------------------ estimators
def conditions(d, wickets, runs):
    """How much easier or harder the day has been than expected, from the balls before this one and the other innings of the match: a number to
    multiply the expected wicket and runs by. Only earlier balls of the same innings are used. Comparing whole innings instead would be fooled,
    because an innings (or a batter) stops when the wicket falls."""
    out = []
    for (k, a), y, e in ((wickets, d.wkt, d.p_full), (runs, d.runs, d.x_full)):
        y, e = (np.where(d.wide, 0, np.asarray(v, float)) for v in (y, e))
        t = pd.DataFrame({'y': y, 'e': e})
        inn = t.groupby(d.innings.to_numpy())
        now, whole = inn.cumsum() - t, inn.transform('sum')
        rest = t.groupby(d.match.to_numpy()).transform('sum') - whole
        out.append(((k + now.y + a * rest.y) / (k + now.e + a * rest.e)).to_numpy())
    return out


def total(x, g, n):
    return np.bincount(g, weights=x, minlength=n)


def codes(*keys):
    """One whole number per distinct combination of keys, and how many there are."""
    k = np.zeros(len(keys[0]), 'int64')
    for x in keys:
        c = pd.factorize(np.asarray(x))[0]
        k = k * (int(c.max(initial=0)) + 2) + c
    c, u = pd.factorize(k)
    return c, len(u)


def clustered(u, strata, cluster, n):
    """Standard error of a sum of stratum parts, adding up inside a cluster (strata sit inside clusters)."""
    if cluster is None:
        return np.sqrt((u ** 2).sum())
    first = np.zeros(n, 'int64')
    first[strata] = cluster
    return np.sqrt((np.bincount(first, weights=u) ** 2).sum())


def ratio(O, E, on, off, strata, cluster=None):
    """How many times as often it happened in `on` as in `off`, beyond expected, compared inside strata (Mantel-Haenszel)."""
    keep = on | off
    s, n = codes(np.asarray(strata)[keep])
    O, E, a = np.asarray(O, float)[keep], np.asarray(E, float)[keep], np.asarray(on)[keep]
    O1, E1, O0, E0 = total(O * a, s, n), total(E * a, s, n), total(O * ~a, s, n), total(E * ~a, s, n)
    T = np.maximum(E1 + E0, 1e-12)
    A, B = O1 * E0 / T, O0 * E1 / T
    r = A.sum() / B.sum()
    return r, clustered(A - r * B, s, None if cluster is None else codes(np.asarray(cluster)[keep])[0], n) / B.sum()


def gap(y, on, off, strata, cluster=None, w=None):
    """Mean of y in `on` less its mean in `off`, compared inside strata."""
    keep = on | off
    s, n = codes(np.asarray(strata)[keep])
    y, a = np.asarray(y, float)[keep], np.asarray(on)[keep]
    w = np.ones(len(y)) if w is None else np.asarray(w, float)[keep]
    n1, n0 = total(w * a, s, n), total(w * ~a, s, n)
    ok = (n1 > 0) & (n0 > 0)
    W = np.where(ok, n1 * n0 / np.maximum(n1 + n0, 1e-12), 0)
    d = np.where(ok, total(y * w * a, s, n) / np.maximum(n1, 1e-12) - total(y * w * ~a, s, n) / np.maximum(n0, 1e-12), 0)
    est = (W * d).sum() / W.sum()
    return est, clustered(W * (d - est), s, None if cluster is None else codes(np.asarray(cluster)[keep])[0], n) / W.sum()


def sums(f, S):
    """f(column totals) and its standard error, with one row of S per match (delta method)."""
    t = S.sum(0)
    e = f(t)
    g = np.array([(f(t + h) - f(t - h)) / (2 * h.sum()) for h in np.diag(np.maximum(abs(t) * 1e-4, 1e-6))])
    u = S @ g
    return e, np.sqrt((u ** 2).sum() - u.sum() ** 2 / len(u))


def ungrouped(O, E, on, off, m):
    """`ratio` with no strata: a match is one piece."""
    c, n = codes(m)
    return sums(lambda t: t[0] * t[3] / (t[1] * t[2]), np.stack([total(np.asarray(x, float) * k, c, n) for k in (on, off) for x in (O, E)], 1))


def level(y, on, off, m):
    """`gap` with no strata: a match is one piece."""
    c, n = codes(m)
    o = np.ones(len(y))
    return sums(lambda t: t[0] / t[1] - t[2] / t[3], np.stack([total(np.asarray(x, float) * k, c, n) for k in (on, off) for x in (y, o)], 1))


def two(a, b):
    """Difference of two independent means, in points."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    return 100 * (a.mean() - b.mean()), 100 * np.sqrt(spread(a, b) / len(a) + spread(b, a) / len(b))


def spread(a, other):
    """Variance of a. A handful of matches can't show how much results vary (three defeats look like no luck at all), so fewer than 30
    borrow the other group's, if that is wider."""
    return max(a.var(ddof=1), other.var(ddof=1)) if len(a) < 30 else a.var(ddof=1)


def one(a):
    a = np.asarray(a, float)
    return 100 * a.mean(), 100 * a.std(ddof=1) / np.sqrt(len(a))


def ols(X, y, cluster=None):
    """Least squares with errors that allow for clusters."""
    X = np.column_stack([np.ones(len(y)), X])
    G = np.linalg.pinv(X.T @ X)
    b = G @ X.T @ y
    u = X * (y - X @ b)[:, None]
    if cluster is not None:
        c, n = codes(cluster)
        u = np.stack([total(u[:, k], c, n) for k in range(u.shape[1])], 1)
    return b, G @ (u.T @ u) @ G


def logistic(X, y):
    b = np.zeros(X.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-X @ b))
        b += np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(len(b)), X.T @ (y - p))
    return b


def z(x):
    return (x - np.nanmean(x)) / np.nanstd(x)


# ------------------------------------------------------------------------------------------------------------------- the court
class Court:
    """One format and one part of its matches."""

    def __init__(self, fmt, part):
        self.fmt, self.part = fmt, part
        self.all = pd.read_parquet(OUT / 'matches.parquet')
        self.all = self.all[self.all.fmt == fmt].reset_index(drop=True)

    @functools.cached_property
    def d(self):
        return self.balls(self.part)

    @functools.cached_property
    def fresh(self):
        return self.balls('fresh')

    def balls(self, part):
        d = pd.read_parquet(OUT / f'{self.fmt}_{part}.parquet')
        for c, v in pd.read_parquet(OUT / f'{self.fmt}_{part}_set.parquet').items():             # the settled expectations take the place of the raw ones
            d[c] = v
        d['live'] = ~d.wide
        b = d.bowls
        d['pace'], d['spin'], d['left_pace'], d['wrist'], d['finger'] = b.isin([1, 2]), b >= 3, b == 1, b.isin([3, 5]), b.isin([4, 6])
        d['right_hand'], d['left_hand'] = d.hand == 2, d.hand == 1
        known = (d.hand > 0) & d.spin
        leaves = ((d.hand == 2) & b.isin([4, 5])) | ((d.hand == 1) & b.isin([3, 6]))
        d['away'], d['into'] = known & leaves, known & ~leaves
        both = (d.hand > 0) & (d.hand_non > 0)
        d['mixed'], d['same_hand'] = both & (d.hand != d.hand_non), both & (d.hand == d.hand_non)
        near = np.clip(np.round(d.tot / 111), 1, 4) * 111
        d['nelson'] = (d.tot - near).astype(int)
        info = self.all.set_index('mid')
        mid = d.mid.astype(str)
        for c in ('country', 'ko', 'home'):
            d[c] = mid.map(info[c])
        d['country'] = d.country.where(d.country != '', d.comp.astype(str).map(PLACE))
        d['big'] = d.ko.astype(bool) | mid.isin(self.deciders)
        d['ground'] = d.venue.astype(str).str.split(',').str[0]
        # the ball of the innings each striker walked in at, facing or not
        ids = pd.factorize(np.r_[d.striker_id.astype(str), d.non_id.astype(str)])[0]
        a = pd.DataFrame({'i': np.r_[d.innings, d.innings], 'id': ids, 'n': np.r_[d.n, d.n]}).groupby(['i', 'id']).n.min()
        d['in_n'] = a.reindex(pd.MultiIndex.from_arrays([d.innings, ids[:len(d)]])).to_numpy()
        d['bat_code'] = pd.factorize(d.striker_id)[0]
        d['bowl_code'] = pd.factorize(d.bowler_id)[0]
        d['kw'], d['kr'] = conditions(d, *self.prior)
        return d

    @functools.cached_property
    def prior(self):
        """How fast to believe that a day is unusual: the pulls that best predict the next ball, always from the look part."""
        d = pd.read_parquet(OUT / f'{self.fmt}_look.parquet', columns=['match', 'innings', 'wkt', 'runs', 'wide'])
        for c, v in pd.read_parquet(OUT / f'{self.fmt}_look_set.parquet', columns=['p_full', 'x_full']).items():
            d[c] = v
        live, best = (~d.wide).to_numpy(), []
        for i, sizes in enumerate(((5, 10, 20, 40, 80, 160), (50, 100, 200, 400, 800, 1600))):
            y, e = (d.wkt, d.p_full) if i == 0 else (d.runs, d.x_full)
            loss = {}
            for a in (0, .25, .5, 1):
                for k in sizes:
                    f = e * conditions(d, (k, a), (k, a))[i]
                    loss[k, a] = (f - y * np.log(np.maximum(f, 1e-9)))[live].sum() if i == 0 else ((y - f) ** 2)[live].sum()
            best.append(min(loss, key=loss.get))
        return best

    @functools.cached_property
    def cost(self):
        """What a wicket costs the batting side, in runs: always from the look part, so both parts use one price."""
        d = pd.read_parquet(OUT / f'{self.fmt}_look.parquet', columns=['innings', 'inn', 'over', 'down', 'tot', 'runs', 'extras', 'kind'])
        d = d[d.inn == 0] if self.fmt != 'TEST' else d[d.inn < 3]
        end = d.groupby('innings').tail(1).set_index('innings')
        final = d.innings.map(end.tot + end.runs + end.extras)
        step = d.over if self.fmt != 'TEST' else d.over * 0
        t = (final - d.tot).groupby([step, d.down]).agg(['mean', 'size']).reset_index()
        t.columns = ['over', 'down', 'left', 'n']
        g = t[t.n >= 60].set_index(['over', 'down']).left
        w = d[d.kind != '']
        a = g.reindex(pd.MultiIndex.from_arrays([w.over if self.fmt != 'TEST' else w.over * 0, w.down])).to_numpy()
        b = g.reindex(pd.MultiIndex.from_arrays([w.over if self.fmt != 'TEST' else w.over * 0, w.down + 1])).fillna(0).to_numpy()
        return float(np.nanmean(a - b))

    # what each ball was worth to the batting side beyond expected
    def y(self, d, model, what='value', plain=False):
        r = d.runs - d[f'x_{model}'] * (1 if plain else d.kr)
        if what in ('slower', 'runs'):
            return -r if what == 'slower' else r
        v = r - self.cost * (d.wkt - self.p(d, model, plain))
        return -v if what == 'saved' else v

    def p(self, d, model, plain=False):
        """The chance of a wicket on each ball, given the day so far."""
        return d[f'p_{model}'] * (1 if plain else d.kw)

    @functools.cached_property
    def innings_each(self):
        """Every batter's innings and every bowler's day in both parts: value beyond what his record says, and beyond an average man."""
        out = []
        for part in ('look', 'confirm'):
            d = pd.read_parquet(OUT / f'{self.fmt}_{part}.parquet', columns=['comp', 'mid', 'date', 'inn', 'over', 'down', 'striker_id', 'bowler_id', 'runs', 'wkt', 'wide', 'pos', 'p_who', 'x_who', 'bat', 'bowl'])
            for c, v in pd.read_parquet(OUT / f'{self.fmt}_{part}_set.parquet', columns=['p_who', 'x_who']).items():
                d[c] = v
            d = d[~d.wide]
            cell = [d.comp, d.inn, d.over // (10 if self.fmt == 'TEST' else 1), d.down]
            for a, b in (('runs', 'x0'), ('wkt', 'p0')):
                d[b] = d.groupby(cell, observed=True)[a].transform('mean')
            d['part'] = part
            out.append(d)
        d = pd.concat(out, ignore_index=True)
        c = self.cost
        d['v'], d['v0'] = d.runs - d.x_who - c * (d.wkt - d.p_who), d.runs - d.x0 - c * (d.wkt - d.p0)
        d['r0'], d['w0'], d['one'] = d.runs - d.x0, -c * (d.wkt - d.p0), 1
        for k in ('mid', 'date', 'striker_id', 'bowler_id', 'bat', 'bowl'):
            d[k] = d[k].astype(str)
        agg = dict(v=('v', 'sum'), v0=('v0', 'sum'), r0=('r0', 'sum'), w0=('w0', 'sum'), balls=('one', 'sum'), runs=('runs', 'sum'), outs=('wkt', 'sum'))
        bat = d.groupby(['mid', 'date', 'part', 'inn', 'bat', 'striker_id'], as_index=False).agg(pos=('pos', 'first'), **agg).rename(columns={'striker_id': 'id', 'bat': 'side'})
        bowl = d.groupby(['mid', 'date', 'part', 'inn', 'bowl', 'bowler_id'], as_index=False).agg(**agg).rename(columns={'bowler_id': 'id', 'bowl': 'side'})
        return bat, bowl

    def record(self, role, what='v0', prior=None, per='balls'):
        """(match, player) -> his value per ball in every other match, pulled towards average."""
        t = self.innings_each[role == 'bowl'].groupby(['mid', 'id'])[[what, 'balls']].sum().reset_index()
        g = t.groupby('id')
        prior = prior or {'TEST': 1500, 'ODI': 600, 'T20': 300}[self.fmt]
        n = g.balls.transform('sum') - t.balls
        t['rec'] = (g[what].transform('sum') - t[what]) / (n + prior)
        t['other'] = n
        return t.set_index(['mid', 'id'])

    def of(self, table, d, key, col='rec'):
        return table[col].reindex(pd.MultiIndex.from_arrays([d.mid.astype(str), d[key].astype(str)])).to_numpy()

    def usual(self, least=5):
        """(match, player) -> the place he bats in his other matches."""
        t = self.innings_each[0].groupby(['mid', 'id']).pos.mean().reset_index()
        g = t.groupby('id').pos
        n = g.transform('size') - 1
        t['usual'] = np.where(n >= least, (g.transform('sum') - t.pos) / n.clip(lower=1), np.nan)
        return t.set_index(['mid', 'id'])

    # ---- matches from each side's point of view
    @functools.cached_property
    def deciders(self):
        m = self.all
        last = m[(m.series != '') & (m.of >= 2) & (m.no == m.of)]
        won = {}
        for r in m[m.series != ''].itertuples():
            won.setdefault(r.series, []).append(r.winner)
        live = [abs(sum(w == r.first for w in won[r.series][:-1]) - sum(w == r.second for w in won[r.series][:-1])) <= 1 for r in last.itertuples()]
        return set(last.mid[live])

    @functools.cached_property
    def sides(self):
        """Two rows a match, both parts, full members and leagues only. exp: win chance from strength and home; exp0: from strength alone."""
        m = self.all[(~self.all.assoc) & (self.all.result != 'no result')].copy()
        rows = []
        for a, b, k in (('first', 'second', 1), ('second', 'first', 2)):
            r = m[['mid', 'date', 'end', 'comp', 'winner', 'toss', 'choice', 'ko', 'dls', 'home', 'country', 'series', 'no', 'of', 'half', 'year', 'by', 'result', 'season']].copy()
            r['side'], r['opp'], r['first'], r['xi'], r['cap'] = m[a], m[b], k == 1, m[f'xi{k}'], m[f'cap{k}']
            r['elo'] = (m.e1 - m.e2) * (1 if k == 1 else -1) / 400
            rows.append(r)
        s = pd.concat(rows, ignore_index=True)
        s['pts'] = np.where(s.winner == '', .5, (s.winner == s.side) * 1.)
        s['h'] = (s.home == s.side) * 1. - (s.home == s.opp)
        s['asia'], s['first_match'], s['later_match'] = s.country.isin(ASIA), (s.no == 1) & (s.of >= 2), s.no >= 2
        b = logistic(s[['elo', 'h']].to_numpy(float), s.pts.to_numpy())
        s['exp'] = 1 / (1 + np.exp(-(s.elo * b[0] + s.h * b[1])))
        s['exp0'] = 1 / (1 + np.exp(-s.elo * b[0]))
        s['res'], s['res0'] = s.pts - s.exp, s.pts - s.exp0
        return s.sort_values(['date', 'mid'], kind='stable').reset_index(drop=True)

    @property
    def mine(self):
        s = self.sides
        return s[s.half == self.part]

    def mine_hash(self, keys):
        """A part for things bigger than a match, such as a series."""
        return np.array([zlib.crc32(f'myth lab {k}'.encode()) % 2 for k in keys]) == (self.part == 'confirm')

    @functools.cached_property
    def swing(self):
        """Points of win chance a run is worth: how thickly results lie around a margin of nothing."""
        s = self.all[(~self.all.assoc) & (self.all.result != 'no result')]
        runs = s.apply(margin, axis=1)
        near = {'TEST': 60, 'ODI': 20, 'T20': 10}[self.fmt]
        recent = s.year >= 2002
        # a side that lost by x runs would have won with x more; sides beaten by wickets lie on the other side of the line, as many again
        return 100 * sum(0 < r[0] <= near for r in runs[recent] if r and r[1] == 'runs') / recent.sum() / near

    # ---- cards
    def card(self, name):
        t = pd.read_parquet(OUT / f'card_{name}.parquet')
        t = t[t.fmt == self.fmt]
        ok = self.all[~self.all.assoc].set_index('mid')
        t = t[t.mid.isin(ok.index)]
        return t.assign(date=t.mid.map(ok.date), half=t.mid.map(ok.half), year=t.mid.map(ok.year))

    @functools.cached_property
    def bat_card(self):
        """Batting lines with `par`, the rest of the match's runs per wicket (T20: from the ball table)."""
        if self.fmt == 'T20':
            b = self.innings_each[0]
            t = b.rename(columns={'id': 'pid', 'outs': 'out'}).assign(half=b.part, year=b.date.str[:4].astype(int))
        else:
            t = self.card('bat')
            t = t[t.runs.notna()].assign(out=lambda x: x.out.astype(bool) * 1.)
        g = t.groupby('mid')
        lvl = t.runs.sum() / t.out.sum()
        t['par'] = (g.runs.transform('sum') - t.runs + 5 * lvl) / (g.out.transform('sum') - t.out + 5)
        return t.sort_values(['date', 'mid'], kind='stable')


def margin(r):
    """(size, 'runs' | 'wickets' | 'innings') of a win, from either source's wording."""
    if not r['winner']:
        return None
    b = r['by']
    if b.startswith('{'):
        b = json.loads(b)
        return (b.get('runs', 0), 'innings') if 'innings' in b else (b['runs'], 'runs') if 'runs' in b else (b['wickets'], 'wickets') if 'wickets' in b else None
    w = b.lower().replace('an innings', 'innings').split()
    n = next((int(x) for x in w if x.isdigit()), None)
    return None if n is None else (n, 'innings' if 'innings' in w else 'runs' if 'run' in b else 'wickets')


# --------------------------------------------------------------------------------------------------------------- what a test returns
def verdictless(est, se, n, runs=None, win=None, bars=None, **more):
    """est and se in the claim's unit; n: what was counted; runs, win: for one side in one match, on the days it comes up as often as it does."""
    return dict(est=float(est), se=float(se), n=int(n), runs=None if runs is None else float(runs), win=None if win is None else float(win),
                bars=[[str(a), *(round(float(x), 3) for x in b)] for a, *b in (bars or [])], **more)


def per_match(C, d):
    return 2 * d.match.nunique()


def wicket_result(C, d, r, se, on, off, p, flip=1, bars=None, **more):
    """A wicket ratio, with what it is worth to a side in a match."""
    base = d.wkt[off].sum() / p[off].sum()
    runs = (r - 1) * p[on].sum() * base * C.cost / per_match(C, d)
    return verdictless(100 * flip * (r - 1), 100 * se, on.sum(), runs=flip * runs, bars=bars or [['compared with', 0, 0], ['on trial', 100 * (r - 1), 100 * se]],
                       each=100 * d.wkt[on].mean(), usual=100 * d.wkt[off].mean(), **more)


def value_result(C, d, e, se, on, bars=None, **more):
    return verdictless(100 * e, 100 * se, on.sum(), runs=e * on.sum() / per_match(C, d), bars=bars or [['compared with', 0, 0], ['on trial', 100 * e, 100 * se]], **more)


def win_result(e, se, n, share=1., bars=None, **more):
    """share: how often in a side's matches it comes up."""
    return verdictless(e, se, n, win=e * share, bars=bars, share=float(share), **more)


# ------------------------------------------------------------------------------------------------------------------ ball by ball
CURVES = {   # the drawing behind a trial: the same comparison, slice by slice, against the same `off` balls
    'first-morning': ('over', [0, 3, 6, 9, 12, 15], 'over'), 'bat-last': ('inn', [0, 1, 2, 3, 4], 'innings'),
    'new-ball': {'TEST': ('over', [0, 5, 10, 15, 20, 30, 40, 60, 80], 'over'), 'ODI': ('over', [0, 5, 10, 15, 20, 30, 40, 50], 'over'), 'T20': ('over', [0, 1, 2, 3, 4, 6, 9, 12, 15, 18, 20], 'over')},
    'second-new-ball': ('over', [65, 70, 75, 80, 85, 90, 95, 100], 'over'), 'old-ball': ('over', [0, 8, 16, 24, 32, 40, 50, 60, 70, 80, 90], 'over'),
    'get-him-early': {'TEST': ('bf', [0, 5, 10, 15, 20, 30, 50, 80, 120, 200], 'balls faced'), 'ODI': ('bf', [0, 5, 10, 15, 20, 30, 45, 60, 90], 'balls faced'), 'T20': ('bf', [0, 3, 6, 10, 15, 20, 30, 40, 60], 'balls faced')},
    'first-ball': ('bf', [0, 1, 2, 3, 4, 6, 8, 10], 'balls faced'), 'nineties': ('score', [70, 75, 80, 85, 90, 95, 100, 105, 110, 115, 120], 'score'),
    'crawl-to-fifty': ('score', [30, 34, 38, 41, 44, 47, 50, 53, 56, 61], 'score'), 'after-hundred': ('score', [75, 80, 85, 90, 95, 100, 105, 110, 120], 'score'),
    'after-fifty': ('score', [36, 40, 44, 48, 50, 54, 58, 64], 'score'), 'nelson': ('nelson', [-12, -8, -4, 0, 1, 5, 9, 13], 'away from Nelson'),
    'starve': ('wait', [1, 4, 7, 10, 13, 18, 30], 'balls waiting'),
}


def balls(C, d=None, on=None, off=None, model='full', what=None, id=None, score=None, plain=False, **_):
    if score:
        return nineties(C, score)
    d = C.d if d is None else d
    d = d[d.live]
    a, b = d.eval(on).to_numpy(bool), d.eval(off).to_numpy(bool)
    curve = CURVES.get(id)
    curve = curve.get(C.fmt) if isinstance(curve, dict) else curve
    p, y = C.p(d, model, plain), None if what is None else C.y(d, model, what, plain)
    est = (lambda x: ungrouped(d.wkt, p, x, b, d.match)) if what is None else (lambda x: level(y, x, b, d.match))
    e, se = est(a)
    bars, more = [], {}
    if curve:
        col, edges, label = curve
        more = dict(axis=label)
        for lo, hi in zip(edges, edges[1:]):
            x = ((d[col] >= lo) & (d[col] < hi)).to_numpy()
            if (d.wkt[x].sum() >= 8) if what is None else x.sum() >= 300:
                r, s = est(x)
                bars.append([f'{lo}' if hi == lo + 1 else f'{lo}–{hi - 1}', 100 * (r - (what is None)), 100 * s])
    return wicket_result(C, d, e, se, a, b, p, bars=bars, **more) if what is None else value_result(C, d, e, se, a, bars=bars, **more)


def nineties(C, score):
    """Scorecards from before the ball-by-ball years: out per run on offer, 90 to 99 against either side."""
    t = C.card('bat')
    t = t[t.runs.notna() & (t.date < {'TEST': '2001-12-19', 'ODI': '2002-06-27'}[C.fmt])]
    r, out, c = t.runs.to_numpy(int), t.out.to_numpy(bool), codes(t.mid)

    def seen(lo, hi):
        return np.clip(r - lo + 1, 0, hi - lo + 1), out & (r >= lo) & (r <= hi)
    lo, hi = score
    E1, O1 = seen(lo, hi)
    E0, O0 = (a + b for a, b in zip(map(lambda x: x * 1, seen(75, 89)), map(lambda x: x * 1, seen(105, 119))))
    e, se = sums(lambda x: x[0] * x[3] / (x[1] * x[2]), np.stack([total(x * 1., *c) for x in (O1, E1, O0, E0)], 1))
    bars = []
    for a in range(70, 120, 5):
        E, O = seen(a, a + 4)
        r2, s2 = sums(lambda x: x[0] * x[3] / (x[1] * x[2]), np.stack([total(x * 1., *c) for x in (O, E, O0, E0)], 1))
        bars.append([f'{a}–{a + 4}', 100 * (r2 - 1), 100 * s2])
    extra = (e - 1) * E1.sum() * O0.sum() / E0.sum()
    return verdictless(100 * (e - 1), 100 * se, O1.sum(), runs=extra * C.cost / (2 * t.mid.nunique()), bars=bars, axis='score', each=100 * O1.sum() / E1.sum(), usual=100 * O0.sum() / E0.sum())


def last_true(flag, group):
    """For each row, the row number of the last True before it in its group, or -1. Rows of a group must run in order."""
    n = np.arange(len(flag))
    s = pd.Series(np.where(flag, n, np.nan))
    g = s.groupby(group)
    return g.ffill().groupby(group).shift().fillna(-1).to_numpy('int64')


def slices(d, p, off, of, cuts):
    """The drawing behind a sequence trial: each slice of `of` against `off`."""
    bars = []
    for lo, hi in cuts:
        x = of(lo, hi)
        if d.wkt[x].sum() >= 8:
            q, s = ungrouped(d.wkt, p, x, off, d.match)
            bars.append([f'{lo}' if lo == hi else f'{lo}–{hi}', 100 * (q - 1), 100 * s])
    return bars


def after_wicket(C, d=None, who='both', set=None, model='full', n=12, **_):
    d = (C.d if d is None else d)
    d = d[d.live].reset_index(drop=True)
    p, k = C.p(d, model), d.since.to_numpy()
    use = (d.bf >= set).to_numpy() if who == 'set' else np.ones(len(d), bool)
    after = use & (k < 9999) & (d.there.to_numpy() | (who != 'set'))
    on = after & (k <= n)
    off = use & ~on
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    bars = slices(d, p, off, lambda lo, hi: after & (k >= lo) & (k <= hi), ((1, 3), (4, 6), (7, 12), (13, 18), (19, 30), (31, 60)))
    return wicket_result(C, d, e, se, on, off, p, bars=bars, axis='balls since the wicket')


def hot_bowler(C, d=None, n=12, **_):
    d = (C.d if d is None else d)
    d = d[d.live].reset_index(drop=True)
    k = codes(d.innings, d.bowl_code)[0]
    order = np.argsort(k, kind='stable')
    d, k, row = d.iloc[order].reset_index(drop=True), k[order], np.arange(len(d))
    p, last = C.p(d, 'full'), last_true((d.wkt == 1).to_numpy(), k)
    on = (last >= 0) & (row - last <= n)
    e, se = ungrouped(d.wkt, p, on, ~on, d.match)
    bars = slices(d, p, ~on, lambda lo, hi: (last >= 0) & (row - last >= lo) & (row - last <= hi), ((1, 3), (4, 6), (7, 12), (13, 24), (25, 48)))
    return wicket_result(C, d, e, se, on, ~on, p, bars=bars, axis='his balls since the wicket')


def dots(C, d=None, run=6, **_):
    d = (C.d if d is None else d)
    k, live, p = d.dots.to_numpy(), d.live.to_numpy(), C.p(d, 'full')
    inn, row = d.innings.to_numpy(), np.arange(len(d))
    done = last_true(k == run, inn)                                                            # the ball bowled just as the run was completed
    done = np.where(k == run, row, done)
    on = live & (done >= 0) & (row - done < 6) & (d.since.to_numpy() > row - done)
    off = live & ~on
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    bars = slices(d, p, off, lambda lo, hi: live & (k >= lo) & (k <= hi), ((0, 0), (1, 1), (2, 3), (4, 5), (6, 8), (9, 12), (13, 24)))
    return wicket_result(C, d, e, se, on, off, p, bars=bars, axis='dot balls in a row before it')


def overs(C, d):
    """One row per over: who bowled it, what it cost, wickets, legal balls."""
    x = d.assign(cost=d.runs + d.extras - d.byes, legal1=~(d.wide | d.nb), fell=(d.kind != ''))
    o = x.groupby(['innings', 'over'], sort=False).agg(match=('match', 'first'), bowler=('bowl_code', 'first'), cost=('cost', 'sum'), fell=('fell', 'sum'), legal=('legal1', 'sum'), inn=('inn', 'first')).reset_index()
    prev = o.groupby(['innings', 'bowler']).over.shift()
    o['new_spell'] = prev.isna() | (o.over - prev > 2)
    o['first_over'] = prev.isna()
    s = o.sort_values(['innings', 'bowler', 'over'])
    spell = s.new_spell.cumsum()
    o['in_spell'] = (s.groupby(spell).cumcount() + 1).reindex(o.index)
    return o.set_index(['innings', 'over'])


def lookup(o, d, col, shift=0):
    return o[col].reindex(pd.MultiIndex.from_arrays([d.innings, d.over - shift])).to_numpy()


def change(C, **_):
    d = C.d[C.d.live]
    o = overs(C, C.d)
    new, first = lookup(o, d, 'new_spell').astype(bool), lookup(o, d, 'first_over').astype(bool)
    opening = first & (d.over < 2).to_numpy()
    on, off = new & ~opening, ~new
    p = C.p(d, 'full')
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    k, bars = lookup(o, d, 'in_spell'), []
    for i in range(1, 9 if C.fmt == 'TEST' else 6 if C.fmt == 'ODI' else 4):
        x = (k == i) & ~opening
        q, s = ungrouped(d.wkt, p, x, off, d.match)
        bars.append([i, 100 * (q - 1), 100 * s])
    return wicket_result(C, d, e, se, on, off, p, bars=bars, axis='over of the spell')


def spell(C, tired, **_):
    d = C.d[C.d.live & C.d.pace]
    k = lookup(overs(C, C.d), d, 'in_spell')
    y = C.y(d, 'full')
    on, off = k >= tired, (k >= 2) & (k < tired)
    e, se = level(y, on, off, d.match)
    bars = []
    for i in range(1, 11):
        x = k == i if i < 10 else k >= 10
        q, w = level(y, x, off, d.match)
        bars.append([i if i < 10 else '10+', 100 * q, 100 * w])
    return value_result(C, C.d, e, se, on, bars=bars, axis='over of the spell')


def part_timer(C, stand, usual, **_):
    d = C.d[C.d.live]
    t = C.innings_each[1].groupby(['mid', 'id']).balls.sum().reset_index()
    g = t.groupby('id').balls
    t['load'] = (g.transform('sum') - t.balls) / (g.transform('size') - 1).clip(lower=1)
    load = C.of(t.set_index(['mid', 'id']), d, 'bowler_id', 'load')
    deep = (np.minimum(d.since, d.n) > stand).to_numpy()
    y = C.y(d, 'any', 'saved')
    on, off = deep & (load < usual), deep & (load >= 2 * usual)
    e, se = level(y, on, off, d.match)
    w, ws = ungrouped(d.wkt, C.p(d, 'any'), on, off, d.match)
    return value_result(C, d, e, se, on, bars=[['regulars', *(100 * x for x in level(y, off, deep, d.match))], ['part-timers', *(100 * x for x in level(y, on, deep, d.match))]], wickets=100 * (w - 1), wickets_se=100 * ws)


def pairs(C, **_):
    d = C.d[C.d.live]
    o = overs(C, C.d)
    rec = -C.of(C.record('bowl'), d, 'bowler_id')                                               # runs saved a ball, wickets priced in
    by = pd.Series(rec, index=d.bowl_code.to_numpy()).groupby([d.match.to_numpy(), d.bowl_code.to_numpy()]).first()
    mate = by.reindex(pd.MultiIndex.from_arrays([d.match, lookup(o, d, 'bowler', 1)])).to_numpy()
    lo, hi = np.nanquantile(mate, [1 / 3, 2 / 3])
    on, off = mate >= hi, mate <= lo
    p = C.p(d, 'full')
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    bars = []
    for i, (a, b) in enumerate(zip(*(lambda q: (q, q[1:]))(np.nanquantile(mate, np.linspace(0, 1, 6))))):
        q, w = ungrouped(d.wkt, p, (mate >= a) & (mate <= b), off, d.match)
        bars.append([['worst fifth', '2', '3', '4', 'best fifth'][i], 100 * (q - 1), 100 * w])
    return wicket_result(C, d, e, se, on, off, p, bars=bars, axis='who has the other end')


def maiden(C, most, **_):
    d = C.d[C.d.live]
    o = overs(C, C.d)
    cost, clean = lookup(o, d, 'cost', 1), (lookup(o, d, 'fell', 1) == 0) & (lookup(o, d, 'legal', 1) >= 6)
    on, off = clean & (cost <= most), clean & (cost > most)
    p = C.p(d, 'full')
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    bars = []
    for lo, hi in ((0, 0), (1, 1), (2, 3), (4, 5), (6, 8), (9, 12), (13, 40)):
        x = clean & (cost >= lo) & (cost <= hi)
        if d.wkt[x].sum() >= 8:
            q, s = ungrouped(d.wkt, p, x, off, d.match)
            bars.append([f'{lo}' if lo == hi else f'{lo}–{hi}' if hi < 40 else f'{lo}+', 100 * (q - 1), 100 * s])
    return wicket_result(C, d, e, se, on, off, p, bars=bars, axis='runs off the over before')


def hat_trick(C, **_):
    d = C.d[C.d.live]
    k = codes(d.innings, d.bowl_code)[0]
    w = d.wkt.groupby(k)
    on = ((w.shift(1) == 1) & (w.shift(2) == 1) & (d.bf == 0)).to_numpy()
    off = (d.bf == 0).to_numpy() & ~on
    p = C.p(d, 'full')
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    one_ = ((w.shift(1) == 1) & (d.bf == 0)).to_numpy() & ~on
    q, s = ungrouped(d.wkt, p, one_, off, d.match)
    return wicket_result(C, d, e, se, on, off, p, bars=[['other first balls', 0, 0], ['after one wicket', 100 * (q - 1), 100 * s], ['hat-trick ball', 100 * (e - 1), 100 * se]])


def after_six(C, **_):
    d = C.d[C.d.live]
    k = codes(d.innings, d.bat_code)[0]
    g = d.groupby(k)
    same = (g.bowl_code.shift() == d.bowl_code).to_numpy()
    last = g.runs.shift().to_numpy()
    on = same & (last == 6)
    off = (last >= 0) & ~on
    p = C.p(d, 'full')
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    bars = []
    for r in (0, 1, 2, 4, 6):
        x = same & (last == r)
        if d.wkt[x].sum() >= 8:
            q, s = ungrouped(d.wkt, p, x, off, d.match)
            bars.append([['dot', 'one', 'two', '', 'four', '', 'six'][r], 100 * (q - 1), 100 * s])
    return wicket_result(C, d, e, se, on, off, p, bars=bars, axis='the ball before, same bowler')


def bad_over(C, bad, good, **_):
    d = C.d[C.d.live]
    o = overs(C, C.d).reset_index()
    f = o[o.first_over].set_index(['innings', 'bowler'])
    key = pd.MultiIndex.from_arrays([d.innings, d.bowl_code])
    cost, rest = f.cost.reindex(key).to_numpy(), d.over.to_numpy() > f.over.reindex(key).to_numpy()
    y = C.y(d, 'full', 'runs')
    on, off = rest & (cost >= bad), rest & (cost <= good)
    e, se = level(y, on, off, d.match)
    bars = []
    for lo, hi in ((0, 2), (3, 5), (6, 8), (9, 11), (12, 15), (16, 40)):
        q, s = level(y, rest & (cost >= lo) & (cost <= hi), off, d.match)
        bars.append([f'{lo}–{hi}' if hi < 40 else f'{lo}+', 100 * q, 100 * s])
    return value_result(C, d, e, se, on, bars=bars, axis='cost of his first over')


def best_death(C, pp, death, **_):
    d = C.d[C.d.live]
    rec = -C.of(C.record('bowl'), d, 'bowler_id')
    top, low = rec >= np.nanquantile(rec, .75), rec < np.nanquantile(rec, .5)
    y = C.y(d, 'any', 'saved').to_numpy()
    early, late = (d.over < pp).to_numpy(), (d.over >= death).to_numpy()
    c, o = codes(d.match), np.ones(len(d))
    S = np.stack([total(x * k, *c) for w in (late, early) for k in (w & top, w & low) for x in (y, o)], 1)
    e, se = sums(lambda t: (t[0] / t[1] - t[2] / t[3]) - (t[4] / t[5] - t[6] / t[7]), S)
    bars = []
    for name, w in (('powerplay', early), ('middle', ~early & ~late), ('death', late)):
        q, s = level(y, w & top, w & low, d.match)
        bars.append([name, 100 * q, 100 * s])
    return value_result(C, d, e, se, late & top, bars=bars, axis='runs saved by the better man, per 100 balls')


def nineteenth(C, lo, hi, **_):
    d = C.d[(C.d.inn == 1) & (C.d.overs == 20) & C.d.target_runs.notna()]
    info = C.all.set_index('mid')
    d = d[~d.mid.astype(str).map(info.dls).astype(bool)]
    rec = C.record('bowl')
    rows = []
    for (match, mid), g in d.groupby(['match', 'mid'], observed=True):
        g18 = g[g.over == 18]
        if g18.empty:
            continue
        need = g18.target_runs.iloc[0] - g18.tot.iloc[0]
        if not lo <= need <= hi:
            continue
        before_ = g[(g.over < 18)]
        used = before_[~(before_.wide | before_.nb)].groupby('bowler_id', observed=True).size()
        last = g[g.over == 17].bowler_id.iloc[-1] if (g.over == 17).any() else None
        free = {b: rec.rec.get((str(mid), b), np.nan) for b, n in used.items() if n <= 18}
        free = {b: -v for b, v in free.items() if v == v}
        if len(free) < 2 or last == max(free, key=free.get):
            continue
        best = max(free, key=free.get)
        rows.append((str(mid), need, 10 - g18.down.iloc[0], g18.bowler_id.iloc[0] == best))
    t = pd.DataFrame(rows, columns=['mid', 'need', 'hand', 'best'])
    s = C.sides
    win = s[s['first']].set_index('mid').pts
    t['won'] = t.mid.map(win)
    t = t.dropna()
    X = np.stack([np.ones(len(t)), (t.need - 22) / 10, ((t.need - 22) / 10) ** 2, (t.hand - 4) / 2], 1)
    t['res'] = t.won - 1 / (1 + np.exp(-X @ logistic(X, t.won.to_numpy())))
    e, se = two(t.res[t.best], t.res[~t.best])
    return win_result(e, se, len(t), len(t) / d.match.nunique() / 2, bars=[['kept for the 20th', *one(t.res[~t.best])], ['bowled the 19th', *one(t.res[t.best])]])


def four(C, a, b, model='full', what=None, among=None, **_):
    """Difference in differences: how much `b` changes things for `a` beyond how much it changes them for the rest."""
    d = C.d[C.d.live]
    d = d[d.eval(among or 'spin or pace') & ((d.hand > 0) if 'hand' in b else True)]
    A, B = d.eval(a).to_numpy(bool), d.eval(b).to_numpy(bool)
    c, cells = codes(d.match), [A & B, A & ~B, ~A & B, ~A & ~B]
    if what is None:
        p = C.p(d, model, True)
        S = np.stack([total(np.asarray(x, float) * k, *c) for k in cells for x in (d.wkt, p)], 1)
        r, se = sums(lambda t: (t[0] / t[1]) / (t[2] / t[3]) / ((t[4] / t[5]) / (t[6] / t[7])), S)
        bars = [[n, *(lambda q: (100 * (q[0] - 1), 100 * q[1]))(ungrouped(d.wkt, p, x, y, d.match))] for n, x, y in (('seamers', cells[2], cells[3]), ('spinners', cells[0], cells[1]))]
        return wicket_result(C, d, r, se, cells[0], cells[1], p, bars=bars)
    y = C.y(d, model, what, True)
    S = np.stack([total(np.asarray(x, float) * k, *c) for k in cells for x in (y, np.ones(len(d)))], 1)
    e, se = sums(lambda t: (t[0] / t[1] - t[2] / t[3]) - (t[4] / t[5] - t[6] / t[7]), S)
    bars = [[n, *(100 * v for v in level(y, x, w, d.match))] for n, x, w in (('right-arm seam', cells[2], cells[3]), ('left-arm seam', cells[0], cells[1]))]
    return value_result(C, d, e, se, cells[0], bars=bars)


def pace_spin(C, better, where, **_):
    d = C.d[C.d.live & (C.d.pace | C.d.spin)]
    here = (d.country.isin(ASIA) if where == 'asia' else d.country == where).to_numpy()
    good = d.spin.to_numpy() if better == 'Spin' else d.pace.to_numpy()

    def cheaper(place):
        k = [place & good, place & ~good]
        S = np.stack([total(np.asarray(x, float) * j, *codes(d.match)) for j in k for x in (d.runs, d.wkt, d.x_any, d.p_any)], 1)
        f = lambda t: 100 * (1 - (t[0] / t[1]) / (t[2] / t[3]) / ((t[4] / t[5]) / (t[6] / t[7])))
        return sums(f, S)
    e, se = cheaper(here)
    x = here & good
    ave = d.runs[x].sum() / d.wkt[x].sum(), d.runs[here & ~good].sum() / d.wkt[here & ~good].sum()
    runs = e / 100 * d.runs[x].sum() / (2 * d.match[here].nunique())
    return verdictless(e, se, d.wkt[x].sum(), runs=runs, bars=[['elsewhere', *cheaper(~here)], ['Asia' if where == 'asia' else where, e, se]], averages=[round(float(a), 1) for a in ave])


def reviews(C, **_):
    r = pd.read_parquet(OUT / 'reviews.parquet')
    ok = C.all[(C.all.half == C.part) & ~C.all.assoc].mid
    r = r[(r.fmt == C.fmt) & r.mid.isin(ok)]
    e, se = level(100. * r.upheld, r.batter.to_numpy(), ~r.batter.to_numpy(), r.mid)
    b, f = (100 * r.upheld[k].mean() for k in (r.batter, ~r.batter))
    s = lambda k: 100 * r.upheld[k].std() / np.sqrt(k.sum())
    return verdictless(e, se, len(r), bars=[['fielding side', f, s(~r.batter)], ['batters', b, s(r.batter)]], axis='% overturned', zero=False)


def free_hit(C, **_):
    d = C.d[C.d.date.astype(str) >= '2007-10-01']
    after = d.nb.groupby(d.innings).shift().fillna(False).astype(bool).to_numpy() & d.live.to_numpy()
    y = C.y(d, 'full', 'runs')
    off = d.live.to_numpy() & ~after
    e, se = level(y, after, off, d.match)
    return value_result(C, d, e, se, after)


def catch_up(C, start, last, **_):
    d = C.d[C.d.live].copy()
    d['y'] = C.y(d, 'full', 'runs')
    k = codes(d.innings, d.bat_code)[0]
    n = d.groupby(k).size()
    early = d.y.where(d.bf < start, 0).groupby(k).sum()
    ok = n >= last
    a, b = np.quantile(early[ok], [1 / 3, 2 / 3])
    s, late = early.reindex(k).to_numpy(), (d.bf >= start).to_numpy() & ok.reindex(k).to_numpy()
    e, se = level(d.y, late & (s <= a), late & (s >= b), d.match)
    bars = []
    edges = np.quantile(early[ok], np.linspace(0, 1, 6))
    for i in range(5):
        x = late & (s >= edges[i]) & (s <= edges[i + 1])
        c, m = codes(d.match[x])
        q, w = sums(lambda t: t[0] / t[1], np.stack([total(d.y[x].to_numpy(), c, m), total(np.ones(x.sum()), c, m)], 1))
        bars.append([['slowest fifth', '2', '3', '4', 'fastest fifth'][i], 100 * q, 100 * w])
    lost = early[ok]
    return value_result(C, d, e, se, late & (s <= a), bars=bars, axis='how he started', behind=float(lost[lost >= b].mean() - lost[lost <= a].mean()))


def left(C, d):
    """Runs still to come in the innings beyond par for the over, wickets, total and year, from a model that never saw the match."""
    from sklearn.ensemble import HistGradientBoostingRegressor
    end = d.groupby('innings').tail(1).set_index('innings')
    y = d.innings.map(end.tot + end.runs + end.extras) - d.tot
    X = np.stack([d.inn, d.over, d.down, d.tot, d.year, pd.factorize(d.comp)[0]], 1).astype('float32')
    fold, pick = np.random.default_rng(3).integers(0, 2, d.match.max() + 1)[d.match], np.random.default_rng(4).random(len(d)) < .25
    out = np.zeros(len(d))
    for a in (0, 1):
        out[fold == a] = HistGradientBoostingRegressor(max_iter=80, min_samples_leaf=200, early_stopping=False).fit(X[pick & (fold != a)], y[pick & (fold != a)]).predict(X[fold == a])
    return y - out


def early_innings(C):
    return C.d[C.d.inn == 0] if C.fmt != 'TEST' else C.d[C.d.inn < 3]


def set_wicket(C, set, new, **_):
    d = early_innings(C).copy()
    d['left'] = left(C, d)
    d['out_bf'], d['out_pos'] = d.bf, d.pos
    nxt = d.groupby('innings').left.shift(-1)
    w = d[(d.wkt == 1) & (d.pos <= 6) & nxt.notna()].assign(after=nxt)
    on, off = (w.bf >= set).to_numpy(), (w.bf <= new).to_numpy()
    e, se = level(w.after, on, off, w.match)                    # not inside a match: the runs that got him set came after the earlier wicket
    bars, edges = [], [0, new // 2, new, set // 2, set, set * 2, 9999]
    for lo, hi in zip(edges, edges[1:]):
        x = ((w.bf >= lo) & (w.bf < hi)).to_numpy()
        q, s = level(w.after, x, off, w.match)
        bars.append([f'{lo}–{hi - 1}' if hi < 9999 else f'{lo}+', q, s])
    return verdictless(-e, se, on.sum(), runs=-e * on.sum() / per_match(C, d), bars=bars, axis='balls he had faced')


def arrivals(C, first):
    """The first ball after each of the first few wickets: par for the rest of the innings, and the man who came in."""
    d = early_innings(C).copy()
    d['left'] = left(C, d)
    new = d[(d.pos == d.down + 2)].drop_duplicates(['innings', 'down'])                        # his first ball faced after that wicket
    who = pd.Series(new.striker_id.astype(str).to_numpy(), index=pd.MultiIndex.from_arrays([new.innings, new.down]))
    a = d[(d.since == 1) & (d.down >= 1) & (d.down <= first)].copy()
    a['id'] = who.reindex(pd.MultiIndex.from_arrays([a.innings, a.down])).to_numpy()
    a = a[a.id.notna()]
    a['usual'] = C.of(C.usual(), a.assign(id=a.id), 'id', 'usual')
    return a, d


def promoted(C, usual, first, **_):
    a, d = arrivals(C, first)
    on, off = (a.usual >= usual).to_numpy(), (a.usual < 6.5).to_numpy()
    s = codes(a.down, a.inn)[0]
    # compared at the same wicket; a match is one piece
    c, n = codes(a.match)
    k = pd.get_dummies(s[on | off]).to_numpy(float)[:, 1:]
    b, V = ols(np.column_stack([on[on | off], k]), a.left.to_numpy()[on | off], c[on | off])
    bars = []
    for lo, hi in ((1, 3), (3, 5), (5, 6.5), (6.5, 8), (8, 9.5), (9.5, 12)):
        x = ((a.usual >= lo) & (a.usual < hi)).to_numpy()
        if x.sum() > 20:
            q, w = level(a.left, x, off, a.match)
            bars.append([f'{lo:g}–{hi:g}', q, w])
    return verdictless(b[1], np.sqrt(V[1, 1]), on.sum(), runs=b[1] * on.sum() / per_match(C, d), bars=bars, axis='where he usually bats', share=float(on.sum() / per_match(C, d)))


def farm(C, **_):
    d = C.d
    u = C.usual()
    d = d[d.down >= 6].copy()
    d['a'], d['b'] = C.of(u, d, 'striker_id', 'usual'), C.of(u, d, 'non_id', 'usual')
    proper = ((d.a <= 7) & (d.b >= 9)) | ((d.b <= 7) & (d.a >= 9))
    d = d[proper].copy()
    d['faces'] = (d.a <= 7) & d.live
    rows = []
    for (i, w), g in d.groupby(['innings', 'down'], sort=False):
        f = g[g.live]
        if len(f) < 12:
            continue
        cut = f.index[11]
        later = g.loc[g.index > cut]
        rows.append((g.match.iloc[0], w, f.faces.iloc[:12].mean(), (later.runs + later.extras).sum()))
    t = pd.DataFrame(rows, columns=['match', 'down', 'share', 'runs'])
    on = (t.share > .5).to_numpy()
    b, V = ols(np.column_stack([on, pd.get_dummies(t.down).to_numpy(float)[:, 1:]]), t.runs.to_numpy(float), t.match)
    bars = []
    for lo, hi, n in ((0, .34, 'under a third'), (.34, .501, 'a third to a half'), (.501, .67, 'half to two thirds'), (.67, 1.01, 'over two thirds')):
        x = t.runs[(t.share >= lo) & (t.share < hi)]
        if len(x) > 20:
            bars.append([n, x.mean(), x.std() / np.sqrt(len(x))])
    return verdictless(b[1], np.sqrt(V[1, 1]), len(t), runs=b[1] * on.sum() / per_match(C, C.d), bars=bars, axis='his share of the first 12 balls', zero=False)


def best_top(C, **_):
    bat = C.innings_each[0]
    rec = C.record('bat')
    m = C.all[(C.all.half == C.part) & ~C.all.assoc & C.all.balls.fillna(False).astype(bool)].copy()
    link = json.load(open(OUT / 'link.json'))
    b = bat[(bat.part == C.part) & (bat.inn == 0)]
    total_ = m.set_index('mid').inns.map(lambda s: json.loads(s)[0][1])
    X = pd.DataFrame({'t': total_, 'y': m.set_index('mid').year, 'c': m.set_index('mid').comp, 'e': (m.set_index('mid').e1 - m.set_index('mid').e2) / 400})
    X['r'] = X.t - X.groupby(['c', X.y // 3 * 3]).t.transform('mean')
    X['r'] -= np.polyfit(X.e, X.r, 1)[0] * X.e
    b = b.merge(rec[['rec', 'other']].reset_index(), on=['mid', 'id'])
    pos = b.set_index(['mid', 'id']).pos
    all_rec = rec.reset_index()
    career = all_rec.groupby('id').agg(rec=('rec', 'median'), n=('other', 'max'))
    good = career[(career.n >= {'ODI': 1000, 'T20': 500}[C.fmt])]
    best = set(good.index[good.rec >= good.rec.quantile(.9)])
    usual = bat[bat.id.isin(best)].groupby('id').pos.mean()
    back = {}
    for c, k in link.items():
        back.setdefault(k, c)
    rows = []
    for r in m.itertuples():                                       # everyone in the eleven counts, or a middle-order man who wasn't needed would vanish
        for p in r.xi1:
            p = p if p in best else back.get(p)
            if p in best:
                rows.append((r.mid, p, pos.get((r.mid, p), usual[p])))
    t = pd.DataFrame(rows, columns=['mid', 'id', 'pos'])
    t['r'] = t.mid.map(X.r)
    on, off = (t.pos <= 3).to_numpy(), ((t.pos > 3) & (t.pos <= 6.5)).to_numpy()
    e, se = gap(t.r, on, off, t.id, t.id)
    return verdictless(e, se, on.sum(), runs=e * off.sum() / (2 * len(m)), bars=[['came in at 4 to 6', *(lambda x: (x.mean(), x.std() / np.sqrt(len(x))))(t.r[off])], ['came in at 1 to 3', *(lambda x: (x.mean(), x.std() / np.sqrt(len(x))))(t.r[on])]],
                       share=float(off.sum() / (2 * len(m))), batters=len(best))


# ---------------------------------------------------------------------------------------------------------- the same player, two times
def average(C, t, on, off, flip=-1, bars=None, labels=('the rest', 'on trial')):
    """Runs per wicket against the same player's other innings, both measured by their matches. A player is one piece."""
    r, se = ratio(t.runs, t.out * t.par, on, off, t.pid)
    each = t.runs[on].sum() / max(t.out[on].sum(), 1), t.runs[off].sum() / max(t.out[off].sum(), 1)
    runs = (r - 1) * t.runs[on].sum() / t.mid[on].nunique() / max(1, (t[on].groupby('mid').pid.nunique()).mean())
    return verdictless(flip * 100 * (r - 1), 100 * se, on.sum(), runs=flip * runs, bars=bars or [[labels[0], 0, 0], [labels[1], 100 * (r - 1), 100 * se]], averages=[round(float(x), 1) for x in each])


def captaincy(C, **_):
    t = C.bat_card
    caps = C.all[['mid', 'cap1', 'cap2']].dropna()
    led = set(zip(caps.mid, caps.cap1)) | set(zip(caps.mid, caps.cap2))
    t = t.assign(led=[k in led for k in zip(t.mid, t.pid)])
    span = t[t.led].groupby('pid').year.agg(['min', 'max', 'size'])
    span = span[span['size'] >= 10]
    lo, hi = t.pid.map(span['min']), t.pid.map(span['max'])
    t = t[(t.half == C.part) & (t.year >= lo - 3) & (t.year <= hi + 3)]
    return average(C, t, t.led.to_numpy(), ~t.led.to_numpy(), labels=('as one of the team', 'as captain'))


def debut(C, **_):
    t = C.bat_card
    t = t.assign(match_no=t.groupby('pid').mid.transform(lambda x: pd.factorize(x)[0]))
    t = t[t.groupby('pid').match_no.transform('max') >= 9]
    t = t[C.mine_hash(t.pid)]                                                                  # a player's career stays in one part
    bars = []
    base = (t.match_no.between(1, 9)).to_numpy()
    for k in range(10):
        r, s = ratio(t.runs, t.out * t.par, (t.match_no == k).to_numpy(), base & (t.match_no != k).to_numpy(), t.pid)
        bars.append([k + 1, 100 * (r - 1), 100 * s])
    return average(C, t, (t.match_no == 0).to_numpy(), base, bars=bars) | dict(axis='match of his career')


def second_year(C, least, **_):
    t = C.bat_card
    t = t.assign(yr=t.year - t.groupby('pid').year.transform('min'))
    if C.fmt == 'T20':
        t = t[t.groupby('pid').year.transform('min') >= 2009]
    t = t[t.yr <= 4]
    n = t.groupby(['pid', 'yr']).size().unstack(fill_value=0)
    ok = n.index[(n[[0, 1, 2]] >= least).all(axis=1)]
    t = t[t.pid.isin(ok)]
    t = t[C.mine_hash(t.pid)]
    bars, base = [], t.yr.isin([0, 2]).to_numpy()
    for k in range(5):
        r, s = ratio(t.runs, t.out * t.par, (t.yr == k).to_numpy(), base & (t.yr != k).to_numpy(), t.pid)
        bars.append([k + 1, 100 * (r - 1), 100 * s])
    return average(C, t, (t.yr == 1).to_numpy(), base, bars=bars) | dict(axis='year of his career')


def old(C, **_):
    t = C.bat_card
    dob = pd.read_parquet(OUT / 'people.parquet').dropna(subset=['dob']).drop_duplicates('id').set_index('id').dob
    b = pd.to_datetime(t.pid.map(dob), errors='coerce')
    t = t.assign(age=(pd.to_datetime(t.date) - b).dt.days / 365.25)
    t = t[t.age.notna() & C.mine_hash(t.pid)]
    base = t.age.between(28, 33, inclusive='left').to_numpy()
    t = t[t.pid.isin(set(t.pid[base]) & set(t.pid[t.age >= 35]))]
    base, bars = t.age.between(28, 33, inclusive='left').to_numpy(), []
    for a, b in ((22, 25), (25, 28), (28, 31), (31, 33), (33, 35), (35, 37), (37, 39), (39, 45)):
        x = t.age.between(a, b, inclusive='left').to_numpy()
        if x.sum() > 50:
            r, s = ratio(t.runs, t.out * t.par, x, base & ~x, t.pid)
            bars.append([f'{a}–{b - 1}' if b < 45 else '39+', 100 * (r - 1), 100 * s])
    return average(C, t, (t.age >= 35).to_numpy(), base, bars=bars) | dict(axis='age')


def after_duck(C, **_):
    t = C.bat_card
    t = t[t.half == C.part].copy()
    t['nth'] = t.groupby(['mid', 'pid']).cumcount()
    f = t[t.nth == 0].set_index(['mid', 'pid'])
    s = t[t.nth == 1]
    k = pd.MultiIndex.from_arrays([s.mid, s.pid])
    runs, out = f.runs.reindex(k).to_numpy(), f.out.reindex(k).to_numpy()
    on = (runs == 0) & (out == 1)
    bars = []
    for lo, hi in ((0, 0), (1, 9), (10, 29), (30, 59), (60, 400)):
        x = (runs >= lo) & (runs <= hi)
        x = on if hi == 0 else x
        r, w = ratio(s.runs, s.out * s.par, x, ~x, s.pid)
        bars.append(['duck' if hi == 0 else f'{lo}–{hi}' if hi < 400 else f'{lo}+', 100 * (r - 1), 100 * w])
    return average(C, s, on, ~on, bars=bars) | dict(axis='first innings')


def form(C, role, **_):
    t = C.innings_each[role == 'bowl']
    t = t.groupby(['mid', 'date', 'part', 'id'] + (['inn'] if role == 'bat' else []), as_index=False).v.sum()
    if role == 'bowl':
        t['v'] = -t.v
    t = t.sort_values(['id', 'date', 'mid'] + (['inn'] if role == 'bat' else []), kind='stable').reset_index(drop=True)
    n = t.groupby('id').v.transform('size').to_numpy()
    t, n = t[n >= 20].reset_index(drop=True), n[n >= 20]
    who, mine = pd.factorize(t.id)[0], (t.part == C.part).to_numpy()
    k = np.arange(len(t)) - np.r_[0, np.flatnonzero(np.diff(who)) + 1][who]

    def stat(v, full=False):
        c = np.cumsum(np.r_[0, v])
        i = np.arange(len(v))
        last = np.where(k >= 5, c[i] - c[np.maximum(i - 5, 0)], np.nan)
        base = (np.bincount(who, weights=v)[who] - last - v) / (n - 6)
        hot, y = last / 5 - base, v - base
        ok = mine & (k >= 5)
        q = np.quantile(hot[ok], np.linspace(0, 1, 6))
        on, off = ok & (hot >= q[4]), ok & (hot <= q[1])
        if not full:
            return y[on].mean() - y[off].mean()
        return np.nan_to_num(hot), np.nan_to_num(y), ok, q, on, off
    v = t.v.to_numpy()
    rng, null, order = np.random.default_rng(5), [], np.arange(len(v))
    for _ in range(COPIES):                                                                    # the same innings in any old order
        null.append(stat(v[np.lexsort((rng.random(len(v)), who))]))
    hot, y, ok, q, on, off = stat(v, True)
    e, se = level(y, on, off, who)
    e -= np.mean(null)
    bars = []
    for i in range(5):
        x = ok & (hot >= q[i]) & (hot <= q[i + 1])
        bars.append([['coldest fifth', '2', '3', '4', 'hottest fifth'][i], y[x].mean(), y[x].std() / np.sqrt(x.sum())])
    return verdictless(e, se, ok.sum(), runs=e / 2, bars=bars, axis='last five', chance=float(np.mean(null)))


def eighty_seven(C, **_):
    t = C.card('bat')
    t = t[(t.half == C.part) & (t.team == 'Australia') & t.out.astype(bool) & t.runs.between(80, 94)]
    n = np.array([(t.runs == s).sum() for s in range(80, 95)])
    e = n[7] / np.delete(n, 7).mean()
    se = e * np.sqrt(1 / max(n[7], 1) + 1 / np.delete(n, 7).sum())
    m = 2 * C.all[(C.all.half == C.part) & ((C.all['first'] == 'Australia') | (C.all.second == 'Australia'))].shape[0]
    return verdictless(100 * (e - 1), 100 * se, n.sum(), runs=(n[7] - np.delete(n, 7).mean()) * C.cost / m, bars=[[s, x, np.sqrt(x)] for s, x in zip(range(80, 95), n)], axis='score', zero=False)


def tired(C, long, short, **_):
    d = C.d[C.d.live]
    last = C.d.groupby('innings').tail(1)
    info = last.set_index(['match', 'inn'])
    key = pd.MultiIndex.from_arrays([d.match, d.inn - 1])
    was, field = info.over.reindex(key).to_numpy() + 1, info.bowl.astype(str).reindex(key).to_numpy() == d.bat.astype(str).to_numpy()
    early = (d.over < 10).to_numpy() & field
    on, off = early & (was >= long), early & (was <= short)
    p = C.p(d, 'who')
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    bars = []
    for lo, hi in ((0, 50), (50, 80), (80, 100), (100, 120), (120, 150), (150, 400)):
        q, s = ungrouped(d.wkt, p, early & (was >= lo) & (was < hi), off, d.match)
        bars.append([f'{lo}–{hi - 1}' if hi < 400 else f'{lo}+', 100 * (q - 1), 100 * s])
    return wicket_result(C, d, e, se, on, off, p, bars=bars, axis='overs in the field')


def load(C, heavy, light, **_):
    d = C.d[C.d.live & (C.d.pos <= 7) & (C.d.inn >= 1)]
    b = C.d[~(C.d.wide | C.d.nb)].groupby(['match', 'inn', 'bowler_id'], observed=True).size()
    side = C.d.groupby(['match', 'inn']).bowl.first().astype(str)
    n = b.reindex(pd.MultiIndex.from_arrays([d.match, d.inn - 1, d.striker_id.astype(str)])).fillna(0).to_numpy()
    field = side.reindex(pd.MultiIndex.from_arrays([d.match, d.inn - 1])).to_numpy() == d.bat.astype(str).to_numpy()
    y = C.y(d, 'who')
    on, off = field & (n >= heavy), field & (n < light)
    e, se = gap(y, on, off, d.bat_code)
    bars = []
    ever = np.isin(d.bat_code, d.bat_code[on])
    for lo, hi in ((0, 1), (1, 60), (60, 120), (120, 180), (180, 900)):
        x = field & ever & (n >= lo) & (n < hi)
        q, s = level(y, x, off & ever, d.match)
        bars.append(['none' if hi == 1 else f'{lo // 6}–{hi // 6 - 1}' if hi < 900 else f'{lo // 6}+', 100 * q, 100 * s])
    return value_result(C, d, -e, se, on, bars=bars, axis='overs he had just bowled')


def rest(C, short, long, **_):
    d = C.d[C.d.live & C.d.pace]
    m = C.all
    played = pd.concat([m[['mid', 'date', 'end', f'xi{k}']].explode(f'xi{k}').rename(columns={f'xi{k}': 'id'}) for k in (1, 2)]).sort_values('date', kind='stable')
    played['gap'] = (pd.to_datetime(played.date) - pd.to_datetime(played.groupby('id').end.shift())).dt.days
    link = json.load(open(OUT / 'link.json'))
    g = played.drop_duplicates(['mid', 'id']).set_index(['mid', 'id']).gap
    ids = d.bowler_id.astype(str)
    days = g.reindex(pd.MultiIndex.from_arrays([d.mid.astype(str), ids.map(link).fillna(ids)])).to_numpy()
    y = C.y(d, 'full')
    on, off = days <= short, (days >= long) & (days <= 30)
    e, se = gap(y, on, off, d.bowl_code)
    bars = []
    for lo, hi in ((0, 2), (3, 4), (5, 7), (8, 14), (15, 30), (31, 90), (91, 400)):
        q, s = level(y, (days >= lo) & (days <= hi), off, d.match)
        bars.append([f'{lo}–{hi}', 100 * q, 100 * s])
    return value_result(C, C.d, e, se, on, bars=bars, axis='days since his last match')


def bowling_captain(C, **_):
    t = C.card('bowl')
    caps = C.all[['mid', 'cap1', 'cap2']].dropna()
    led = set(zip(caps.mid, caps.cap1)) | set(zip(caps.mid, caps.cap2))
    xi = C.all[['mid', 'xi1', 'xi2', 'date', 'year', 'half']]
    team = t.groupby(['mid', 'team']).balls.sum()
    t = t.groupby(['mid', 'team', 'pid'], as_index=False).agg(balls=('balls', 'sum'), half=('half', 'first'), year=('year', 'first'))
    t['all'] = team.reindex(pd.MultiIndex.from_arrays([t.mid, t.team])).to_numpy()
    t['led'] = [k in led for k in zip(t.mid, t.pid)]
    free = t[~t.led].groupby('pid').agg(b=('balls', 'sum'), a=('all', 'sum'), n=('mid', 'size'))
    regular = free.index[(free.b / free.a >= .12) & (free.n >= 10)]
    span = t[t.led].groupby('pid').year.agg(['min', 'max', 'size'])
    span = span[span['size'] >= 5]
    lo, hi = t.pid.map(span['min']), t.pid.map(span['max'])
    t = t[t.pid.isin(regular) & (t.half == C.part) & (t.year >= lo - 3) & (t.year <= hi + 3)]
    on = t.led.to_numpy()
    r, se = ratio(t.balls, t['all'], on, ~on, t.pid)
    return verdictless(-100 * (r - 1), 100 * se, on.sum(), bars=[['not captain', 0, 0], ['captain', 100 * (r - 1), 100 * se]], averages=[round(float(100 * t.balls[k].sum() / t['all'][k].sum()), 1) for k in (on, ~on)])


# ------------------------------------------------------------------------------------------------------------------ whole matches
def side(C, a, only=None, less=None, flip=False, comp=None, **_):
    s = C.mine
    if comp:
        s = s[s.comp == comp]
    s = s[{'toss': s.toss == s.side, 'first': s['first'], 'second': ~s['first'], 'home': s.h > 0}.get(a, s.side == a)]
    if a == 'home':
        s = s.assign(res=s.res0)
    sign = -1 if flip else 1
    if not only:
        e, se = one(s.res)
        by = [[f'{y}s', *one(g.res)] for y, g in s.groupby(s.year // 10 * 10) if len(g) >= 40]
        return win_result(e, se, len(s), bars=by if len(by) > 2 else [['no edge', 0, 0], ['on trial', e, se]], axis='decade' if len(by) > 2 else '')
    x, y = s[s.eval(only)], s[s.eval(less)]
    e, se = two(x.res, y.res)
    return win_result(sign * e, se, len(x), len(x) / len(s), bars=[['the rest', *one(y.res)], ['on trial', 100 * x.res.mean(), 100 * np.sqrt(spread(x.res, y.res) / len(x))]], others=len(y))


def toss_choice(C, right, country=None, **_):
    s = C.mine
    s = s[(s.toss == s.side) & s.choice.isin(['bat', 'field'])]
    if country:
        s = s[s.country == country]
    x, y = s[s.choice == right], s[s.choice != right]
    e, se = two(x.res, y.res)
    name = {'bat': 'batted first', 'field': 'bowled first'}
    bars = [[name['field' if right == 'bat' else 'bat'], *one(y.res)], [name[right], *one(x.res)]]
    return win_result(e, se, len(s), .5 * len(x) / len(s), bars=bars, chose=100 * len(x) / len(s))


def innings_table(C):
    m = C.all[(~C.all.assoc) & (C.all.result != 'no result')]
    return m.assign(i=m.inns.map(json.loads))


def chase_range(C, lo, hi, **_):
    s = C.sides.set_index(['mid', 'side'])
    rows = []
    for r in innings_table(C)[lambda x: x.half == C.part].itertuples():
        if len(r.i) == 4:
            team = r.i[3][0]
            need = sum(x[1] for x in r.i[:3] if x[0] != team) - sum(x[1] for x in r.i[:3] if x[0] == team) + 1
            rows.append((need, s.res[(r.mid, team)], s.pts[(r.mid, team)]))
    t = pd.DataFrame(rows, columns=['need', 'res', 'pts'])
    x = t[t.need.between(lo, hi)]
    e, se = one(-x.res)
    bars = [[f'{a}–{b}', *one(t.res[t.need.between(a, b)])] for a, b in ((50, 99), (100, 149), (150, 199), (200, 249), (250, 299), (300, 399), (400, 600))]
    return win_result(e, se, len(x), .5 * len(x) / (C.all.half == C.part).sum(), bars=bars, axis='target', won=100 * (x.pts == 1).mean(), lost=100 * (x.pts == 0).mean())


def home_trend(C, since, **_):
    s = C.mine
    s = s[(s.h > 0) & (s.year >= since)]
    b, V = ols((s.year.to_numpy(float)[:, None] - 2000) / 10, s.res0.to_numpy() * 100)
    step = 10 if C.fmt != 'T20' else 4
    bars = [[f'{y}–{str(y + step - 1)[2:]}', *one(g.res0)] for y, g in s.groupby(s.year // step * step) if len(g) > 25]
    return win_result(-b[1], np.sqrt(V[1, 1]), len(s), bars=bars, axis='home side’s edge')


def lbw_umpires(C, local, neutral, **_):
    t = C.card('bat')
    m = C.all.set_index('mid')
    t = t[(t.half == C.part) & t.out.astype(bool)]
    home = t.mid.map(m.home)
    t = t[(home != '')].assign(away=(home != t.team), lbw=(t.how == 'lbw') * 1.)
    S, cells = [], []
    c = codes(t.mid)
    for lo, hi in (local, neutral):
        for k in (t.away, ~t.away):
            x = (t.year.between(lo, hi) & k).to_numpy()
            S += [total(t.lbw.to_numpy() * x, *c), total(1. * x, *c)]
    S = np.stack(S, 1)
    q = lambda t: (t[0] / t[1]) / (t[2] / t[3])
    e, se = sums(lambda t: 100 * (q(t[:4]) / q(t[4:]) - 1), S)
    bars = [[n, *sums(lambda t: 100 * (q(t) - 1), S[:, k:k + 4])] for n, k in (('two local umpires', 0), ('two neutral', 4))]
    old_ = S.sum(0)
    extra = (q(old_[:4]) / q(old_[4:]) - 1) * old_[0] / (t.mid[t.year.between(*local)].nunique())
    return verdictless(e, se, old_[0], runs=extra * C.cost, bars=bars)


def fits(C, X, y, pick, names=None):
    """How much more one standardised thing is worth than another, in points of win chance."""
    b, V = ols(X, y)
    i, j = pick
    e = 100 * (b[i] - b[j])
    se = 100 * np.sqrt(V[i, i] + V[j, j] - 2 * V[i, j])
    return e, se, [[names[1], 100 * b[j], 100 * np.sqrt(V[j, j])], [names[0], 100 * b[i], 100 * np.sqrt(V[i, i])]]


def first_innings(C):
    """One row a match: the first innings' balls joined to the batting side's result."""
    s = C.mine
    s = s[s['first']].set_index('mid')
    d = C.d[C.d.inn == 0]
    end = d.groupby('mid', observed=True).tail(1)
    end = end.assign(final=end.tot + end.runs + end.extras, lost=end.down + (end.kind != ''), mid=end.mid.astype(str)).set_index('mid')
    legal = (~(d.wide | d.nb)).groupby(d.mid.astype(str)).sum()
    t = s.join(end[['final', 'lost', 'overs']], how='inner')
    t['legal'] = legal.reindex(t.index)
    t['done'] = (t.legal >= t.overs * 6) | (t.lost >= 10)
    t = t[t.done & (t.overs == {'ODI': 50, 'T20': 20}[C.fmt])]
    lvl = t.final.groupby([t.comp, t.year // 2]).transform('mean')
    t['above'] = t.final - lvl
    return t, d


def at_over(d, over):
    a = d[d.over >= over].drop_duplicates('innings')
    a = a[a.over == over]
    return a.assign(mid=a.mid.astype(str)).set_index('mid')


def finish(C, last, **_):
    t, d = first_innings(C)
    n = {'ODI': 50, 'T20': 20}[C.fmt]
    t = t.join(at_over(d, n - last)[['tot']], how='inner')
    t = t[t.legal >= n * 6]
    late = (t.final - t.tot).to_numpy(float)
    a = t.above.to_numpy(float) / 30
    b, V = ols(np.column_stack([late, a, a ** 2, a ** 3]), t.res.to_numpy())
    X = np.column_stack([np.ones(len(t)), a, a ** 2, a ** 3])
    lr = late - X @ np.linalg.lstsq(X, late, rcond=None)[0]
    yr = t.res.to_numpy() - X @ np.linalg.lstsq(X, t.res.to_numpy(), rcond=None)[0]
    q = np.quantile(lr, np.linspace(0, 1, 6))
    bars = [[['weakest finish', '2', '3', '4', 'strongest finish'][i], *one(yr[(lr >= q[i]) & (lr <= q[i + 1])])] for i in range(5)]
    return win_result(2000 * b[1], 2000 * np.sqrt(V[1, 1]), len(t), bars=bars, axis='for the same total')


def sequences(C):
    """Results in order, +1, 0 or -1: a series from one side's view, or a team's season in a league."""
    s = C.sides
    out = {}
    x = s[(s.series != '') & s['first'].notna()]
    ref = x.drop_duplicates('series').set_index('series').side
    x = x[x.side == x.series.map(ref)]
    for k, g in x.groupby('series'):
        if len(g) >= 3:
            out[k] = (2 * g.pts.to_numpy() - 1, g)
    if C.fmt == 'T20':
        lg = s[~s.comp.isin(['T20I'])]
        for k, g in lg.groupby(['comp', 'season', 'side']):
            if len(g) >= 5:
                out[' '.join(k)] = (2 * g.pts.to_numpy() - 1, g)
    keys = list(out)
    return {k: out[k] for k, ok in zip(keys, C.mine_hash(keys)) if ok}


def habit(C, **_):
    q, pairs_, wins = [], [], []
    for x, _g in sequences(C).values():
        k = len(x)
        fair = (x.sum() ** 2 - (x ** 2).sum()) / (k * (k - 1))                                # the same results in any order
        q.append((x[:-1] * x[1:]).sum() - (k - 1) * fair)
        pairs_.append(k - 1)
        wins += [(a, b, x.mean()) for a, b in zip(x, x[1:])]
    e, se = sums(lambda t: 50 * t[0] / t[1], np.stack([q, pairs_], 1).astype(float))
    t = np.array(wins)
    bars = [[n, 50 * (t[t[:, 0] == v, 1] - t[t[:, 0] == v, 2]).mean(), 50 * t[t[:, 0] == v, 1].std() / np.sqrt((t[:, 0] == v).sum())] for n, v in (('after a defeat', -1), ('after a win', 1))]
    return win_result(e, se, int(sum(pairs_)), bars=bars, sequences=len(q))


def first_match(C, **_):
    rows = [(x[0] * x[2:].mean(), x[1] * x[2:].mean()) for x, g in sequences(C).values()]
    a = np.array(rows)
    e, se = one((a[:, 0] - a[:, 1]) / 2)
    return win_result(e, se, len(a), bars=[['won the second', *one(a[:, 1] / 2)], ['won the first', *one(a[:, 0] / 2)]])


def dead(C, **_):
    s = C.sides
    rows, live = [], []
    x = s[(s.series != '') & (s.of >= 3)]
    for k, g in x.groupby('series'):
        g = g[g.side == g.side.iloc[0]]
        lead, n = 0, len(g)
        for i, r in enumerate(g.itertuples()):
            if abs(lead) > n - i:
                rows.append((r.half, r.res if lead > 0 else -r.res))
            elif lead:
                live.append((r.half, r.res if lead > 0 else -r.res))
            lead += int(np.sign(r.pts - .5))
    a, b = (np.array([v for h, v in t if h == C.part]) for t in (rows, live))
    e, se = one(-a)
    return win_result(e, se, len(a), len(a) / (len(C.mine) / 2), bars=[['leading, still alive', *one(b)], ['already won', *one(a)]])


def thrashing(C, **_):
    s = C.sides
    m = C.all.set_index('mid')
    size = {k: margin(m.loc[k]) for k in s.mid[s.series != ''].unique()}
    heavy = lambda b: b[1] == 'innings' or (b[1] == 'runs' and b[0] >= {'TEST': 200, 'ODI': 100}[C.fmt]) or (C.fmt == 'ODI' and b[1] == 'wickets' and b[0] >= 8)
    a, b = [], []
    for k, g in s[s.series != ''].groupby(['series', 'side']):
        for r, n in zip(g.itertuples(), g.iloc[1:].itertuples()):
            if n.half == C.part and r.pts == 0 and size[r.mid]:
                (a if heavy(size[r.mid]) else b).append(n.res)
    e, se = two(a, b)
    return win_result(-e, se, len(a), len(a) / len(C.mine), bars=[['after a narrower defeat', *one(b)], ['after a thrashing', *one(a)]])


def time_out(C, **_):
    d = C.d[C.d.live]
    ipl = ((d.comp == 'IPL') & (d.year >= 2010)).to_numpy()
    other = d.comp.isin(['T20I', 'NTB', 'BBL']).to_numpy()
    w, mid = d.over.isin([6, 7, 8, 13, 14, 15]).to_numpy(), d.over.between(9, 12).to_numpy()
    S = np.stack([total(np.asarray(x, float) * k, *codes(d.match)) for k in (ipl & w, ipl & mid, other & w, other & mid) for x in (d.wkt, d.p_who)], 1)
    r, se = sums(lambda t: (t[0] / t[1]) / (t[2] / t[3]) / ((t[4] / t[5]) / (t[6] / t[7])), S)
    bars = [[n, *(lambda q: (100 * (q[0] - 1), 100 * q[1]))(ungrouped(d.wkt, d.p_who, a & w, a & mid, d.match))] for n, a in (('no time-outs', other), ('IPL', ipl))]
    x = d[ipl]
    return wicket_result(C, x, r, se, w[ipl], mid[ipl], x.p_who, bars=bars)


def big_stand(C, **_):
    t = C.card('stand')
    t = t[t.half == C.part].sort_values(['mid', 'inn', 'wkt'])
    g = t.groupby(['mid', 'inn'])
    t['next'], t['after'] = g.runs.shift(-1), g.wkt.shift(-1)
    t['par'] = (g.runs.transform('sum') - t.runs - t.next + 60) / (g.runs.transform('size') - 2 + 2)
    t = t[(t.after == t.wkt + 1) & t.wkt.between(1, 8)]
    on, off = (t.runs >= 100).to_numpy(), t.runs.between(20, 60).to_numpy()
    c, w = codes(t.mid), t.wkt.to_numpy(int) - 1

    def test(on):
        S = np.stack([total(np.asarray(x, float) * (k & (w == i)), *c) for i in range(8) for k in (on, off) for x in (t.next, t.par)], 1)

        def f(v):
            v = v.reshape(8, 4)
            T = np.maximum(v[:, 1] + v[:, 3], 1e-9)
            return (v[:, 0] * v[:, 3] / T).sum() / (v[:, 2] * v[:, 1] / T).sum()
        return sums(f, S)
    r, se = test(on)
    bars = []
    for lo, hi in ((0, 9), (10, 19), (20, 60), (61, 99), (100, 149), (150, 700)):
        q, s = test(t.runs.between(lo, hi).to_numpy())
        bars.append([f'{lo}–{hi}' if hi < 700 else f'{lo}+', 100 * (q - 1), 100 * s])
    return verdictless(-100 * (r - 1), 100 * se, on.sum(), runs=-(r - 1) * t.next[on].mean() * on.sum() / (2 * t.mid.nunique()), bars=bars, axis='runs in the stand before')


def run_out(C, n, **_):
    d = C.d[C.d.live]
    near = d.there.to_numpy() & (d.since <= n).to_numpy()
    on, off = near & d.ro.to_numpy(), near & ~d.ro.to_numpy()
    p = C.p(d, 'full')
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    return wicket_result(C, d, e, se, on, off, p, bars=[['after other wickets', 0, 0], ['after a run-out', 100 * (e - 1), 100 * se]])


def last_wicket(C, big, small, **_):
    d = C.d[C.d.live]
    x = C.d[C.d.down == 9]
    runs = (x.runs + x.extras).groupby([x.match, x.inn]).sum()
    bowl = C.d.groupby(['match', 'inn']).bowl.first().astype(str)
    key = pd.MultiIndex.from_arrays([d.match, d.inn - 1])
    stand = runs.reindex(key).to_numpy()
    early = (d.over < 10).to_numpy() & (bowl.reindex(key).to_numpy() == d.bat.astype(str).to_numpy())
    on, off = early & (stand >= big), early & (stand <= small)
    p = C.p(d, 'who')
    e, se = ungrouped(d.wkt, p, on, off, d.match)
    bars = []
    for lo, hi in ((0, 4), (5, 10), (11, 20), (21, 39), (40, 69), (70, 300)):
        q, s = ungrouped(d.wkt, p, early & (stand >= lo) & (stand <= hi), off, d.match)
        bars.append([f'{lo}–{hi}' if hi < 300 else f'{lo}+', 100 * (q - 1), 100 * s])
    return wicket_result(C, d, e, se, on, off, p, bars=bars, axis='runs for the last wicket')


# -------------------------------------------------------------------------------------------------------------- plans and selection
def double(C, over, most, **_):
    t, d = first_innings(C)
    t = t.join(at_over(d, over)[['tot', 'down']], how='inner')
    x = t[t.down <= most]
    r, se = sums(lambda v: v[0] / v[1], np.stack([x.final, 2 * x.tot], 1).astype(float))
    bars = [[k if k < 6 else '6+', *(lambda q: (100 * (q[0] - 1), 100 * q[1]))(sums(lambda v: v[0] / v[1], np.stack([g.final, 2 * g.tot], 1).astype(float)))] for k, g in t.groupby(t.down.clip(upper=6))]
    return verdictless(100 * (r - 1), 100 * se, len(x), bars=bars, axis='wickets down at 30 overs', equal=True)


def in_hand(C, over, **_):
    t, d = first_innings(C)
    t = t.join(at_over(d, over)[['tot', 'down']], how='inner')
    lvl = t.tot - t.tot.groupby([t.comp, t.year // 2]).transform('mean')
    e, se, bars = fits(C, np.column_stack([z(-t.down.to_numpy(float)), z(lvl.to_numpy(float))]), t.res.to_numpy(), (1, 2), ('wickets in hand', 'runs on the board'))
    b, _v = ols(np.column_stack([-t.down, lvl]), (t.final - t.tot).to_numpy(float))
    return win_result(e, se, len(t), bars=bars, axis='win chance for a typical step up', a_wicket=float(b[1]), step=[float(t.down.std()), float(lvl.std())])


def phases(C, pp, death, **_):
    d = C.d[C.d.inn < 2]
    v = d.runs + d.extras - C.cost * (d.kind != '')
    legal = ~(d.wide | d.nb)
    s = C.mine
    win = s[s['first'] & (s.pts != .5)].set_index('mid').pts
    out = {}
    for name, k in (('pp', d.over < pp), ('middle', (d.over >= pp) & (d.over < death)), ('death', d.over >= death)):
        g = pd.DataFrame({'mid': d.mid.astype(str)[k], 'inn': d.inn[k], 'v': v[k], 'n': legal[k]}).groupby(['mid', 'inn']).sum().unstack()
        out[name] = (g.v / g.n.clip(lower=1))
    ok = out['pp'].dropna().index.intersection(out['death'].dropna().index).intersection(out['middle'].dropna().index).intersection(win.index)
    won = {k: ((x.loc[ok, 0] > x.loc[ok, 1]) == (win[ok] == 1)).to_numpy(float) for k, x in out.items()}
    e, se = one(won['pp'] - won['death'])
    return win_result(e, se, len(ok), bars=[[n, *one(won[k])] for n, k in (('powerplay', 'pp'), ('middle overs', 'middle'), ('death', 'death'))], axis='% won by the side that won it', zero=False)


def early(C, pp, mid, **_):
    t, d = first_innings(C)
    f = d[d.kind != '']
    w = {n: f[k].groupby(f.mid[k].astype(str)).size().reindex(t.index).fillna(0).to_numpy(float) for n, k in (('a', f.over < pp), ('b', (f.over >= pp) & (f.over < mid)), ('c', f.over >= mid))}
    b, V = ols(np.column_stack([w['a'], w['b'], w['c']]), -t.res.to_numpy())
    e, se = 100 * (b[1] - b[2]), 100 * np.sqrt(V[1, 1] + V[2, 2] - 2 * V[1, 2])
    none = -t.res[w['a'] == 0]
    return win_result(e, se, len(t), bars=[[n, 100 * b[i], 100 * np.sqrt(V[i, i])] for i, n in ((1, 'powerplay'), (2, 'middle overs'), (3, 'death'))], axis='what a wicket adds',
                      none_early=100 * float((1 - t.pts[w['a'] == 0]).mean()), none_n=int(len(none)))


def rotation(C, **_):
    d = C.d[C.d.live & (C.d.inn < 2)]
    g = pd.DataFrame({'mid': d.mid.astype(str), 'inn': d.inn, 'dot': (d.runs == 0) * 1., 'four': (d.runs >= 4) * 1.}).groupby(['mid', 'inn']).mean().unstack()
    s = C.mine
    win = s[s['first'] & (s.pts != .5)].set_index('mid').pts
    g = g.dropna()
    ok = g.index.intersection(win.index)
    g, won = g.loc[ok], win[ok] == 1
    a, b = (((g[c, 0] < g[c, 1]) if c == 'dot' else (g[c, 0] > g[c, 1])) == won for c in ('dot', 'four'))
    e, se = one(a.to_numpy(float) - b.to_numpy(float))
    return win_result(e, se, len(ok), bars=[['more boundaries', *one(b)], ['fewer dots', *one(a)]], axis='% won by the side with', zero=False)


def follow_on(C, lead, **_):
    s = C.sides.set_index(['mid', 'side'])
    rows = []
    for r in innings_table(C)[lambda x: (x.half == C.part) & (x.year >= 1946)].itertuples():
        if len(r.i) >= 3 and r.i[0][0] != r.i[1][0]:
            up = r.i[0][1] - r.i[1][1]
            if up >= lead:
                rows.append((r.mid, r.year, up, r.i[2][0] == r.i[1][0], (r.i[0][3] + r.i[1][3]) / 6, s.pts[(r.mid, r.i[0][0])], s.exp[(r.mid, r.i[0][0])]))
    t = pd.DataFrame(rows, columns=['mid', 'year', 'lead', 'enforced', 'overs', 'pts', 'exp'])
    again = (~t.enforced).to_numpy(float)
    b, V = ols(np.column_stack([again, t.lead / 100, t.exp, t.overs / 100, (t.year - 2000) / 10]), t.pts.to_numpy())
    new = t[t.year >= 2005]
    return win_result(100 * b[1], 100 * np.sqrt(V[1, 1]), len(t), .5 * again.sum() / (C.all.half == C.part).sum(), bars=[['enforced it', *one(t.pts[t.enforced])], ['batted again', *one(t.pts[~t.enforced])]], axis='% of the points', zero=False,
                      enforced=int(t.enforced.sum()), again_now=100 * float((~new.enforced).mean()), lost=[int((t.pts[t.enforced] == 0).sum()), int((t.pts[~t.enforced] == 0).sum())])


def declare(C, overs, **_):
    from sklearn.linear_model import LogisticRegression
    s = C.sides.set_index(['mid', 'side'])
    rows = []
    for r in innings_table(C)[lambda x: (x.half == C.part) & (x.year >= 1960)].itertuples():
        if len(r.i) == 4 and r.i[2][2] < 10 and r.i[2][3] > 60 and r.i[2][0] != r.i[3][0]:
            team = r.i[2][0]
            need = sum(x[1] for x in r.i[:3] if x[0] == team) - sum(x[1] for x in r.i[:3] if x[0] != team) + 1
            gone = sum(x[3] for x in r.i[:3]) / 6
            if need > 100 and 150 < gone < 440:
                rows.append((need, 450 - gone, s.pts[(r.mid, team)], s.exp[(r.mid, team)], r.i[2][1] / r.i[2][3] * 6))
    t = pd.DataFrame(rows, columns=['need', 'left', 'pts', 'exp', 'rate'])

    def X(need, left_):
        n, l = (need - 350) / 100, (left_ - 100) / 50
        return np.column_stack([n, l, n * l, l ** 2, (t.exp - .5) * 4])

    def fit(w):
        m = LogisticRegression(max_iter=500).fit(X(t.need, t.left), (2 * t.pts).astype(int), sample_weight=w)
        f = lambda a, b: m.predict_proba(X(a, b)) @ np.array([0, .5, 1])
        step = lambda k: f(t.need + k * t.rate.clip(2, 6), t.left - k)
        return [100 * np.average(step(k) - step(0), weights=w) for k in (-20, -10, 10, 20)]
    e = fit(np.ones(len(t)))
    rng = np.random.default_rng(9)
    boot = np.array([fit(rng.multinomial(len(t), np.ones(len(t)) / len(t)) + 1e-9) for _ in range(120)])
    se = boot.std(0)
    return win_result(e[2], se[2], len(t), .5 * len(t) / (C.all.half == C.part).sum(), bars=[['20 overs sooner', e[0], se[0]], ['10 sooner', e[1], se[1]], ['when they did', 0, 0], ['10 later', e[2], se[2]], ['20 later', e[3], se[3]]],
                      axis='change in the points', drawn=100 * float((t.pts == .5).mean()), lost=100 * float((t.pts == 0).mean()), won=100 * float((t.pts == 1).mean()))


def elevens(C):
    """Per match and side: the players, as the ball table knows them."""
    link = json.load(open(OUT / 'link.json'))
    back = {}
    for c, k in link.items():
        back.setdefault(k, []).append(c)
    s = C.sides
    s = s[s.mid.isin(set(C.all.mid[C.all.balls.fillna(False).astype(bool)]))]
    return s, back


def squad(C, tables):
    """Adds up each eleven's records from its other matches: tables = {name: (match, player) -> number}."""
    s, back = elevens(C)
    s = s[s.half == C.part].reset_index(drop=True)
    x = s[['mid', 'xi']].explode('xi')
    x['row'] = x.index
    x = x[x.xi.notna()]
    x['id'] = [back.get(p, [p]) for p in x.xi]
    x = x.explode('id')
    out = {}
    for n, t in tables.items():
        mean = t.groupby('id').rec.mean() if 'rec' in t else t
        out[n] = pd.Series(mean.reindex(x.id).to_numpy(), index=x.row).fillna(0).groupby(level=0).sum()
    for n, v in out.items():
        s[n] = v.reindex(s.index).fillna(0)
    return s


def per_game(C, role, what):
    """A player's value a match, wickets priced in, pulled towards average: other matches only, near enough (the match itself is one of many)."""
    t = C.innings_each[role == 'bowl'].groupby(['mid', 'id'])[what].sum().reset_index()
    g = t.groupby('id')[what]
    n = g.transform('size') - 1
    t['rec'] = (g.transform('sum') - t[what]) / (n + 10)
    return t.set_index(['mid', 'id'])


def eleven_gap(C, tables):
    """One row a match: the first side's sum less the second's, leaving the match itself out of every record."""
    s, back = elevens(C)
    s = s[s.half == C.part].reset_index(drop=True)
    x = s[['mid', 'xi']].explode('xi').dropna()
    x['id'] = [back.get(p, [p]) for p in x.xi]
    x = x.explode('id')
    for n, t in tables.items():
        k = pd.MultiIndex.from_arrays([x.mid, x.id])
        g = t.reset_index().groupby('id').rec.mean()
        v = t.rec.reindex(k).to_numpy()
        v = np.where(np.isnan(v), g.reindex(x.id).to_numpy(), v)                               # in the eleven, but did not bat or bowl
        s[n] = pd.Series(np.nan_to_num(v), index=x.index).groupby(level=0).sum().reindex(s.index).fillna(0)
    a, b = s[s['first']].set_index('mid'), s[~s['first']].set_index('mid')
    ok = a.index.intersection(b.index)
    out = pd.DataFrame({n: a.loc[ok, n] - b.loc[ok, n] for n in tables})
    out['pts'], out['h'] = a.loc[ok, 'pts'] - .5, a.loc[ok, 'h']
    return out


def bat_bowl(C, **_):
    t = eleven_gap(C, dict(bat=per_game(C, 'bat', 'v0'), bowl=per_game(C, 'bowl', 'v0')))
    e, se, bars = fits(C, np.column_stack([z(-t.bowl), z(t.bat), t.h]), t.pts.to_numpy(), (1, 2), ('bowling', 'batting'))
    return win_result(e, se, len(t), bars=bars, axis='win chance for a typical edge', spread=[float(t.bowl.std()), float(t.bat.std())])


def sr_avg(C, **_):
    t = eleven_gap(C, dict(fast=per_game(C, 'bat', 'r0'), safe=per_game(C, 'bat', 'w0'), bowl=per_game(C, 'bowl', 'v0')))
    e, se, bars = fits(C, np.column_stack([z(t.fast), z(t.safe), z(-t.bowl), t.h]), t.pts.to_numpy(), (1, 2), ('scoring fast', 'not getting out'))
    return win_result(e, se, len(t), bars=bars, axis='win chance for a typical edge', spread=[float(t.fast.std()), float(t.safe.std())])


def experience(C, **_):
    s = C.sides[['mid', 'date', 'side', 'xi', 'comp']]
    x = s.explode('xi').dropna(subset=['xi'])
    x['caps'] = x.groupby('xi').cumcount()
    caps = x.groupby(level=0).caps.apply(lambda v: np.log1p(v).mean())
    s = C.sides.assign(caps=caps)
    s = s[(s.half == C.part)]
    a, b = s[s['first']].set_index('mid'), s[~s['first']].set_index('mid')
    gap_ = (a.caps - b.caps.reindex(a.index))
    ok = gap_.notna()
    x, y = z(gap_[ok].to_numpy()), a.res[ok].to_numpy()
    b_, V = ols(x[:, None], y)
    q = np.quantile(x, np.linspace(0, 1, 6))
    bars = [[['far less', 'less', 'level', 'more', 'far more'][i], *one(y[(x >= q[i]) & (x <= q[i + 1])])] for i in range(5)]
    return win_result(100 * b_[1], 100 * np.sqrt(V[1, 1]), int(ok.sum()), bars=bars, axis='caps against the other side')


def same_team(C, **_):
    s = C.sides
    g = s.groupby(['comp', 'side'])
    prev = g.shift()
    days = (pd.to_datetime(s.date) - pd.to_datetime(prev.end)).dt.days
    ok = (prev.pts == 1) & (days <= 60) & (s.half == C.part) & s.xi.map(lambda v: len(v) >= 11)
    x = s[ok]
    changes = np.array([11 - len(set(a) & set(b)) for a, b in zip(x.xi, prev.xi[ok])])
    a, b = x.res[changes == 0], x.res[changes >= 2]
    e, se = two(a, b)
    return win_result(e, se, len(a) + len(b), len(a) / len(C.mine), bars=[[k if k < 4 else '4+', *one(x.res[changes == k] if k < 4 else x.res[changes >= 4])] for k in range(5)], axis='changes after a win')


def bowlers(C, need, share, **_):
    t = C.innings_each[1].groupby(['mid', 'id']).balls.sum().reset_index()
    g = t.groupby('id').balls
    mean, n = g.mean(), g.size()
    s, back = elevens(C)
    apps = s[['mid', 'xi']].explode('xi').groupby('xi').size()
    s = s[(s.half == C.part) & s.xi.map(lambda v: len(v) >= 11)]
    load = {k: mean.reindex(v).max() * min(1, n.reindex(v).max() / max(apps.get(k, 1), 1)) for k, v in ((k, back.get(k, [k])) for k in apps.index)}
    k = s.xi.map(lambda v: sum((load.get(p) or 0) >= share for p in v if load.get(p) == load.get(p))).to_numpy()
    a, b = s.res[k >= need], s.res[k < need]
    e, se = two(a, b)
    lo = need - 2
    return win_result(e, se, len(s), len(a) / len(s), bars=[[f'{lo} or fewer' if i == lo else f'{i}' if i < need + 1 else f'{i}+', *one(s.res[(k <= i) if i == lo else (k == i) if i < need + 1 else (k >= i)])] for i in range(lo, need + 2)], axis='bowlers picked')


def new_captain(C, **_):
    s = C.sides.dropna(subset=['cap'])
    s = s.assign(no_=s.groupby(['side', 'cap']).cumcount())
    long = s[s.groupby(['side', 'cap']).no_.transform('max') >= 14]
    k = long.side + long.cap
    x = long[C.mine_hash(k)]
    a, b = x.res[x.no_ < 5], x.res[x.no_.between(5, 14)]
    e, se = two(a, b)
    return win_result(e, se, len(a), bars=[[f'{lo + 1}–{lo + 5}', *one(x.res[x.no_.between(lo, lo + 4)])] for lo in (0, 5, 10, 15, 20)], axis='matches in charge')


# --------------------------------------------------------------------------------------------------------------- teams and big games
def unpredictable(C, comp=None, **_):
    s = C.mine
    s = s[s.comp == comp] if comp else s
    big = {'Australia', 'England', 'India', 'New Zealand', 'Pakistan', 'South Africa', 'Sri Lanka', 'West Indies'}
    s = s[s.side.isin(big) & s.opp.isin(big)].assign(shock=lambda x: abs(x.res))
    e, se = two(s.shock[s.side == 'Pakistan'], s.shock[s.side != 'Pakistan'])
    return verdictless(e, se, (s.side == 'Pakistan').sum(), bars=[[k, *one(g.shock)] for k, g in sorted(s.groupby('side'), key=lambda x: x[1].shock.mean())], axis='points of surprise a match', zero=False)


def favourites(C, **_):
    s = C.mine
    s = s[s.exp > .55]
    a, b = s.res[~s.ko.astype(bool)], s.res[s.ko.astype(bool)]
    e, se = two(a, b)
    return win_result(e, se, len(b), len(b) / len(s), bars=[['group games', *one(a)], ['knockouts', *one(b)]], axis='favourites, against their odds')


def lottery(C, **_):
    m = pd.read_parquet(OUT / 'matches.parquet')
    m = m[(m.comp.isin(['ODI', 'T20I'])) & ~m.assoc & (m.year >= 2005) & (m.winner != '') & (m.half == C.part)]
    lo = m[['first', 'second']].min(axis=1)
    m = m.assign(a=lo, p=lo + ' ' + m[['first', 'second']].max(axis=1), g=np.where(lo == m['first'], m.e1 - m.e2, m.e2 - m.e1), w=(m.winner == lo) * 1.)
    m['yr'] = m.year // 4
    k = [m.p, m.yr]
    strong = m.groupby(k).g.transform('mean')                                                   # one view of who is stronger, for both formats
    m = m[abs(strong) > 25]
    won = np.where(strong[m.index] > 0, m.w, 1 - m.w)
    odi = (m.comp == 'ODI').to_numpy()
    e, se = gap(100 * won, odi, ~odi, m.p + m.yr.astype(str))
    return win_result(e, se, len(m), bars=[['T20Is', *one(won[~odi])], ['ODIs', *one(won[odi])]], axis='% won by the stronger side', zero=False)


def sena(C, **_):
    d = C.d[C.d.live & (C.d.pos <= 7) & C.d.country.isin(SENA)]
    d = d[d.bat.astype(str) != d.country.astype(str)]
    asian = d.bat.isin(['India', 'Pakistan', 'Sri Lanka', 'Bangladesh', 'Afghanistan']).to_numpy()
    y = C.y(d, 'who', plain=True)
    e, se = level(y, asian, ~asian, d.match)
    t = d.groupby(d.bat.astype(str))
    bars = []
    for k, g in t:
        if len(g) > 3000:
            c, n = codes(g.match)
            q, s = sums(lambda v: v[0] / v[1], np.stack([total(y[g.index].to_numpy(), c, n), total(np.ones(len(g)), c, n)], 1))
            bars.append([k, 100 * q, 100 * s])
    return value_result(C, d, -e, se, asian, bars=sorted(bars, key=lambda b: b[1]), axis='visiting top sevens, runs per 100 balls beyond their records')


# ----------------------------------------------------------------------------------------- some players are different: named on one half, tested on the other
def repeat(C, by, what, least, gap=None, among=None, **_):
    if C.part == 'look':
        return None
    parts = []
    for part in ('look', 'confirm'):
        d = C.balls(part) if part == 'look' else C.d
        d = d[d.live]
        if among:
            d = d[d.eval(among)]
        if gap == 'weak_bowler':
            r = -C.of(C.record('bowl'), d, 'bowler_id')
            g = pd.Series(r < np.nanmedian(r), index=d.index)
        else:
            g = d.eval(gap).astype(bool) if gap else pd.Series(True, index=d.index)
        # against the same man elsewhere: `who` where the situation is the point, `full` where it isn't
        y = (100 * (d.wkt - C.p(d, 'full')) if gap is None else 100 * (d.wkt - C.p(d, 'sit'))) if what == 'wkt' else C.y(d, 'full', what)
        t = pd.DataFrame({**{k: d[k].astype(str) for k in by}, 'g': g, 'y': y, 'n': 1})
        if gap is None:
            t['y'] -= t.groupby(by[0]).y.transform('mean')
            a = t.groupby(by)[['y', 'n']].sum()
            a = a.assign(e=a.y / a.n, w=a.n)
        else:
            t['y'] -= t.groupby('g').y.transform('mean')
            a = t.groupby(by + ['g'])[['y', 'n']].sum().unstack().fillna(0)
            a = pd.DataFrame({'e': a.y[True] / a.n[True].clip(lower=1) - a.y[False] / a.n[False].clip(lower=1), 'w': a.n[True], 'o': a.n[False]})
            a = a[a.o >= least / 2]
        parts.append(a[a.w >= (least if part == 'look' else least / 3)])
        del d, t
    a = parts[0].join(parts[1], lsuffix='1', rsuffix='2', how='inner')
    w = np.sqrt(a.w1 * a.w2).to_numpy(float)
    x, y = a.e1.to_numpy(), a.e2.to_numpy()
    x, y = x - np.average(x, weights=w), y - np.average(y, weights=w)
    slope = (w * x * y).sum() / (w * x * x).sum()
    se = np.sqrt(((w * x * (y - slope * x)) ** 2).sum()) / (w * x * x).sum()
    r = (w * x * y).sum() / np.sqrt((w * x * x).sum() * (w * y * y).sum())
    q, bars = np.quantile(x, np.linspace(0, 1, 6)), []
    unit = 100 if what != 'wkt' else 1
    for i in range(5):
        k = (x >= q[i]) & (x <= q[i + 1])
        m = np.average(y[k], weights=w[k])
        bars.append([['bottom fifth', '2', '3', '4', 'top fifth'][i], unit * m, unit * np.sqrt((w[k] ** 2 * (y[k] - m) ** 2).sum()) / w[k].sum(), unit * np.average(x[k], weights=w[k])])
    top = x >= np.quantile(x, .9)
    games = {'TEST': 60, 'ODI': 30, 'T20': 18}[C.fmt]                                           # balls a man faces or bowls in one match, about
    edge = slope * np.average(x[top], weights=w[top])
    return verdictless(100 * slope, 100 * se, len(a), runs=edge * games * (C.cost / 100 if what == 'wkt' else 1) * (.25 if len(by) > 1 and by[1] == 'bowler_id' else 1), bars=bars, axis='their edge on the look half', corr=float(r), before=True)


def lucky(C, least, **_):
    if C.part == 'look':
        return None
    s = C.sides.dropna(subset=['cap'])
    s = s.assign(w=(s.toss == s.side) * 1.)
    t = s.groupby(['cap', 'half']).w.agg(['mean', 'size']).unstack()
    a = t[(t['size'] >= least).all(axis=1)]['mean']
    n = t['size'].loc[a.index]
    x, y, w = a['look'].to_numpy() - .5, a['confirm'].to_numpy() - .5, np.sqrt(n['look'] * n['confirm']).to_numpy(float)
    slope = (w * x * y).sum() / (w * x * x).sum()
    se = np.sqrt(((w * x * (y - slope * x)) ** 2).sum()) / (w * x * x).sum()
    q = np.quantile(x, np.linspace(0, 1, 5))
    bars = [[['unluckiest quarter', '2', '3', 'luckiest quarter'][i], *one(y[(x >= q[i]) & (x <= q[i + 1])]), 100 * x[(x >= q[i]) & (x <= q[i + 1])].mean()] for i in range(4)]
    return verdictless(100 * slope, 100 * se, len(a), bars=bars, axis='tosses won on the look half', before=True)


# -------------------------------------------------------------------------------------------------------------------------- run
def run(part, fmt, only=()):
    C, out, path = Court(fmt, part), {}, OUT / f'{part}_{fmt}.json'
    if only and path.exists():
        out = json.load(open(path, encoding='utf-8'))
    out['_'] = dict(cost=C.cost, prior=C.prior, swing=C.swing, matches=int(((C.all.half == part) & ~C.all.assoc).sum()), balls=int(C.d.live.sum()), ball_matches=int(C.d.match.nunique()))
    for c in CLAIMS:
        if c['test'] == 'pairs' or fmt not in c['par'] or (only and c['id'] not in only):
            continue
        par, seen = c['par'][fmt], c['seen'].get(fmt)
        try:
            if seen == 'associates' and part == 'confirm':
                r = globals()[c['test']](C, d=C.fresh, id=c['id'], **par)
            else:
                r = globals()[c['test']](C, id=c['id'], **par)
            out[c['id']] = r
            print(f"{c['id']:20s} {r['est']:8.2f} ± {r['se']:.2f}  n={r['n']}  runs={r['runs']}  win={r['win']}" if r else f"{c['id']:20s} (needs both parts)", flush=True)
        except Exception as e:
            print(f"{c['id']:20s} FAILED {type(e).__name__}: {e}", flush=True)
            if only:
                raise
    json.dump(out, open(path, 'w', encoding='utf-8'))


if __name__ == '__main__':
    if sys.argv[1] == 'verdicts':
        import myth_verdicts
        myth_verdicts.main()
    else:
        run(sys.argv[1], sys.argv[2], sys.argv[3:])
