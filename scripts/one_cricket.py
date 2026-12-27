"""One Cricket: one model of every ball on file (men's Tests, ODIs, T20Is, 11 T20 leagues) that gives each player a few hidden
skills shared by every format, and from them says how he would do in a format he has hardly played or never played.

Two steps, both here:

1. `par(...)`: how often each thing should happen on a ball (a wicket, a four, a six, other runs), given the format, innings, over,
   wickets down, how long the batter has been in, the season, the ground and the opponent. A multiplicative model fitted by turns.
   Every player is then a table of counts: what happened and what par expected, in each format.
2. `Skills`: a factor model of those tables. The log of each player's rate against par in each format is
       what his kind of player averages + loadings x his hidden skills + a bit that belongs to that format alone,
   with the chance noise of the counts taken off. Fitted by EM; missing formats are simply not observed.

    python scripts/heavy.py scripts/one_cricket.py cache     # the balls as small arrays, in raw/one_cricket/ (about a minute)
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))

TASKS = ['TEST', 'ODI', 'T20I', 'IPL', 'BBL', 'NTB', 'FRAN', 'SMA']
TASK = {'TEST': 0, 'ODI': 1, 'T20I': 2, 'IPL': 3, 'BBL': 4, 'NTB': 5, 'SMA': 7}      # every other league is FRAN
MET = ['wkt', 'rot', 'four', 'six']                                                  # rot: runs that are not from a 4 or a 6
KINDS = ['bowled', 'caught', 'lbw', 'stumped', 'hit wicket', 'caught and bowled']


def cache(out):
    import pandas as pd
    from every_ball import GROUPS, root
    parts, comps = [], sum(GROUPS.values(), [])
    for k, c in enumerate(comps):
        d = pd.read_parquet(root() / 'every_ball' / f'{c}.parquet',
                            columns=['mid', 'date', 'venue', 'inn', 'over', 'striker_id', 'bowler_id', 'runs', 'extras', 'byes', 'wide', 'kind'])
        g = d.groupby(['mid', 'inn'], sort=False)
        fell = (d.kind != '').astype('int8')
        down = (fell.groupby([d.mid, d.inn], sort=False).cumsum() - fell).clip(0, 9)
        ok = (~d.wide).astype('int16')
        bf = ok.groupby([d.mid, d.inn, d.striker_id], sort=False).cumsum() - ok
        parts.append(pd.DataFrame(dict(comp=np.int8(k), task=np.int8(TASK.get(c, 6)), match=c + d.mid, venue=d.venue.fillna('?'),
                                       day=(pd.to_datetime(d.date) - pd.Timestamp('2000-01-01')).dt.days.astype('int16'),
                                       inn=d.inn.clip(0, 3).astype('int8'), over=d.over.clip(0, 200).astype('int16'), down=down.astype('int8'),
                                       bf=bf.astype('int16'), bat=d.striker_id, bowl=d.bowler_id, runs=d.runs.astype('int8'),
                                       extra=(d.extras - d.byes).clip(0, 5).astype('int8'), wide=d.wide, wkt=d.kind.isin(KINDS))))
        del d, g
    d = pd.concat(parts, ignore_index=True)
    for c in ('match', 'venue'):
        d[c] = pd.factorize(d[c])[0].astype('int32')
    code, ids = pd.factorize(pd.concat([d.bat, d.bowl], ignore_index=True))
    d['bat'], d['bowl'] = code[:len(d)].astype('int32'), code[len(d):].astype('int32')
    out.mkdir(exist_ok=True)
    np.savez(out / 'balls.npz', ids=np.array(ids, dtype='U40'), comps=np.array(comps), **{c: d[c].to_numpy() for c in d})
    print(len(d), 'balls', len(ids), 'players', d.match.nunique(), 'matches')


def balls(before=None):
    """The cached balls as a dict of arrays; `before` (days since 2000) keeps only earlier matches."""
    from every_ball import root
    z = np.load(root() / 'one_cricket' / 'balls.npz')
    d = {k: z[k] for k in z.files}
    ids, comps = d.pop('ids'), d.pop('comps')
    if before is not None:
        keep = d['day'] < before
        d = {k: v[keep] for k, v in d.items()}
    d['ids'], d['comps'] = ids, comps
    return d


def phase(d):
    """0 start, 1 middle, 2 end: the powerplay and the death in T20s; first 10 and last 10 overs in ODIs; the new ball in Tests."""
    o, t = d['over'], d['task']
    return np.where(t == 0, np.where(o % 80 < 20, 0, 1), np.where(t == 1, np.where(o < 10, 0, np.where(o < 40, 1, 2)),
                                                                    np.where(o < 6, 0, np.where(o < 16, 1, 2)))).astype('int8')


def codes(*cols):
    """One code for each combination of the columns, packed to 0..n-1."""
    x = np.zeros(len(cols[0]), 'int64')
    for c in cols:
        x = x * (int(c.max()) + 1) + c
    u, inv = np.unique(x, return_inverse=True)
    return inv.astype('int32'), len(u)


def outcomes(d):
    r = d['runs']
    four, six = r == 4, r == 6
    return [d['wkt'].astype('float32'), np.where(four | six, 0, r).astype('float32'), four.astype('float32'), six.astype('float32')]


def par(d, rounds=6):
    """Expected count of each outcome on each ball, twice: as the batter's par (everything but him) and as the bowler's par.

    Returns (bat, bowl), each a list of arrays in the order of MET. Balls that were wides are left at 0."""
    live = ~d['wide']
    n = len(live)
    t = d['task']
    ob = np.where(t == 0, np.minimum(d['over'] // 10, 12), np.where(t == 1, d['over'] // 5, d['over'] // 2))
    bfb = np.digitize(d['bf'], [5, 15, 30, 60, 120])
    year = d['day'] // 365
    F = [(codes(t, d['inn'], ob, d['down']), (4, 20)), (codes(t, bfb), (4, 20)), (codes(d['comp'], year), (4, 20)),
         (codes(t == 0, d['venue']), (25, 150)), (codes(t, d['bat']), (6, 60)), (codes(t, d['bowl']), (12, 100))]
    bat, bowl = [], []
    for m, y in enumerate(outcomes(d)):
        y = np.where(live, y, 0)
        eff = [np.zeros(c[1], 'float32') for c, _ in F]
        base = y.sum() / live.sum()
        lin = np.where(live, np.float32(base), 0).astype('float32')
        for r in range(rounds):
            for j, ((c, size), k) in enumerate(F):
                lin /= np.exp(eff[j])[c]
                e = np.bincount(c, lin, size)
                o = np.bincount(c, y, size)
                kk = k[0] if m in (0, 3) else k[1]
                eff[j] = np.log((o + kk) / (e + kk)).astype('float32')
                if j == 0:                       # the situation table is free to set the level
                    eff[j] = np.log((o + .5) / (e + .5)).astype('float32')
                lin *= np.exp(eff[j])[c]
        bat.append(lin / np.exp(eff[4])[F[4][0][0]])
        bowl.append(lin / np.exp(eff[5])[F[5][0][0]])
    return bat, bowl


class Skills:
    """log rate against par, player i, cell c:  x_i . B_c + L_c . z_i + s_ic,  z ~ N(0, I) of size k, s_ic ~ N(0, psi_c).

    `o`, `e` (players x cells) are counts and pars, `phi` how much more the counts scatter than Poisson. `g`, `gv` are extra cells that
    are plain averages (where he bats, how much he bowls) with their error variance; NaN where not seen."""

    def __init__(self, k=6, rounds=60, ridge=4., seed=0):
        self.k, self.rounds, self.ridge, self.seed = k, rounds, ridge, seed

    def fit(self, o, e, phi, x, g=None, gv=None):
        n, c = o.shape
        g, gv = (np.zeros((n, 0)), np.zeros((n, 0))) if g is None else (g, gv)
        self.nc, tot = c, c + g.shape[1]
        rng = np.random.default_rng(self.seed)
        self.L = rng.normal(0, .1, (tot, self.k))
        self.B = np.zeros((tot, x.shape[1]))
        self.B[:c, 0] = np.log((o.sum(0) + 1) / (e.sum(0) + 1))
        self.B[c:, 0] = np.nanmean(g, 0)
        self.psi = np.full(tot, .05)
        eta = np.log((o + 5 * np.exp(self.B[:c, 0])) / (e + 5))
        for r in range(self.rounds):
            y, w = self.pseudo(o, e, phi, eta, g, gv)
            m, V, s, sv, d = self.post(y, w, x)
            # loadings and means of each cell, given the skills
            H = np.concatenate([x, m], 1)
            hh = np.einsum('nc,ni,nj->cij', d, H, H, optimize=True)
            hh[:, -self.k:, -self.k:] += np.einsum('nc,nij->cij', d, V, optimize=True)
            pen = np.diag(np.r_[np.full(x.shape[1], 1e-3), np.full(self.k, self.ridge)])
            W = np.linalg.solve(hh + pen, np.einsum('nc,nc,ni->ci', d, np.nan_to_num(y), H, optimize=True)[..., None])[..., 0]
            self.B, self.L = W[:, :x.shape[1]], W[:, x.shape[1]:]
            seen = w > 0
            self.psi = np.maximum((np.where(seen, s**2 + sv, 0).sum(0) + 2 * .02) / (seen.sum(0) + 2), 1e-4)
            eta = (x @ self.B.T + m @ self.L.T + s)[:, :c]
        # rotate the skills so they are uncorrelated and ordered by how much they explain
        u, sing, vt = np.linalg.svd(self.L, full_matrices=False)
        self.L = u * sing
        return self

    def pseudo(self, o, e, phi, eta, g, gv):
        """Working values and precisions: the usual normal stand-in for a Poisson count around the current estimate."""
        eta = np.clip(eta, -4, 3)
        mu = e * np.exp(eta)
        with np.errstate(divide='ignore', invalid='ignore'):
            y = np.where(e > 0, eta + np.clip((o - mu) / np.maximum(mu, 1e-9), -5, 5), 0)
            return np.concatenate([y, np.nan_to_num(g)], 1), np.concatenate([mu / phi, np.where(np.isfinite(g), 1 / gv, 0)], 1)

    def post(self, y, w, x):
        d = np.where(w > 0, 1 / (1 / np.maximum(w, 1e-12) + self.psi), 0)      # precision of a cell about its skills
        P = np.eye(self.k) + np.einsum('nc,ci,cj->nij', d, self.L, self.L, optimize=True)
        V = np.linalg.inv(P)
        r = y - x @ self.B.T
        m = np.einsum('nij,nj->ni', V, (d * r) @ self.L)
        rr = r - m @ self.L.T
        a = np.where(w > 0, self.psi * w / (1 + self.psi * w), 0)               # share of what is left that is his own
        lv = np.einsum('ci,nij,cj->nc', self.L, V, self.L, optimize=True)
        return m, V, a * rr, np.where(w > 0, self.psi / (1 + self.psi * w), self.psi) + a**2 * lv, d

    def predict(self, o, e, phi, x, g=None, gv=None, steps=8):
        """Mean and variance of the log rate against par in every count cell, and the hidden skills with their variances."""
        n, c = o.shape
        g, gv = (np.zeros((n, 0)), np.zeros((n, 0))) if g is None else (g, gv)
        eta = np.zeros((n, c)) + (x @ self.B.T)[:, :c]
        for _ in range(steps):
            y, w = self.pseudo(o, e, phi, eta, g, gv)
            m, V, s, sv, d = self.post(y, w, x)
            eta = (x @ self.B.T + m @ self.L.T + s)[:, :c]
        a = np.where(w > 0, self.psi * w / (1 + self.psi * w), 0)
        lv = np.einsum('ci,nij,cj->nc', self.L, V, self.L, optimize=True)
        var = (1 - a)**2 * lv + np.where(w > 0, self.psi / (1 + self.psi * w), self.psi)
        return eta, var[:, :c], m, V


if __name__ == '__main__':
    from every_ball import root
    if sys.argv[1:] == ['cache']:
        cache(root() / 'one_cricket')
