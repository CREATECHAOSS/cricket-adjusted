"""Cricket Twins: every man's way of playing as a fingerprint measured against his own time, and who his nearest men are in any era.

    python scripts/heavy.py scripts/twins.py traits        # which traits repeat (discovery men only)
    from twins import Prints; p = Prints('test', 'bat'); p.fit(); f = p.shape(p.upto('2010-12-31'))

A trait is a ratio of two sums over a man's matches: what he did less what was usual (the same match, or the same place in the order over
that year and the four before it), over how often he could have done it. So it can be worked out at any date, or for any half of his
matches, and nothing later than a match is ever in its own yardstick. A few traits are one ratio less another (at home less away).

Trait estimates are noisy, so they are never compared raw. How much men truly differ, and which traits go together, comes from the
products of one half of each man's matches with the other half (luck does not repeat, so it drops out). Each man's fingerprint is then
the usual best guess given his own figures and that spread, with what is still unknown kept beside it. The distance between two men is
the expected gap between their true fingerprints: being unsure about a man makes him nobody's near twin.
"""
import csv
import hashlib
import json

import numpy as np
import pandas as pd

from twins_data import OUT, ROOT

GROUPS = [('test', 'bat'), ('test', 'bowl'), ('odi', 'bat'), ('odi', 'bowl')]
LEAST = {('test', 'bat'): 30, ('odi', 'bat'): 40, ('test', 'bowl'): 3000, ('odi', 'bowl'): 2000}      # innings, or balls bowled
REPEATS = 3.                                                       # a trait is used if its halves agree by this many standard errors


def held_out(pid):
    return int(hashlib.md5(f'twins {pid}'.encode()).hexdigest(), 16) % 2 == 1


def people():
    """id -> (left-handed or None, bowling style)."""
    out = {}
    with open(ROOT / 'data' / 'baselines' / 'test_people.csv', encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            out[r['id']] = (r['bats'], r['bowls'] or '')
    return out


def usual(num, den, year, group):
    """num/den over the same group in that year and the four before it, at every row."""
    t = pd.DataFrame(dict(a=np.asarray(num, float), b=np.asarray(den, float), y=np.asarray(year), g=group)).groupby(['g', 'y'])[['a', 'b']].sum().unstack('y', fill_value=0)
    a, b = (t[k].T.rolling(5, min_periods=1).sum().T for k in 'ab')
    whole = a.sum() / b.sum().replace(0, np.nan)
    r = ((a + 10 * whole) / (b + 10)).ffill(axis=1).bfill(axis=1).stack()
    return r.loc[pd.MultiIndex.from_arrays([group, year])].to_numpy()


def other(df, by, col):
    return (df.groupby(by)[col].transform('sum') - df[col]).to_numpy(float)


def batting(fmt):
    b = pd.read_parquet(OUT / f'{fmt}_b.parquet')
    w = pd.read_parquet(OUT / f'{fmt}_w.parquet')
    m = pd.read_parquet(OUT / f'{fmt}_m.parquet').set_index('key')
    b['date'] = b.mk.map(m.date)
    y = b.date.str[:4].astype(int)
    g = np.digitize(b.pos, (3, 5, 7, 8, 10))
    out = (b.how != 'no') * 1.
    b['outs'] = out
    level = usual(b.runs, out, y, np.zeros(len(b), int))
    A = np.maximum((other(b, 'mk', 'runs') + 5 * level) / (other(b, 'mk', 'outs') + 5), 12)
    one = np.ones(len(b))
    T = {}
    T['quality'] = (b.runs - out * A) / A, one
    T['pos'] = b.pos - 6., one
    know = b.balls.notna().to_numpy() & (b.balls.fillna(0) > 0).to_numpy()
    b['kr'], b['kb'] = np.where(know, b.runs, 0), np.where(know, b.balls.fillna(0), 0)
    pace = usual(b.kr, b.kb, y, np.zeros(len(b), int))
    pace = (other(b, 'mk', 'kr') + 150 * pace) / (other(b, 'mk', 'kb') + 150)
    T['speed'] = np.where(know, b.runs - b.kb * pace, 0), b.kb * pace
    kf = b.f4.notna().to_numpy() & (b.runs > 0).to_numpy()
    b['fr'], b['fo'], b['si'] = np.where(kf, b.runs, 0), np.where(kf, 4 * b.f4.fillna(0) + 6 * b.f6.fillna(0), 0), np.where(kf, 6 * b.f6.fillna(0), 0)
    share = usual(b.fo, b.fr, y, np.zeros(len(b), int))
    share = (other(b, 'mk', 'fo') + 300 * share) / (other(b, 'mk', 'fr') + 300)
    T['fours'] = b.fo - b.fr * share, b.fr
    T['sixes'] = b.si - b.fr * usual(b.si, b.fr, y, np.zeros(len(b), int)), b.fr
    sure = ((b.runs >= 10) | (out > 0)) * 1.
    T['start'] = ((b.runs < 10) & (out > 0)) - sure * usual(((b.runs < 10) & (out > 0)) * 1., sure, y, g), sure
    for k, lo, hi in (('goon', 20, 50), ('convert', 50, 100)):
        s = ((b.runs >= hi) | ((b.runs >= lo) & (out > 0))) * 1.
        T[k] = (b.runs >= hi) - s * usual((b.runs >= hi) * 1., s, y, g), s
    T['notout'] = (1 - out) - usual(1 - out, one, y, g), one
    for k in ('bowled', 'lbw', 'caught', 'stumped', 'runout'):
        T[k] = (b.how == k) - out * usual((b.how == k) * 1., out, y, g), out
    q = np.asarray(T['quality'][0], float)
    country = where(m)
    home = (b.team.to_numpy() == b.mk.map(country).to_numpy())
    T['home'] = (np.where(home, q, 0), home * 1., np.where(home, 0, q), ~home * 1.)
    late = (b.inn >= (3 if fmt == 'test' else 2)).to_numpy()
    T['late'] = (np.where(late, q, 0), late * 1., np.where(late, 0, q), ~late * 1.)
    bowled = w.groupby(['mk', 'pid']).balls.sum()
    side = w.groupby(['mk', 'team']).balls.sum()
    key = pd.MultiIndex.from_arrays([b.mk, b.pid])
    first = ~b.duplicated(['mk', 'pid'])
    tot = side.reindex(pd.MultiIndex.from_arrays([b.mk, b.team])).fillna(0).to_numpy()
    T['bowls'] = np.where(first & (tot > 0), bowled.reindex(key).fillna(0).to_numpy() / np.maximum(tot, 1), 0), (first & (tot > 0)) * 1.
    return b, T


def bowling(fmt):
    w = pd.read_parquet(OUT / f'{fmt}_w.parquet')
    b = pd.read_parquet(OUT / f'{fmt}_b.parquet')
    m = pd.read_parquet(OUT / f'{fmt}_m.parquet').set_index('key')
    w['date'] = w.mk.map(m.date)
    y = w.date.str[:4].astype(int)
    zero = np.zeros(len(w), int)
    T = {}
    rate = usual(w.wkts, w.balls, y, zero)
    rate = (other(w, 'mk', 'wkts') + 300 * rate) / (other(w, 'mk', 'balls') + 300)
    T['strike'] = w.wkts - w.balls * rate, w.balls * rate
    cost = usual(w.conc, w.balls, y, zero)
    cost = (other(w, 'mk', 'conc') + 200 * cost) / (other(w, 'mk', 'balls') + 200)
    T['economy'] = w.conc - w.balls * cost, w.balls * cost
    mb = np.where(w.maid.notna(), w.balls, 0)
    T['maidens'] = w.maid.fillna(0) * 6 - mb * usual(w.maid.fillna(0) * 6, mb, y, zero), mb
    w['ib'] = w.groupby(['mk', 'inn', 'team']).balls.transform('sum')
    T['load'] = w.balls / np.maximum(w.ib, 1) - .2, np.ones(len(w))
    T['opens'] = (w.nth <= 2) * 1. - .4, np.ones(len(w))
    five = usual((w.wkts >= 4) * 1., w.wkts, y, zero)
    T['bursts'] = (w.wkts >= 4) - w.wkts * five, w.wkts
    q, d = np.asarray(T['strike'][0], float), np.asarray(T['strike'][1], float)
    home = (w.team.to_numpy() == w.mk.map(where(m)).to_numpy())
    T['home'] = (np.where(home, q, 0), home * d, np.where(home, 0, q), ~home * d)
    late = (w.inn >= (3 if fmt == 'test' else 2)).to_numpy()
    T['late'] = (np.where(late, q, 0), late * d, np.where(late, 0, q), ~late * d)
    b['date'] = b.mk.map(m.date)
    out = (b.how != 'no') * 1.
    b['outs'] = out
    level = usual(b.runs, out, b.date.str[:4].astype(int), np.zeros(len(b), int))
    b['q'] = (b.runs - out * level) / level
    s = b.groupby(['mk', 'pid']).q.agg(['sum', 'size']).reindex(pd.MultiIndex.from_arrays([w.mk, w.pid])).fillna(0)
    first = ~w.duplicated(['mk', 'pid'])
    T['bats'] = np.where(first, s['sum'], 0), np.where(first, s['size'], 0)
    return w, T


def where(m):
    """Match -> the country it was played in, from the published match lists."""
    out = {}
    for f in ('tests/hist_tests_box.json', 'white-ball/hist_odi_box.json'):
        d = json.loads((ROOT / 'data' / f).read_text(encoding='utf-8'))
        c = {k: i for i, k in enumerate(d['match_cols'])}
        for r in d['matches']:
            out[r[c['date']], frozenset((d['teams'][r[c['t1']]], d['teams'][r[c['t2']]]))] = r[c['country']]
    isles = {'Barbados', 'Jamaica', 'Trinidad', 'Trinidad & Tobago', 'Trinidad and Tobago', 'Guyana', 'Antigua', 'St Lucia', 'Saint Lucia', 'Grenada', 'Dominica', 'St Kitts', 'St Vincent', 'West Indies'}
    fix = lambda x: 'West Indies' if x in isles else 'England' if x in ('Wales', 'United Kingdom') else x
    return pd.Series({k: fix(out.get((r.date, frozenset((r.t1, r.t2))), '')) for k, r in zip(m.index, m.itertuples())})


class Prints:
    def __init__(self, fmt, job):
        self.fmt, self.job = fmt, job
        d, T = (batting if job == 'bat' else bowling)(fmt)
        d = d.reset_index(drop=True)
        T = {k: tuple(np.asarray(x, float) for x in v) for k, v in T.items()}
        T = {k: v if len(v) == 4 else (*v, np.zeros(len(d)), np.zeros(len(d))) for k, v in T.items()}
        d['size'] = 1. if job == 'bat' else d.balls
        # one row for each man in each match
        code, rows = pd.factorize(pd.MultiIndex.from_arrays([d.mk, d.pid]))
        n = len(rows)
        add = lambda x: np.bincount(code, x, n)
        cols = {k: [add(x) for x in v] for k, v in T.items()}
        mk, pid = (rows.get_level_values(i) for i in (0, 1))
        self.date = pd.Series(d.date.to_numpy()).groupby(code).first().to_numpy().astype(str)
        self.size = add(d['size'])
        self.pos = add(d.pos if job == 'bat' else d.balls * 0)
        ball = pd.read_parquet(OUT / f'{fmt}_ball_{job}.parquet').set_index(['mk', 'pid'])
        ball = ball.reindex(rows).fillna(0)
        layer = [c[2:] for c in ball if c.startswith('b_')]
        for k in layer:
            cols['ball ' + k] = [ball['b_' + k].to_numpy(float), ball['n_' + k].to_numpy(float), np.zeros(n), np.zeros(n)]
        self.traits = list(cols)
        X = np.stack([np.stack(cols[k]) for k in self.traits])       # trait, (a, na, b, nb), row
        o = np.lexsort((mk, self.date, pid))
        self.X, self.date, self.size, self.pos = X[:, :, o], self.date[o], self.size[o], self.pos[o]
        self.men, self.who = np.unique(np.asarray(pid, str)[o], return_inverse=True)
        start = np.searchsorted(self.who, np.arange(len(self.men)))
        self.nth = np.arange(n) - start[self.who]
        self.card = np.array([not k.startswith('ball ') for k in self.traits])
        self.held = np.array([held_out(p) for p in self.men])
        self.keep = np.ones(len(self.traits), bool)

    def sums(self, on):
        """(trait, 4, man) sums over the rows chosen."""
        w = self.who[on]
        return np.stack([[np.bincount(w, x[on], len(self.men)) for x in t] for t in self.X])

    def upto(self, day):
        return self.date <= day

    def enough(self, on, share=1.):
        n = np.bincount(self.who[on], self.size[on], len(self.men))
        ok = n >= LEAST[self.fmt, self.job] * share
        if self.job == 'bat':
            ok &= np.bincount(self.who[on], self.pos[on], len(self.men)) / np.maximum(n, 1) <= 7.5
        return ok

    def raw(self, on):
        """Each man's figures and their error variance (inf where there is nothing to go on)."""
        S = self.sums(on)
        with np.errstate(divide='ignore', invalid='ignore'):
            a, b = S[:, 0] / S[:, 1], S[:, 2] / S[:, 3]
        two = self.X[:, 3].any(1)
        est = np.where(two[:, None], a - b, a)
        fa = np.where(np.isfinite(a), a, 0)
        fb = np.where(np.isfinite(b), b, 0)
        var = np.zeros(S[:, 0].shape)
        for t in range(len(est)):                                    # error: spread of his matches round his own rate, pooled over men
            for j, r, on2 in ((0, fa, True), (2, fb, two[t])):
                if on2:
                    x, n = self.X[t, j][on], self.X[t, j + 1][on]
                    s2 = ((x - r[t][self.who[on]] * n) ** 2).sum() / max(n.sum() - (S[t, j + 1] > 0).sum() * n.mean(), 1)
                    # rows of n chances each: variance of a man's rate = sum of his rows' variances / n²
                    with np.errstate(divide='ignore', invalid='ignore'):
                        var[t] += s2 / S[t, j + 1]
        est = np.where(np.isfinite(est) & np.isfinite(var), est, 0)
        return est, np.where(np.isfinite(var), var, np.inf)

    def fit(self, on=None, men=None, c=1., choose=True):
        """How men truly differ: from the products of the two halves of their matches. men: who may be learned from."""
        on = np.ones(len(self.who), bool) if on is None else on
        men = self.enough(on) & (~self.held if men is None else men)
        (e0, v0), (e1, v1) = (self.raw(on & (self.nth % 2 == h)) for h in (0, 1))
        K = len(self.traits)
        full, vf = self.raw(on)
        self.mu, self.sd, self.t, self.rel = np.zeros(K), np.ones(K), np.zeros(K), np.zeros(K)
        w = np.zeros_like(e0)
        for k in range(K):
            g = men & np.isfinite(v0[k]) & np.isfinite(v1[k])
            if g.sum() < 20:                                         # too few men to say (the balls, before 2001): not used
                continue
            s = 0.
            for _ in range(8):                                       # weights that favour men with more to go on
                ww = np.where(g, 1 / (s + v0[k] + v1[k] + 1e-12), 0)
                mu = (ww * (e0[k] + e1[k]) / 2)[g].sum() / ww[g].sum()
                p = (e0[k] - mu) * (e1[k] - mu)
                s = max((ww * p)[g].sum() / ww[g].sum(), 0)
            err = np.sqrt((ww[g] ** 2 * (p[g] - s) ** 2).sum()) / ww[g].sum()
            self.mu[k], self.t[k] = mu, s / err
            self.sd[k] = np.sqrt(max(s, 1e-12))
            self.rel[k] = s / (s + np.median(vf[k][g]))
            w[k] = np.sqrt(ww)
        if choose:
            self.keep = self.t > REPEATS
        z0, z1 = (np.where(w > 0, (e - self.mu[:, None]) / self.sd[:, None], 0) * w for e in (e0, e1))
        C = z0 @ z1.T
        n = w @ w.T
        C = (C + C.T) / np.maximum(2 * n, 1e-9)
        C = C[np.ix_(self.keep, self.keep)]
        C /= np.sqrt(np.outer(np.diag(C), np.diag(C)))
        C = np.clip(C, -.95, .95)
        np.fill_diagonal(C, 1)
        val, vec = np.linalg.eigh(C)
        C = (vec * np.maximum(val, .03)) @ vec.T
        s = np.sqrt(np.diag(C))
        self.cov = C / np.outer(s, s)
        self.c = c
        return self

    def shape(self, on):
        """Best guess at every man's true fingerprint, in units of the spread between men (0 is the average man), and what is left unknown."""
        e, v = self.raw(on)
        k = np.where(self.keep)[0]
        z = ((e[k] - self.mu[k, None]) / self.sd[k, None]).T
        d = (v[k] / self.sd[k, None] ** 2).T
        P, K = z.shape
        prec = np.where(np.isfinite(d), 1 / np.maximum(d, 1e-9), 0)
        inv = np.linalg.inv(self.cov)
        V = np.linalg.inv(inv + np.einsum('pk,kj->pkj', prec, np.eye(K)))
        return np.einsum('pkj,pj->pk', V, prec * z), V

    def weights(self, card):
        """How gaps count: between plain (every trait the same) and whitened (traits that go together share their say)."""
        k = self.card[self.keep] if card else np.ones(self.keep.sum(), bool)
        W = np.zeros((len(k), len(k)))
        W[np.ix_(k, k)] = np.linalg.inv(self.cov[np.ix_(k, k)] + self.c * np.eye(k.sum()))
        return W

    def gap(self, a, b, card=True):
        """Expected squared gap between men of shape a and men of shape b, as a share of that between two men picked at random."""
        W = self.weights(card)
        (za, Va), (zb, Vb) = a, b
        ua, ub = za @ W, zb @ W
        d = (ua * za).sum(1)[:, None] + (ub * zb).sum(1)[None] - 2 * ua @ zb.T
        d = d + np.einsum('kj,pjk->p', W, Va)[:, None] + np.einsum('kj,pjk->p', W, Vb)[None]
        return d / (2 * np.trace(W @ self.cov))


def main():
    for g in GROUPS:
        p = Prints(*g).fit()
        on = np.ones(len(p.who), bool)
        ok = p.enough(on)
        print(g, 'men', ok.sum(), 'discovery', (ok & ~p.held).sum())
        for k, t in enumerate(p.traits):
            print(f'   {t:14s} t {p.t[k]:6.1f}  sd {p.sd[k]:.3f}  reliability {p.rel[k]:.2f} {"" if p.keep[k] else "-"}')


if __name__ == '__main__':
    main()
