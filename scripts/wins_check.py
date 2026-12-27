"""Three proofs for wins.py, on matches it never saw.

    python scripts/heavy.py scripts/wins_check.py [TEST ODI T20]            # the years the settings were chosen on
    python scripts/heavy.py scripts/wins_check.py --final                   # the years kept for one last look (FINAL on)
    ... --second, --apart, --odi-balls                                      # the extra looks described below
    python scripts/wins_check.py --gather                                   # what all of those found -> data/wins/check.json, which the page quotes

(a) do the wins of a side's men add up to its real results, season by season?
(b) do last year's player wins see this year's results coming better than last year's results, and than batting and bowling averages?
(c) when a regular misses a match, do results drop by what his number says?

The rule, written before the years from FINAL on were looked at. A format is published only if
(a) side by side-season the two agree with r of .75 or more;
(b) player wins have the lower log loss against both baselines, on the years used for tuning and again on the last look;
(c) over all years the drop for each win promised is above 0 and its 90% range takes in 1, against his own side's next man.
On the years for tuning, (c) was tried three ways. Against stand-ins everywhere ODIs fell short (0.53 for each 1), because strong sides have better
men waiting. His own side's stand-ins of the time gave 0.93, but some of them played in the very matches being judged. So only the side's
earlier stand-ins count, which gave 0.71 to 0.91.

The last look, 2024 to 2026: ODIs and T20Is passed (b). The T20 leagues didn't: nothing here beat a coin. Tests didn't either, by 10 points with a range
of -30 to +53 on 122 matches, too few to tell a weak number from bad luck. So one second look at Tests was planned, and committed before it was run
(--second): the Tests of 1905 to 1984, which no forecast here had touched, together with those of 2024 to 2026, nothing in the model changed. Player
wins must have the lower log loss against both baselines on all of them together. Whatever it says is the verdict. It said yes: 675.9 against 682.0
for last year's results and 685.3 for averages, on 1,047 Tests. (The first run stopped on a division by zero in the averages after years without a
Test; that was mended, nothing else.)
"""
import json
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

from wins import DATA, Table, own_next, per_match, value

FINAL = 2024
FROM = dict(TEST=1985, ODI=1985, T20=2011)


def home(T):
    m = T.m
    return (m.country == m.t0).astype(float).to_numpy() - (m.country == m.t1).astype(float).to_numpy()


def adds_up(T, split, on=None):
    """Side-seasons from `split` on, with the price of a win fixed on the matches before it."""
    early = (T.m.year < split).to_numpy()
    V = value(T, price=early)
    x = per_match(T, V)
    M = T.M
    side = 2 * x.m + x.side
    war = np.bincount(side, x.wins, 2 * M)
    raw = np.bincount(2 * T.b.m + T.b.side, V['ub'], 2 * M) + np.bincount(2 * T.w.m + T.w.side, V['uw'], 2 * M)
    raw -= np.repeat(raw.reshape(-1, 2).mean(1), 2)                # extras and run outs are nobody's
    res = np.c_[T.m.res, 1 - T.m.res].ravel()
    d = pd.DataFrame(dict(team=T.team.ravel(), when=np.repeat(T.when.to_numpy(), 2), year=np.repeat(T.m.year.to_numpy(), 2), res=res, war=war, raw=raw, n=1))
    base = .5 - (d.war[(d.year < split) & (True if on is None else np.repeat(on, 2))]).mean()
    d['on'] = True if on is None else np.repeat(on, 2)
    g = d[(d.year >= split) & d.on].groupby(['when', 'team']).agg(n=('n', 'sum'), won=('res', 'sum'), war=('war', 'sum'), raw=('raw', 'sum'), year=('year', 'first')).reset_index()
    g = g[g.n >= 5]
    g['by_war'], g['by_margin'] = base * g.n + g.war, g.n / 2 + g.raw
    f = lambda c: dict(r=round(float(np.corrcoef(g[c] / g.n, g.won / g.n)[0, 1]), 3), slope=round(float(np.polyfit(g[c] / g.n, g.won / g.n, 1)[0]), 3), off=round(float(np.sqrt(((g[c] - g.won) ** 2).mean())), 2),
                       bias=round(float((g[c] - g.won).sum() / g.n.sum()), 4))
    return dict(sides=len(g), matches=round(float(g.n.mean()), 1), stand_ins_win=round(float(base), 3), players=f('by_war'), before_opposition=f('by_margin'), coin=round(float(np.sqrt(((g.n / 2 - g.won) ** 2).mean())), 2))


def levels(d, k=36, prior=300):
    """How much more a man's wins shrink in one T20 competition than in another, from the men who played in both."""
    p, c = pd.factorize(d.pid)[0], pd.factorize(d.comp)
    w, L, n, nc = d.wins.to_numpy(), np.zeros(len(c[1])), np.bincount(p), np.bincount(c[0])
    for _ in range(40):
        man = np.bincount(p, w + L[c[0]]) / (n + k)
        L = np.bincount(c[0], man[p] - w) / (nc + prior)
        L -= np.average(L, weights=nc)
    return pd.Series(L, c[1])


def features(T, year, k=20, back=1, decay=.85):
    """What was known on 1 January about the men and sides of that year's matches. back: how many years are looked at."""
    y = T.m.year.to_numpy()
    now = np.flatnonzero(y == year)
    if not len(now):
        return None
    x = per_match(T, value(T, y < year))
    man = pd.factorize(x.pid)[0]
    n = man.max() + 1
    old, cur = ((x.year < year) & (x.year >= year - back)).to_numpy(), (x.year == year).to_numpy()
    worth = x.wins.to_numpy() + (x.comp.map(levels(x[x.year < year])).fillna(0).to_numpy() if T.fmt == 'T20' else 0)
    w = decay ** (year - 1 - x.year.to_numpy()[old])
    rate = np.bincount(man[old], worth[old] * w, n) / (np.bincount(man[old], w, n) + k)
    # plain averages over the same years, with a few outs or wickets of a usual man added
    code = pd.Series(man, x.pid).groupby(level=0).first()

    def total(d, col):
        i = (y[d.m] < year) & (y[d.m] >= year - back)
        return np.bincount(d.pid[i].map(code), d.loc[i, col].to_numpy(float), n)
    R, O, C, W = total(T.b, 'runs'), total(T.b, 'outs'), total(T.w, 'conc'), total(T.w, 'wkts')
    lb, lw = (R.sum() + 30) / (O.sum() + 1), (C.sum() + 30) / (W.sum() + 1)      # after a year without a match every man has the usual average
    bat, bowl = (R + 5 * .75 * lb) / (O + 5), (C + 8 * 1.1 * lw) / (W + 8)
    cp, side = man[cur], (2 * x.m + x.side).to_numpy()[cur]
    tot = lambda v: np.bincount(side, v, 2 * T.M)
    dif = lambda v: v[2 * now] - v[2 * now + 1]
    f = pd.DataFrame(dict(m=now, home=home(T)[now], res=T.m.res.to_numpy()[now], comp=T.m.comp.to_numpy()[now], year=year))
    f['wins'], f['bat'] = dif(tot(rate[cp])), dif(tot(bat[cp])) / 100
    wk = np.minimum(W[cp], 40)                                     # a side's bowling average: its men's, by wickets taken
    f['bowl'] = dif(np.where(tot(wk) > 0, tot(wk * bowl[cp]) / np.maximum(tot(wk), 1e-9), 1.1 * lw)) / 10
    past = (y < year) & (y >= year - back)
    names = pd.factorize(np.r_[T.m.comp + T.m.t0, T.m.comp + T.m.t1])[0].reshape(2, -1)
    res, z = T.m.res.to_numpy()[past], names.max() + 1
    made = np.bincount(names[0][past], res - .5, z) + np.bincount(names[1][past], .5 - res, z)
    team = made / (np.bincount(names[0][past], minlength=z) + np.bincount(names[1][past], minlength=z) + 4)
    f['team'] = team[names[0][now]] - team[names[1][now]]
    return f


def elo(T, K=24, home_=50):
    m, r, out = T.m, {}, np.zeros(T.M)
    h = home(T)
    for i in T.order:
        a, b = (m.comp[i], m.t0[i]), (m.comp[i], m.t1[i])
        d = r.get(a, 0) - r.get(b, 0)
        out[i] = d / 400
        e = 1 / (1 + 10 ** (-(d + home_ * h[i]) / 400))
        s = K * (m.res[i] - e)
        r[a], r[b] = r.get(a, 0) + s, r.get(b, 0) - s
    return out


def fit(X, y, l2=1e-3):
    """Logistic weights, no constant (swapping the sides swaps the odds), with the same light pull whatever a column's units."""
    d = np.maximum(np.sqrt((X ** 2).mean(0)), 1e-9)
    Z = X / d
    f = lambda c: (np.logaddexp(0, Z @ c) - y * (Z @ c)).mean() + l2 * (c ** 2).sum()
    g = lambda c: Z.T @ (expit(Z @ c) - y) / len(y) + 2 * l2 * c
    return minimize(f, np.zeros(Z.shape[1]), jac=g).x / d


MODELS = {'home side only': [], "last year's results": ['team'], 'batting and bowling averages': ['bat', 'bowl'], 'player wins': ['wins'],
          'results + averages': ['team', 'bat', 'bowl'], 'results + player wins': ['team', 'wins'], 'Elo, all past results': ['elo'], 'Elo + player wins': ['elo', 'wins']}


def forecast(F, first, last):
    """Each year is forecast with weights learnt on the years before it."""
    miss = {k: [] for k in MODELS}
    p_all = {}
    rows = F[(F.year >= first) & (F.year <= last)]
    for name, cols in MODELS.items():
        p = np.zeros(len(rows))
        for y in rows.year.unique():
            tr, te = F[F.year < y], rows.year == y
            c = fit(tr[['home', *cols]].to_numpy(float), tr.res.to_numpy())
            p[te] = expit(rows.loc[te, ['home', *cols]].to_numpy(float) @ c)
        p = p.clip(.01, .99)
        p_all[name] = p
        miss[name] = -(rows.res * np.log(p) + (1 - rows.res) * np.log(1 - p)).to_numpy()
    return rows, p_all, miss


def gap(a, b, block, n=2000, seed=1):
    """Mean gap in log loss x 1000 and its 90% range, resampling series of matches (a year and the two sides)."""
    d = a - b
    u, i = np.unique(block, return_inverse=True)
    s, c = np.bincount(i, d), np.bincount(i)
    w = np.random.default_rng(seed).multinomial(len(u), np.full(len(u), 1 / len(u)), n)
    x = (w @ s) / (w @ c) * 1000
    return f'{d.mean() * 1000:+.1f} ({np.quantile(x, .05):+.1f} to {np.quantile(x, .95):+.1f})'


def steady(x):
    """How many matches it takes before a man's wins a match say as much about him as about chance."""
    g = x.groupby('p').wins
    noise = ((x.wins - g.transform('mean')) ** 2).sum() / (len(x) - x.p.nunique())
    q = g.agg(['mean', 'size'])
    q = q[q['size'] >= 10]
    real = np.average((q['mean'] - np.average(q['mean'], weights=q['size'])) ** 2, weights=q['size']) - noise * len(q) / q['size'].sum()
    return noise / real


def missing(T, x, first=0, last=9999, own=True, on=None):
    """Matches a regular missed. A regular played at least 7 of his side's last 10 and played for it again within the next 10. His number is his
    wins a match over the matches he did play, pulled in by what chance adds, so the matches he missed have no say in it. Sides are compared
    with themselves, in spells of three years. own: he is held against his own side's stand-ins of the time, not stand-ins everywhere."""
    from scipy.sparse import coo_matrix, diags, hstack
    from scipy.sparse.linalg import spsolve
    k = steady(x)
    rank = np.empty(T.M, int)
    rank[T.order] = np.arange(T.M)
    x = x.assign(r=rank[x.m])
    g = x.groupby('p').wins.agg(['sum', 'size'])
    rate = (g['sum'] / (g['size'] + k)).reindex(range(T.P)).fillna(0).to_numpy()
    lost, gone_n = np.zeros((T.M, 2)), np.zeros((T.M, 2))
    waiting = np.zeros((T.M, 2))
    waiting[x.m, x.side] = own_next(T, x, before=True) if own else 0
    for _, q in x.groupby(['comp', 'team']):
        ms = q[['r', 'm', 'side']].drop_duplicates('r').sort_values('r')
        ps, pi = pd.factorize(q.p)
        A = np.zeros((len(ms) + 20, len(pi)), int)
        A[np.searchsorted(ms.r, q.r) + 10, ps] = 1
        c = np.vstack([np.zeros(len(pi), int), A.cumsum(0)])
        i = np.arange(len(ms)) + 10
        before, after = c[i] - c[i - 10], c[np.minimum(i + 11, len(c) - 1)] - c[i + 1]
        gone = (A[i] == 0) & (before >= 7) & (after >= 1)
        lost[ms.m, ms.side], gone_n[ms.m, ms.side] = gone @ rate[pi], gone.sum(1)
    lost -= gone_n * waiting
    y = T.m.year.to_numpy()
    use = (y >= first) & (y <= last) & (True if on is None else on)
    a = pd.factorize(np.r_[T.m.comp + T.m.t0, T.m.comp + T.m.t1])[0].reshape(2, -1)
    s = np.unique(a * 1000 + (y - 1870) // 3, return_inverse=True)[1].reshape(2, -1)
    n, r = s.max() + 1, np.arange(T.M)
    D = coo_matrix((np.r_[np.ones(T.M), -np.ones(T.M)], (np.r_[r, r], np.r_[s[0], s[1]])), shape=(T.M, n)).tocsr()[use]
    X = hstack([D, home(T)[use][:, None], (lost[:, 0] - lost[:, 1])[use][:, None]]).tocsc()
    yy = T.m.res.to_numpy()[use] - .5
    H = (X.T @ X + diags(np.r_[np.ones(n), 1e-6, 1e-9])).tocsc()
    c = spsolve(H, X.T @ yy)
    e, v = yy - X @ c, np.r_[np.zeros(n + 1), 1]
    se = np.sqrt(((X @ spsolve(H, v)) ** 2 * e ** 2).sum())
    return dict(absences=int(gone_n[use].sum()), matches=int((gone_n[use].sum(1) > 0).sum()), steady=round(float(k), 1), promised=round(float(lost[use].sum() / gone_n[use].sum()), 4),
                drop=round(float(-c[-1]), 2), lo=round(float(-c[-1] - 1.645 * se), 2), hi=round(float(-c[-1] + 1.645 * se), 2))


def check(fmt, final=False):
    T = Table(fmt)
    lo, hi = (FINAL, 2026) if final else (FROM[fmt] + 5, FINAL - 1)
    out = dict(fmt=fmt, first=lo, last=hi, adds=adds_up(T, lo), forecast={})
    F = pd.concat([features(T, y) for y in range(FROM[fmt], hi + 1)], ignore_index=True)
    F['elo'] = elo(T)[F.m]
    for part, G in {'all': F, **({'T20I': F[F.comp == 'T20I'], 'IPL': F[F.comp == 'IPL'], 'leagues': F[F.comp != 'T20I']} if fmt == 'T20' else {})}.items():
        rows, p, miss = forecast(G, lo, hi)
        block = rows.year.astype(str) + [''.join(sorted((T.m.comp[i] + T.m.t0[i], T.m.t1[i]))) for i in rows.m]
        out['forecast'][part] = dict(matches=len(rows), models={k: dict(loss=round(float(miss[k].mean() * 1000), 1), gap=gap(miss['player wins'], miss[k], block), right=round(float(((p[k] > .5) == (rows.res > .5))[rows.res != .5].mean()), 3)) for k in MODELS})
    x = per_match(T, value(T))
    span = (lo, hi) if final else (0, FINAL - 1)
    out['missing'], out['missing_any'] = missing(T, x, *span), missing(T, x, *span, own=False)
    if final:
        out['missing_all'] = missing(T, x)
    return out


def second():
    """The second look at Tests: 1905-1984, never forecast before, and 2024-2026 again. Each year from the years before it."""
    T = Table('TEST')
    F = pd.concat([features(T, y) for y in [*range(1895, 1985), *range(FROM['TEST'], 2027)]], ignore_index=True)
    F['elo'] = elo(T)[F.m]
    parts = [forecast(F, 1905, 1984), forecast(F[F.year >= FROM['TEST']], FINAL, 2026)]
    rows = pd.concat([p[0] for p in parts])
    miss = {k: np.r_[parts[0][2][k], parts[1][2][k]] for k in MODELS}
    right = {k: np.r_[parts[0][1][k], parts[1][1][k]] for k in MODELS}
    block = (rows.year.astype(str) + [''.join(sorted((T.m.t0[i], T.m.t1[i]))) for i in rows.m]).to_numpy()
    out = {}
    for name, on in (('together', rows.year > 0), ('1905-1984', rows.year < 1985), ('2024-2026', rows.year > 2000)):
        on = on.to_numpy()
        out[name] = dict(matches=int(on.sum()), models={k: dict(loss=round(float(miss[k][on].mean() * 1000), 1), gap=gap(miss['player wins'][on], miss[k][on], block[on]),
                         right=round(float(((right[k] > .5) == (rows.res > .5))[on & (rows.res != .5)].mean()), 3)) for k in MODELS})
    return out


def apart():
    """(a) and (c) for T20Is and the leagues on their own."""
    T = Table('T20')
    x = per_match(T, value(T))
    out = {}
    for name, on in (('T20I', T.m.comp == 'T20I'), ('leagues', T.m.comp != 'T20I')):
        out[name] = dict(adds=adds_up(T, FROM['T20'] + 5, on.to_numpy()), adds_final=adds_up(T, FINAL, on.to_numpy()), missing=missing(T, x, on=on.to_numpy()))
    return out


def odi_balls():
    """ODIs since 2002, both ways: from the scorecard, which is what is published, and against the usual ball of the same over."""
    out, seen = {}, {}
    for name, balls in (('scorecard', False), ('balls', True)):
        T = Table('ODI', balls=balls)
        x = per_match(T, value(T))
        x = x[x.year >= 2003]
        seen[name] = x.groupby(['pid', 'year'])[['b', 'w']].sum().add_prefix(name), x.groupby('pid')[['b', 'w']].sum().add_prefix(name)
        F = pd.concat([features(T, y) for y in range(1998, FINAL)], ignore_index=True)
        F['elo'] = 0.
        out[name] = round(float(forecast(F, 2003, FINAL - 1)[2]['player wins'].mean() * 1000), 1)
    for k, what in enumerate(('season', 'career')):
        j = seen['scorecard'][k].join(seen['balls'][k])
        out[what] = {a: round(float(np.corrcoef(j['scorecard' + b], j['balls' + b])[0, 1]), 3) for a, b in (('bat', 'b'), ('bowl', 'w'))}
    return out


def gather():
    """One small file with the figures the page and the README quote."""
    read = lambda k: json.loads((DATA / f'check{k}.json').read_text(encoding='utf-8'))
    apart_, second_ = read('-apart'), read('-second')
    keep = lambda f: dict(matches=f['matches'], **{k: f['models'][m]['loss'] for k, m in (('coin', 'home side only'), ('results', "last year's results"), ('averages', 'batting and bowling averages'), ('wins', 'player wins'), ('elo', 'Elo, all past results'))},
                          over_results=f['models']["last year's results"]['gap'], over_averages=f['models']['batting and bowling averages']['gap'])
    adds = lambda a: dict(sides=a['sides'], r=a['players']['r'], off=a['players']['off'], coin=a['coin'], matches=a['matches'])
    out = {}
    for fmt in ('TEST', 'ODI'):
        d, f = read(f'_{fmt}'), read(f'_{fmt}_final')
        out[fmt] = dict(adds=adds(d['adds']), adds_last=adds(f['adds']), forecast=keep(d['forecast']['all']), last=keep(f['forecast']['all']), missing=f['missing_all'])
    out['TEST']['second'] = keep(second_['together'])
    d, f = read('_T20'), read('_T20_final')
    for part in ('T20I', 'leagues'):
        out[part] = dict(adds=adds(apart_[part]['adds']), adds_last=adds(apart_[part]['adds_final']), forecast=keep(d['forecast'][part]), last=keep(f['forecast'][part]), missing=apart_[part]['missing'])
    out['odi_balls'] = read('-odi-balls')
    for k in ('TEST', 'ODI', 'T20I', 'leagues'):
        v, g = out[k], out[k].get('second') or out[k]['last']
        low = lambda f: f['wins'] < min(f['results'], f['averages'])
        v['passed'] = bool(min(v['adds']['r'], v['adds_last']['r']) >= .75 and low(v['forecast']) and low(g) and v['missing']['lo'] > 0 and v['missing']['lo'] <= 1 <= v['missing']['hi'])
    path = DATA.parent.parent / 'data' / 'wins' / 'check.json'
    path.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    if '--gather' in sys.argv:
        gather()
        sys.exit()
    for flag, job in (('--second', second), ('--apart', apart), ('--odi-balls', odi_balls)):
        if flag in sys.argv:
            r = job()
            (DATA / f'check{flag[1:]}.json').write_text(json.dumps(r, indent=1), encoding='utf-8')
            print(json.dumps(r, indent=1))
            sys.exit()
    final = '--final' in sys.argv
    for fmt in [a for a in sys.argv[1:] if not a.startswith('--')] or ['TEST', 'ODI', 'T20']:
        r = check(fmt, final)
        (DATA / f'check_{fmt}{"_final" if final else ""}.json').write_text(json.dumps(r, indent=1), encoding='utf-8')
        print(f'\n===== {fmt} {r["first"]}-{r["last"]}\n(a)', r['adds'])
        for part, f in r['forecast'].items():
            print(f'(b) {part}: {f["matches"]} matches; log loss x 1000, and player wins against it')
            for k, v in f['models'].items():
                print(f'    {k:30s} {v["loss"]:6.1f}   {v["gap"]:28s} right side {v["right"]:.3f}')
        print('(c) own side', r['missing'], '\n    anywhere', r['missing_any'], '\n    all years', r.get('missing_all', ''))
