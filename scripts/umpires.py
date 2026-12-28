"""Did home umpires favour home sides? Models for umpires_build.py. Data: umpires_data.py.

    python scripts/heavy.py scripts/umpires.py check       # the one look at the countries kept back: data/umpires/check.json

THE RULE, committed on 28 December 2026 before any result from the countries kept back was seen. The model was settled on Tests and ODIs since
1970 in Australia, New Zealand, West Indies, Sri Lanka and Zimbabwe. What was known by then: Sacheti, Gregory-Smith and Paton (2014) found visitors
given out lbw 16% more than home batters with two home umpires in Tests and 10% with one, and Myth Lab's looser version of the question came out as
"can't tell" on all countries. So this isn't a blind test, only a separate one, and it is the first here to ask it of the rival below.

The number: how much two home umpires, against none, add to a visitor's odds of lbw rather than a dismissal no umpire decides (bowled, or caught away
from the keeper), beyond the same thing for home batters. The model knows the ground's country and decade, the innings, the batting order and the spin
bowled; it allows for the match, the batter, both sides' five-year habits and each country's own gap. A steady change over time in the visitors' gap is
always in it: that's the rival, "home advantage simply faded". Tests and ODIs are fitted apart and averaged by precision.

  1 lbw     On the countries kept back the number is above zero with its 95% range, and at least 5%.
  2 fade    There, a model with umpires and no fade foretells matches it hasn't seen better than one with a fade and no umpires.
  3 control Against bowled alone and against catches alone it is still at least half as big, and catches against bowled, which no umpire decides, move
            by less than half as much.
All three must hold, or the page isn't made. These are then reported whichever way they fall, each on every country:
  4 back    Home umpires returning (June 2020 to mid 2022) against the neutral years around them, 2015 to 2026.
  5 reviews Matches with reviews against matches without, in the years when some had them and others didn't (Tests 2008 to 2017).
  6 umpires Do umpires differ in how often men are lbw with them? Each one's odd matches against his even ones, set beside 1,000 shuffles of who stood
            where within the same format and three years. It holds only beyond 95% of the shuffles.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import splu

ROOT = Path(__file__).resolve().parent.parent
DIR, DATA = ROOT / '.refresh' / 'umpires', ROOT / 'data' / 'umpires'
DEVELOP = ['Australia', 'New Zealand', 'West Indies', 'Sri Lanka', 'Zimbabwe']            # looked at while the rule was written; every other host was not
SINCE = 1970


def load(fmt=None, hosts=None, since=SINCE, until=9999):
    m = pd.read_parquet(DIR / 'match.parquet')
    m = m[(m.home != '') & m.year.between(since, until)]
    if fmt:
        m = m[m.fmt == fmt]
    if hosts is not None:
        m = m[m.host.isin(hosts)]
    w = pd.read_parquet(DIR / 'wicket.parquet').drop(columns='fmt').rename(columns={'away': 'a'}).merge(m, on='mid')
    day = pd.to_datetime(w.date)
    w['t'] = (day.dt.year + day.dt.dayofyear / 366 - 1998) / 10                                # decades from 1998
    w['cell'] = pd.Categorical(w.host + (w.year // 10).astype(str) + w.fmt)                    # keeps its columns in every fold
    w['field'] = np.where(w.a, w.home, w.away)
    return m, w


def design(w, extra):
    """Fixed columns: the ground's country and decade, innings, tail, spin; then the away terms named in extra."""
    a = w.a.to_numpy(float)
    spin = w.spin.fillna(w.spin.mean()).to_numpy(float)
    dec = pd.get_dummies(w.cell).to_numpy(float)
    X = [dec, np.c_[w.inn >= 3, w.inn.isin([2, 4]), w.pos >= 8, w.pos >= 10, w.pos <= 3, spin].astype(float)]
    terms = {'away': a, 'odi': a * (w.fmt == 'ODI'), 'trend': a * w.t, 'home': a * w.n_home / 2, 'one': a * (w.n_home == 1), 'two': a * (w.n_home == 2),
             'drs': a * w.drs, 'drshome': a * w.drs * w.n_home / 2, 'u': w.n_home / 2, 'd': w.drs * 1.}
    return np.column_stack(X + [np.asarray(terms[k], float) for k in extra])


def fit(w, y, extra, var=None, steps=25, full=False, umpire_free=False):
    """Logistic model with random effects for the match, the batter, each side's bowling and batting in five years, and each country's own away gap."""
    X = design(w, extra)
    five = (w.year // 5).astype(str)
    code = lambda s: pd.factorize(s)[0]
    groups = [code(w.mid), code(w.pid), code(w.field + five + w.fmt), code(w.bat + five + w.fmt), code(w.host)]
    n, p = X.shape
    Z = [sparse.csr_matrix((np.ones(n) if j < 4 else w.a.to_numpy(float), (np.arange(n), g)), shape=(n, g.max() + 1)) for j, g in enumerate(groups)]
    A = sparse.hstack([sparse.csr_matrix(X)] + Z).tocsr()
    size = [z.shape[1] for z in Z]
    var = np.array([.05, .05, .03, .03, .005]) if var is None else np.array(var, float)
    at = np.cumsum([p] + size)
    b = np.zeros(A.shape[1])
    b[:p] = 0
    for step in range(steps):
        pen = np.concatenate([np.full(p, 1e-4)] + [np.full(k, 1 / v) for k, v in zip(size, var)])
        for _ in range(4 if step else 12):
            q = 1 / (1 + np.exp(-(A @ b)))
            H = (A.T @ sparse.diags(q * (1 - q)) @ A + sparse.diags(pen)).tocsc()
            lu = splu(H, permc_spec='MMD_AT_PLUS_A', diag_pivot_thresh=0, options=dict(SymmetricMode=True))
            d = lu.solve(A.T @ (y - q) - pen * b)
            b += d
            if abs(d).max() < 1e-6:
                break
        new = var.copy()
        rng = np.random.default_rng(1)                                              # traces by random probes: enough for a variance
        P = rng.choice([-1., 1.], size=(len(b), 40))
        D = (P * lu.solve(P)).mean(1)
        for j in range(len(size)):
            s = slice(at[j], at[j + 1])
            new[j] = np.clip(b[s] @ b[s] / max(size[j] - np.clip(D[s], 0, var[j]).sum() / var[j], 1e-3), 1e-4, 2)
        done = abs(np.log(new / var))[new > 3e-4].max(initial=0) < .02
        var = new
        if done:
            break
    if full:
        eta = A @ b
        if umpire_free:                                                         # what was expected before knowing the match: the match's own habit left out
            eta -= Z[0] @ b[at[0]:at[1]]
        return dict(beta=b, p=p, at=at, q=1 / (1 + np.exp(-eta)), var=var)
    k = len(extra)
    E = np.zeros((len(b), k))
    E[np.arange(p - k, p), np.arange(k)] = 1
    V = lu.solve(E)[p - k:p]
    return dict(b=dict(zip(extra, b[p - k:p])), V=V, se=dict(zip(extra, np.sqrt(np.diag(V)))), var=var.round(4).tolist(), n=n, y=int(y.sum()))


def pair(w, how, against=('bowled',)):
    k = w.how.isin([*how, *against])
    return w[k], w.how[k].isin(how).to_numpy(float)


def number(fmt, hosts, how=('lbw',), against=('bowled', 'caught'), extra=('away', 'trend', 'home'), want='home', **years):
    _, w = load(fmt, hosts, **years)
    r = fit(*pair(w, how, against), list(extra))
    return float(r['b'][want]), float(r['se'][want])


def together(rows):
    """Average by precision: [estimate, low, high] in logs."""
    b, s = np.array(rows).T
    v = 1 / (1 / s ** 2).sum()
    e = v * (b / s ** 2).sum()
    return [round(float(x), 4) for x in (e, e - 1.96 * v ** .5, e + 1.96 * v ** .5)]


def foretell(fmt, hosts, folds=5):
    """Log-likelihood on matches held back, umpires without a fade less a fade without umpires, match by match."""
    _, w = load(fmt, hosts)
    d, y = pair(w, ['lbw'], ['bowled', 'caught'])
    f = pd.factorize(d.mid)[0]
    f = np.random.default_rng(7).permutation(f.max() + 1)[f] % folds
    five = (d.year // 5).astype(str)
    names = [d.mid, d.pid, d.field + five + d.fmt, d.bat + five + d.fmt, d.host]
    out = {}
    for name, extra in (('umpires', ['away', 'home']), ('fade', ['away', 'trend'])):
        ll = np.zeros(len(d))
        for k in range(folds):
            ll[f == k] = predict(d, y, f != k, extra, names)
        out[name] = ll
    g = pd.Series(out['umpires'] - out['fade']).groupby(d.mid.to_numpy()).sum()
    return float(g.sum()), float(g.std() * len(g) ** .5)


def predict(d, y, train, extra, names):
    r = fit(d[train], y[train], extra, full=True)
    eta = (design(d, extra) @ r['beta'][:r['p']])[~train]
    for j, s in enumerate(names):
        known = pd.Series(r['beta'][r['at'][j]:r['at'][j + 1]], index=pd.factorize(s[train])[1])
        e = s[~train].map(known).fillna(0).to_numpy()
        eta += e * (d.a.to_numpy(float)[~train] if j == 4 else 1)
    q = 1 / (1 + np.exp(-eta))
    return np.where(y[~train] == 1, np.log(q), np.log(1 - q))


def umpires_repeat(shuffles=1000, seed=3, cell='', stand=False):
    """Each umpire's lbws above expected in his odd matches against his even ones."""
    top, bottom, meta = [], [], []
    for fmt in ('TEST', 'ODI'):
        m, w = load(fmt, since=1992)
        d, y = pair(w, ['lbw'], ['bowled', 'caught'])
        q = fit(d, y, ['away', 'trend'], full=True, umpire_free=True)['q']
        g = pd.DataFrame(dict(mid=d.mid, x=y - q, v=q * (1 - q))).groupby('mid').sum()
        m = m.set_index('mid').loc[g.index]
        top.append(g.x.to_numpy())
        bottom.append(g.v.to_numpy())
        meta.append(m.assign(cell=fmt + (m.year // 3).astype(str) + (m[cell] if cell else ''))[['u1', 'u2', 'cell', 'date']])
    x, v, meta = np.concatenate(top), np.concatenate(bottom), pd.concat(meta)
    order = np.argsort(meta.date.to_numpy(), kind='stable')
    x, v, meta = x[order], v[order], meta.iloc[order]
    who, names = pd.factorize(np.r_[meta.u1, meta.u2])
    who = who.reshape(2, -1)

    def score(who):
        long, i = who.T.ravel(), np.repeat(np.arange(len(x)), 2)
        turn = pd.Series(long).groupby(long).cumcount().to_numpy() % 2
        s = [[np.bincount(long[turn == t], z[i][turn == t], len(names)) for z in (x, v)] for t in (0, 1)]
        n = np.bincount(long, minlength=len(names))
        k = (n >= 20) & (s[0][1] > 0) & (s[1][1] > 0)
        a, b, wt = s[0][0][k] / s[0][1][k], s[1][0][k] / s[1][1][k], np.minimum(s[0][1][k], s[1][1][k])
        a, b = a - np.average(a, weights=wt), b - np.average(b, weights=wt)
        return (wt * a * b).sum() / np.sqrt((wt * a * a).sum() * (wt * b * b).sum()), int(k.sum())
    real, n = score(who)
    rng, cells = np.random.default_rng(seed), [np.flatnonzero(meta.cell.to_numpy() == c) for c in meta.cell.unique()]
    null = []
    for _ in range(shuffles):
        z = who.copy()
        for c in cells:
            z[:, c] = who[:, rng.permutation(c)]
        null.append(score(z)[0])
    if stand:                                                                       # the spread between umpires left once luck is taken out, in lbw odds
        long, i = who.T.ravel(), np.repeat(np.arange(len(x)), 2)
        a, b, n_ = np.bincount(long, x[i]), np.bincount(long, v[i]), np.bincount(long)
        k = n_ >= 20
        e = a[k] / b[k]
        e = e - np.average(e, weights=b[k])
        print('spread', round(float(np.sqrt(max(np.average(e ** 2, weights=b[k]) - k.sum() / b[k].sum(), 0))), 3))
    return dict(r=round(float(real), 3), umpires=n, chance=[round(float(q), 3) for q in np.quantile(null, [.5, .95])], beats=round(float(np.mean(np.array(null) < real)), 3))


def ceiling():
    """How much of home advantage umpires could be, worked out after the rule failed: every country, Tests and ODIs since 1970."""
    out = {}
    for name, k in (('lbw', {}), ('nofade', dict(extra=('away', 'home'))), ('control', dict(how=('caught',), against=('bowled',)))):
        rows = [number(f, None, **k) for f in ('TEST', 'ODI')]
        out[name] = dict(both=together(rows), TEST=together(rows[:1]), ODI=together(rows[1:]))
    m, w = load('TEST', until=1993)
    two = m[m.n_home == 2]
    v = w[w.mid.isin(two.mid)]
    lbw = [float((v.how.eq('lbw') & (v.a == a)).sum() / len(two)) for a in (True, False)]
    out['two_home_tests'] = dict(tests=len(two), lbw_away=round(lbw[0], 2), lbw_home=round(lbw[1], 2),
                                 won=round(float((two.res == 1).mean()), 3), lost=round(float((two.res == 0).mean()), 3))
    none = load('TEST', since=2002, until=2019)[0]
    none = none[none.n_home == 0]
    out['neutral_tests'] = dict(tests=len(none), won=round(float((none.res == 1).mean()), 3), lost=round(float((none.res == 0).mean()), 3))
    out['extra_lbws'] = [round(lbw[0] * (1 - np.exp(-x)), 2) for x in out['lbw']['TEST']]         # a Test, of the visitors' twenty wickets
    return out


def check():
    kept = sorted(set(load()[0].host) - set(DEVELOP))
    both = lambda **k: [number(f, kept, **k) for f in ('TEST', 'ODI')]
    out = dict(kept=kept, parts={}, matches={f: len(load(f, kept)[0]) for f in ('TEST', 'ODI')})
    for name, k in (('lbw', {}), ('bowled', dict(against=('bowled',))), ('caught', dict(against=('caught',))), ('control', dict(how=('caught',), against=('bowled',)))):
        rows = both(**k)
        out['parts'][name] = dict(both=together(rows), TEST=together(rows[:1]), ODI=together(rows[1:]))
    f = [foretell(x, kept) for x in ('TEST', 'ODI')]
    out['foretell'] = [round(f[0][0] + f[1][0], 2), round((f[0][1] ** 2 + f[1][1] ** 2) ** .5, 2)]
    e = {k: v['both'] for k, v in out['parts'].items()}
    out['holds'] = dict(lbw=e['lbw'][1] > 0 and e['lbw'][0] >= np.log(1.05), fade=out['foretell'][0] > 0,
                        control=min(e['bowled'][0], e['caught'][0]) >= e['lbw'][0] / 2 and abs(e['control'][0]) < abs(e['lbw'][0]) / 2)
    out['holds'] = {k: bool(v) for k, v in out['holds'].items()}
    out['back'] = together([number(x, None, since=2015) for x in ('TEST', 'ODI')])
    out['reviews'] = together([number('TEST', None, extra=('away', 'trend', 'drs', 'd'), want='drs', since=2008, until=2017)])
    out['repeat'] = umpires_repeat()
    return out


if __name__ == '__main__':
    if sys.argv[1:] == ['after']:
        got = dict(ceiling(), repeat_by_country=umpires_repeat(cell='host', stand=True))
        (DATA / 'after.json').write_text(json.dumps(got, indent=1) + '\n', encoding='utf-8', newline='\n')
        print(json.dumps(got))
    if sys.argv[1:] == ['check']:
        DATA.mkdir(parents=True, exist_ok=True)
        got = check()
        (DATA / 'check.json').write_text(json.dumps(got, indent=1) + '\n', encoding='utf-8', newline='\n')
        print(json.dumps(got))
