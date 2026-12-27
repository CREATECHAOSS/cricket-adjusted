"""Better Together: do some pairs do more than the two of them apart?

    python scripts/heavy.py --need 3 scripts/pairs.py parts ODI        # every stand and every bowling tandem, with what was expected -> .refresh/pairs/
    python scripts/heavy.py --need 3 scripts/pairs.py look ODI bat     # both matches from the look half (bat or bowl)
    python scripts/heavy.py --need 3 scripts/pairs.py confirm ODI bat  # at least one match from the confirm half
    python scripts/pairs.py verdicts                                   # all of them -> data/pairs/results.json

THE RULES, written down and committed before any result about pairs was looked at.

Expected. Every ball is set against Myth Lab's settled expectation (scripts/myth_data.py): both players' records in other matches, the over, innings,
wickets down, how long the batter has been in and the year, times how the day had gone BEFORE this stand began. Nothing in it knows who is at the other
end. What is left over is added up for each `part`: the balls one man faced in one stand (or bowled while one other man had the other end).
What is measured, per ball: value (runs less the price of a wicket), wickets, runs, running (runs from ones, twos and threes) and run-outs.

The test. If a pair has something of its own, its leftovers in one match agree with its leftovers in another. So we multiply the leftovers of every two
parts by the same team in different matches. A record is never perfect and form comes and goes, so agreement alone proves nothing. The pair is credited
only with the agreement that is left after taking off what each man shows with OTHER partners:
    same pair  -  same striker, other partner  -  same partner, other striker  +  neither the same
each compared at the same distance in time (same series, a season, 1, 2, 4 years, longer), in the same country or not, and at the same stage of the
innings or not. The answer is a variance: how widely pairs truly differ. Its square root times 1.28 is what a pair in the top tenth gains.
The same sums give the spread of `partner`: what a man does for whoever is at the other end, over what those men do without him.
Standard errors leave out one twentieth of the matches at a time.

Two halves. Matches are split as in Myth Lab, whose halves were fitted apart and never used for a question about pairs of batters. `look` uses two matches
from the look half, and is for finding mistakes. The verdict uses every pair of matches with at least one from the confirm half.

Worth having. A pair in the top tenth is worth talking about if it beats its two men by 5% of ordinary scoring (value, runs, running: about a run and a
half in an average stand), 5% of ordinary wickets, or 25% of ordinary run-outs. Verdicts: `true` if the variance is above nought, clears Benjamini-Hochberg at 5%
over all the tests here, has the same sign in `look`, and is worth having; `tiny` if all that but not worth having; `false` if the top of the 95% range
is not worth having; otherwise `can't tell`, with the size that would have been missed (2.8 standard errors). A variance clearly below nought means the method is broken.

Also tried, on single balls with matches as clusters, look then confirm by the same rule: `opposites` (one quick scorer and one slow one against two alike, each
man's own pace allowed for), `practice` (stands after 300 balls together against stands before 50, each man's leftover with others allowed for; see CHANGES) and, for bowlers,
`mixture` (pace at one end and spin at the other against two alike). Worth having: 2% of ordinary scoring. A left and a right together was settled in Myth Lab.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.refresh' / 'pairs'
FORMATS = ('TEST', 'ODI', 'T20')
WHAT = {'bat': ('value', 'wickets', 'runs', 'running', 'runouts'), 'bowl': ('value', 'wickets', 'runs')}
WORTH = {'value': .05, 'runs': .05, 'running': .05, 'wickets': .05, 'runouts': .25}
TOP = 1.2816                                    # the top tenth of a bell curve starts here
SINGLE = {'bat': ('opposites', 'practice'), 'bowl': ('mixture',)}
SINGLE_WORTH = .02
GAPS = (45, 200, 400, 800, 1500)                # days; the first is about a series
FOLDS = 20
RELATION = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 8: 5, 12: 6}     # neither; same striker; same partner; both; my striker was his partner; the other way; both, ends swapped
CHANGES = ['After the first look (ODI batters), before any confirm: two matches from the same half are compared apart from two from different halves.',
           'After the confirm: `practice` set old pairs against both men\'s records, with the balls each had faced allowed for. It came out backwards in T20 (3.5 runs per 100 balls), and its '
           'drawing showed nothing of the kind. Pairs stay together because they have done well, so the records they were judged by were flattering. It now compares the same man, in the same year, '
           'at the same stage of the innings, with an old partner and with a new one. Look and confirm were run again for it alone; nothing else moved.']


# ---------------------------------------------------------------------------------------------------------------------- parts
def before_stand(d, k, a, y, e, stand):
    """How the day had gone, from the innings before this stand began and the match's other innings."""
    t = pd.DataFrame({'y': y, 'e': e})
    inn = t.groupby(d.innings.to_numpy())
    now, whole = inn.cumsum() - t, inn.transform('sum')
    now = now.groupby(stand).transform('first')
    rest = t.groupby(d.match.to_numpy()).transform('sum') - whole
    return ((k + now.y + a * rest.y) / (k + now.e + a * rest.e)).to_numpy()


def extra_models(d):
    """Expected runs from ones, twos and threes, and the chance of a run-out, fitted on the other half of the matches."""
    from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
    ran, ro = np.where(d.runs.isin([1, 2, 3]), d.runs, 0).astype('float32'), (d.kind.astype(str) == 'run out').to_numpy()
    live = ~d.wide.to_numpy()
    t = pd.DataFrame({'s': d.striker_id.cat.codes, 'm': d.match, 'r': ran, 'n': live.astype(float)})
    top, low = (t.groupby('s')[c].transform('sum') - t.groupby(['s', 'm'])[c].transform('sum') for c in ('r', 'n'))
    own = (top + 300 * ran[live].mean()) / (low + 300)
    X = np.stack([own, d.x_full, d.p_full, d.over, d.down, d.bf, d.inn, d.year, d.comp.cat.codes, d.bowls], 1).astype('float32')
    fold = np.random.default_rng(1).integers(0, 2, d.match.max() + 1)[d.match]
    x, p = np.zeros(len(d), 'float32'), np.zeros(len(d), 'float32')
    for a in (0, 1):
        tr, te = live & (fold != a), live & (fold == a)
        x[te] = HistGradientBoostingRegressor(max_iter=60, learning_rate=.12, min_samples_leaf=400, early_stopping=False).fit(X[tr], ran[tr]).predict(X[te])
        p[te] = HistGradientBoostingClassifier(max_iter=30, learning_rate=.1, max_leaf_nodes=8, min_samples_leaf=3000, early_stopping=False).fit(X[tr][:, 3:9], ro[tr]).predict_proba(X[te][:, 3:9])[:, 1]
    p *= ro[live].sum() / p[live].sum()
    return ran, x, ro, p


def parts(fmt):
    from myth_data import OUT as MYTHS
    from myths import Court
    C = Court(fmt, 'look')
    (kw, aw), (kr, ar) = C.prior
    info = pd.read_parquet(MYTHS / 'matches.parquet', columns=['mid', 'date', 'country', 'fmt'])
    info = info[info.fmt == fmt].set_index('mid')
    out, unit = {'bat': [], 'bowl': []}, {}
    for part in ('look', 'confirm'):
        d = pd.read_parquet(MYTHS / f'{fmt}_{part}.parquet', columns='comp mid date inn bat bowl over n striker_id non_id bowler_id runs wide kind wkt match innings down bf year bowls'.split())
        s = pd.read_parquet(MYTHS / f'{fmt}_{part}_set.parquet', columns=['p_full', 'x_full'])
        d['p_full'], d['x_full'] = s.p_full, s.x_full
        ran, xran, ro, pro = extra_models(d)
        live = ~d.wide.to_numpy()
        S, N = d.striker_id.astype(str).to_numpy(), d.non_id.astype(str).to_numpy()
        two = np.where(S < N, S + ' ' + N, N + ' ' + S)
        stand = pd.factorize(pd.Series(two) + ' ' + d.innings.astype(str))[0]
        wk, rn = np.where(live, d.wkt, 0.), np.where(live, d.runs, 0.)
        W, R = before_stand(d, kw, aw, wk, np.where(live, d.p_full, 0.), stand), before_stand(d, kr, ar, rn, np.where(live, d.x_full, 0.), stand)
        fell = (d.kind.astype(str) != '').to_numpy()
        base = pd.DataFrame({'mid': d.mid.astype(str), 'comp': d.comp.astype(str), 'innings': d.innings, 'inn': d.inn, 'n': live * 1.})
        r = rn - d.x_full.to_numpy() * R * live
        t = base.assign(team=d.bat.astype(str), a=S, b=N, unit=stand, down=d.down.groupby(stand).transform('first').to_numpy(), start=d.n.groupby(stand).transform('first').to_numpy(),
                        value=r - C.cost * (fell - (d.p_full.to_numpy() * W + pro) * live), wickets=fell - (d.p_full.to_numpy() * W + pro) * live, runs=r, running=(ran - xran * R) * live, runouts=ro - pro * live,
                        got=d.runs.astype(float), lost=fell * 1., pace=d.x_full)
        out['bat'].append(gather(t).assign(half=part))
        # bowlers: who bowled the over before, from the other end
        o = d.drop_duplicates(['innings', 'over'])[['innings', 'over', 'bowler_id', 'bowls']].assign(over=lambda x: x.over + 1)
        other = d[['innings', 'over']].merge(o, on=['innings', 'over'], how='left')
        ok = other.bowler_id.notna().to_numpy() & (other.bowler_id.astype(str).to_numpy() != d.bowler_id.astype(str).to_numpy())
        r2 = rn - d.x_full.to_numpy() * R * live
        w2 = wk - d.p_full.to_numpy() * W * live
        t = base.assign(team=d.bowl.astype(str), a=d.bowler_id.astype(str), b=other.bowler_id.astype(str), down=d.over // (20 if fmt == 'TEST' else 10 if fmt == 'ODI' else 5), start=d.n, value=-(r2 - C.cost * w2), wickets=w2, runs=-r2,
                        got=d.runs.astype(float), lost=wk, bowls=d.bowls, bowls_b=other.bowls)
        t['unit'] = pd.factorize(t.a + ' ' + t.b + ' ' + d.innings.astype(str) + ' ' + np.minimum(t.down, 3).astype(str))[0]
        out['bowl'].append(gather(t[ok]).assign(half=part))
        unit[part] = dict(runs=rn.sum() / live.sum(), wickets=fell[live].sum() / live.sum(), bowler=wk.sum() / live.sum(), running=ran[live].mean(), runouts=ro.sum() / live.sum(),
                          stand_runs=float(rn.sum() / len(np.unique(stand))), stand_balls=float(live.sum() / len(np.unique(stand))), cost=C.cost)
        print(fmt, part, {k: round(float(t[k].sum() / t.n.sum()), 5) for k in WHAT['bowl']}, unit[part], flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    for role, l in out.items():
        x = pd.concat(l, ignore_index=True)
        x['date'], x['country'] = x.mid.map(info.date), x.mid.map(info.country).fillna('')
        x.to_parquet(OUT / f'{fmt}_{role}.parquet')
        print(fmt, role, len(x), 'parts', flush=True)
    json.dump({k: float(np.mean([unit[p][k] for p in unit])) for k in unit['look']}, open(OUT / f'{fmt}_unit.json', 'w'))


def gather(t):
    add = [c for c in ('n', 'value', 'wickets', 'runs', 'running', 'runouts', 'got', 'lost', 'pace') if c in t]
    first = [c for c in ('mid', 'comp', 'team', 'innings', 'inn', 'down', 'start', 'bowls', 'bowls_b') if c in t]
    x = t.groupby(['unit', 'a', 'b'], sort=False).agg(**{c: (c, 'sum') for c in add}, **{c: (c, 'first') for c in first}).reset_index()
    return x[x.n > 0]


# ----------------------------------------------------------------------------------------------------------- products of leftovers
def table(x, what, folds=FOLDS):
    """Sums of n*n and of leftover*leftover over every two parts by one team in different matches:
    [halves, stage, country, time, relation, fold, fold, quantity]. Stage 0 is two different stages."""
    from zlib import crc32
    shape = (3, 5, 2, len(GAPS) + 1, 7, folds, folds)
    out = np.zeros((int(np.prod(shape)), 1 + len(what)))
    people = pd.factorize(np.r_[x.a, x.b])[0].astype('int32')
    x = x.assign(ca=people[:len(x)], cb=people[len(x):], day=pd.to_datetime(x.date).to_numpy().astype('datetime64[D]').astype('int32'), h=(x.half == 'confirm').astype('int8'),
                 g=pd.factorize(x.mid)[0], fold=x.mid.map(lambda m: crc32(m.encode()) % folds).astype('int8'), place=pd.factorize(x.country)[0], stage=np.minimum(x.down, 9).map(stage))
    look = np.zeros(16, 'int8')
    for k, v in RELATION.items():
        look[k] = v
    for _, t in x.groupby(['comp', 'team'], sort=False):
        if t.g.nunique() < 2:
            continue
        a, b, day, h, g, f, pl, st, n = (t[c].to_numpy() for c in ('ca', 'cb', 'day', 'h', 'g', 'fold', 'place', 'stage', 'n'))
        S = np.stack([n] + [t[w].to_numpy() for w in what]).astype('float32')
        for lo in range(0, len(t), 256):
            i = slice(lo, min(lo + 256, len(t)))
            # only later parts, so each two are counted once
            c = slice(lo, len(t))
            rel = (a[i, None] == a[c]) * 1 + (b[i, None] == b[c]) * 2 + (a[i, None] == b[c]) * 4 + (b[i, None] == a[c]) * 8
            gap = np.searchsorted(GAPS, abs(day[i, None] - day[c]), side='left')
            code = h[i, None] + h[c]
            for size, v in ((5, np.where(st[i, None] == st[c], st[c] + 1, 0)), (2, pl[i, None] == pl[c]), (len(GAPS) + 1, gap), (7, look[rel]), (folds, np.broadcast_to(f[i, None], rel.shape)), (folds, np.broadcast_to(f[c], rel.shape))):
                code = code.astype('int32') * size + v
            keep = (g[i, None] != g[c]) & (np.arange(lo, len(t))[None] > np.arange(i.start, i.stop)[:, None])
            code = code[keep]
            for q in range(len(S)):
                out[:, q] += np.bincount(code, weights=(S[q][i, None] * S[q][c])[keep], minlength=len(out))
    return out.reshape(*shape, -1)


def stage(down):
    return 0 if down == 0 else 1 if down <= 3 else 2 if down <= 6 else 3


def spread(T, q, which, strata=slice(None)):
    """The variance between pairs (`pair`), or between men in what they do for a partner (`partner`), and its standard error by leaving out folds.
    T: a table() cut to the halves wanted. Two matches from one half and one from each are compared apart: a record holds the other
    matches of its own half, which pushes leftovers there a little against each other."""
    T = T[strata]
    N, P = T[..., 0], T[..., q]
    whole = [v.sum((-1, -2)).reshape(-1, 7) for v in (N, P)]

    def est(n, p):
        ok = n > 0
        m = np.where(ok, p / np.where(ok, n, 1), 0)
        if which == 'pair':
            top, low = 0., 0.
            for both, one, two in ((3, 1, 2), (6, 4, 5)):
                use = ok[:, both] & ok[:, one] & ok[:, two] & ok[:, 0]
                w = np.where(use, n[:, both], 0)
                top, low = top + (w * (m[:, both] - m[:, one] - m[:, two] + m[:, 0])).sum(), low + w.sum()
        else:
            k = {'partner': 2, 'own': 1}[which]
            use = ok[:, k] & ok[:, 0]
            w = np.where(use, n[:, k], 0)
            top, low = (w * (m[:, k] - m[:, 0])).sum(), w.sum()
        return top / low if low else np.nan
    e, G, less = est(*whole), N.shape[-1], []
    for g in range(G):
        less.append(est(*(w - (v[..., g, :].sum(-1) + v[..., :, g].sum(-1) - v[..., g, g]).reshape(-1, 7) for w, v in zip(whole, (N, P)))))
    less = np.array(less)
    return float(e), float(np.sqrt((G - 1) / G * ((less - less.mean()) ** 2).sum()))


def size(v, usual):
    """What a pair in the top tenth gains, as a share of what is usual. Below nought if the variance came out below nought."""
    return float(np.sign(v) * TOP * np.sqrt(abs(v)) / usual)




# ------------------------------------------------------------------------------------------------------------ what kind of pair
def line(y, X, w, match, k):
    """Weighted least squares: coefficient k and its standard error, with a match as one piece."""
    A = (X * w[:, None]).T @ X
    b = np.linalg.solve(A, X.T @ (w * y))
    u = X * (w * (y - X @ b))[:, None]
    g = pd.factorize(match)[0]
    U = np.stack([np.bincount(g, u[:, j]) for j in range(X.shape[1])], 1)
    inv = np.linalg.inv(A)
    return b[k], np.sqrt((inv @ (U.T @ U) @ inv)[k, k])


def others(x, who, col, prior):
    """Per ball, what `who` has left over (col) in other matches with other partners, pulled towards nought."""
    t = x[['a', 'b', 'mid', 'n']].assign(y=x[col])
    out = []
    for c in ('y', 'n'):
        whole = t.groupby(who)[c].transform('sum') - t.groupby([who, 'mid'])[c].transform('sum')
        out.append(whole - (t.groupby(['a', 'b'])[c].transform('sum') - t.groupby(['a', 'b', 'mid'])[c].transform('sum')))
    return (out[0] / (out[1] + prior)).to_numpy()


def shared(x):
    """Balls each pair had faced together before this match, in every match on file."""
    two = together(x)
    daily = x.groupby([two.rename('k'), 'date']).n.sum()
    return (daily.groupby(level=0).cumsum() - daily).reindex(pd.MultiIndex.from_arrays([two, x.date])).to_numpy()


def man_year(x, st):
    """The same man, in the same year, at the same stage of the innings."""
    return (x.a + ' ' + x.date.str[:4] + ' ' + pd.Series(st, index=x.index).astype(str)).to_numpy()


def dummies(v):
    return [(v == k) * 1. for k in np.unique(v)[1:]]


def single(which, part, fmt, role):
    """Mean gain per ball to the side using the pair, and its standard error."""
    x = pd.read_parquet(OUT / f'{fmt}_{role}.parquet')
    st = np.minimum(x.down, 9).map(stage).to_numpy()
    if which == 'practice':
        x['both'] = shared(x)
    keep = (x.half == part).to_numpy()
    x, st = x[keep].reset_index(drop=True), st[keep]
    n, y = x.n.to_numpy(float), (x.value / x.n).to_numpy()
    base = [np.ones(len(x))] + dummies(st)
    if which == 'opposites':
        t = x.groupby('a')[['got', 'n']].sum()
        rate = x.got.sum() / x.n.sum()
        t2 = x[['a', 'mid', 'got', 'n']]
        own = t2.groupby('a')[['got', 'n']].transform('sum') - t2.groupby(['a', 'mid'])[['got', 'n']].transform('sum')
        pace = ((own.got + 200 * rate) / (own.n + 200)).to_numpy()
        him = pd.Series(pace, index=pd.MultiIndex.from_arrays([x.a, x.mid])).groupby(level=[0, 1]).first()
        other = him.reindex(pd.MultiIndex.from_arrays([x.b, x.mid])).to_numpy()
        ok = np.isfinite(other)
        za, zb = ((v - pace.mean()) / pace.std() for v in (pace, other))
        X = np.stack(base + [za, zb, za ** 2, zb ** 2] + [za * s for s in dummies(st)] + [zb * s for s in dummies(st)] + [za * zb], 1)[ok]
        e, se = line(y[ok], X, n[ok], x.mid[ok], -1)
        return -2 * e, 2 * se, int(n[ok].sum())
    if which == 'practice':
        from myths import gap
        long, short = (x.both >= 300).to_numpy(), (x.both < 50).to_numpy()
        e, se = gap(y, long, short, man_year(x, st), None, n)
        return e, se, int(n[long].sum())
    kind = lambda b: np.select([b.isin([1, 2]), b >= 3], [1., -1.], 0.)
    ta, tb = kind(x.bowls), kind(x.bowls_b)
    ok = (ta != 0) & (tb != 0)
    X = np.stack(base + [ta, tb] + [ta * s for s in dummies(st)] + [tb * s for s in dummies(st)] + [ta * tb], 1)[ok]
    e, se = line(y[ok], X, n[ok], x.mid[ok], -1)
    return -2 * e, 2 * se, int(n[ok & (ta != tb)].sum())


BANDS = {'all': slice(None), 'opening': (slice(None), slice(1, 2)), 'middle': (slice(None), slice(2, 4)), 'tail': (slice(None), slice(4, 5))}


def usual(fmt, role, what):
    u = json.load(open(OUT / f'{fmt}_unit.json'))
    return u['runs' if what == 'value' else 'bowler' if (role, what) == ('bowl', 'wickets') else what]


def products(fmt, role):
    """table() for one format, kept on disk: it takes a minute."""
    f = OUT / f'{fmt}_{role}_table.npy'
    if not f.exists():
        np.save(f, table(pd.read_parquet(OUT / f'{fmt}_{role}.parquet'), WHAT[role]))
    return np.load(f)


def run(part, fmt, role):
    T = products(fmt, role)
    T = T[:1] if part == 'look' else T[1:]
    out = []
    for q, what in enumerate(WHAT[role], 1):
        for which in ('pair', 'partner', 'own'):
            for band, cut in BANDS.items():
                if band == 'all' or (which == 'pair' and what == 'value' and role == 'bat'):
                    e, se = spread(T, q, which, cut)
                    u = usual(fmt, role, what)
                    out.append(dict(fmt=fmt, role=role, what=what, which=which, band=band, est=e, se=se, size=size(e, u), missed=size(2.8 * se, u), most=size(max(e + 1.96 * se, 0), u)))
                    print(f"{fmt} {role} {what:8} {which:8} {band:8} z {e / se:5.1f}  top tenth {size(e, u):+.1%}  could miss {size(2.8 * se, u):.1%}  at most {size(max(e + 1.96 * se, 0), u):.1%}", flush=True)
    for which in SINGLE[role]:
        e, se, n = single(which, part, fmt, role)
        u = usual(fmt, role, 'value')
        out.append(dict(fmt=fmt, role=role, what='value', which=which, band='all', est=e, se=se, size=e / u, missed=2.8 * se / u, most=(e + 1.96 * se) / u, least=(e - 1.96 * se) / u, n=n))
        print(f'{fmt} {role} {which:10} z {e / se:5.1f}  {e / u:+.1%}  could miss {2.8 * se / u:.1%}  {n} balls', flush=True)
    json.dump(out, open(OUT / f'{part}_{fmt}_{role}.json', 'w'))


def verdicts():
    """Every test judged by the rule at the top of this file."""
    from myth_verdicts import chance, cutoff, judge
    rows = []
    for fmt in FORMATS:
        for role in WHAT:
            look = {(r['what'], r['which']): r for r in json.load(open(OUT / f'look_{fmt}_{role}.json')) if r['band'] == 'all'}
            for r in json.load(open(OUT / f'confirm_{fmt}_{role}.json')):
                if r['band'] == 'all' and r['which'] != 'own':
                    rows.append(dict(r, look=look[r['what'], r['which']]['est'], look_size=look[r['what'], r['which']]['size']))
    cut = cutoff([chance(r['est'] / r['se']) for r in rows])
    for r in rows:
        u = usual(r['fmt'], r['role'], r['what'])
        worth = (WORTH[r['what']] * u / TOP) ** 2 if r['which'] in ('pair', 'partner') else SINGLE_WORTH * u
        r['verdict'] = judge(r['est'], r['se'], worth, cut, r['look'])
        r['p'] = chance(r['est'] / r['se'])
    return rows, cut



# ----------------------------------------------------------------------------------------------------------------- for Myth Lab
LEAST = {'TEST': 300, 'ODI': 200, 'T20': 120}               # balls together in each half, to be drawn
REGULAR = {'TEST': 1000, 'ODI': 600, 'T20': 300}            # balls together in all, to count as a regular pair
SHOW = 8
STEPS = (0, 50, 150, 300, 1000)


def together(x):
    return pd.Series(np.where(x.a < x.b, x.a + ' ' + x.b, x.b + ' ' + x.a), index=x.index)


def fifths(x, who, col, least):
    """[name, confirm, its error, look]: who beat their records most in the look half, and what they did in the other one, per 100 balls."""
    t = x.assign(k=who).groupby(['k', 'half'])[[col, 'n']].sum().unstack('half').fillna(0)
    t = t[(t['n', 'look'] >= least) & (t['n', 'confirm'] >= least)]
    before, after = (100 * t[col, h] / t['n', h] for h in ('look', 'confirm'))
    q = pd.qcut(before, 5, labels=False)
    names = ['bottom fifth', '2', '3', '4', 'top fifth']
    return [[names[i], float(after[q == i].mean()), float(after[q == i].std() / np.sqrt((q == i).sum())), float(before[q == i].mean())] for i in range(5)], len(t)


def stand_average(t, A, B, w):
    """Runs a wicket the pair made together, and what the two of them should have made: each ball's expectation, moved by what each man does with others.
    w: how many times each match counts (one row per draw)."""
    due = [0., 0.]
    did = [0., 0.]
    for m, o in ((A, B), (B, A)):
        k = ((t.a == m) & (t.b == o)).to_numpy()
        n = w[:, k] @ t.n.to_numpy()[k]
        off = {}
        for me, col in (((t.a == m) & (t.b != o), 'striker'), ((t.b == o) & (t.a != m), 'partner')):
            j = me.to_numpy()
            low = w[:, j] @ t.n.to_numpy()[j] + 600
            off[col] = [(w[:, j] @ t[c].to_numpy()[j]) / low for c in ('runs', 'wickets')]
        for i, (raw, left) in enumerate((('got', 'runs'), ('lost', 'wickets'))):
            got = w[:, k] @ t[raw].to_numpy()[k]
            did[i] = did[i] + got
            due[i] = due[i] + got - w[:, k] @ t[left].to_numpy()[k] + n * (off['striker'][i] + off['partner'][i])
    return did[0] / np.maximum(did[1], 1), due[0] / np.maximum(due[1], 1)


def famous(fmt, x):
    """The pairs with the most stands together: [names, runs, what they averaged, what the two of them should have, how far luck moves the gap 19 times in 20].
    Chosen by stands, not by balls or runs: those who did well last longer. The luck is from drawing their matches again, 400 times."""
    from every_ball import load
    name = load(fmt, ['striker_id', 'striker']).drop_duplicates('striker_id', keep='last').set_index('striker_id').striker
    two = together(x)
    left = x.value - x.n * (others(x, 'a', 'value', 600) + others(x, 'b', 'value', 600))
    noise = ((x.value - x.n * x.value.sum() / x.n.sum()) ** 2).sum() / x.n.sum()
    p = x.assign(k=two, left=left).groupby('k').agg(n=('n', 'sum'), left=('left', 'sum'), stands=('innings', 'nunique'), got=('got', 'sum'))
    p = p[p.n >= REGULAR[fmt]]
    z, r, out = p.left / np.sqrt(p.n * noise), np.random.default_rng(1), []
    for k, v in p.sort_values('stands', ascending=False).head(SHOW).iterrows():
        A, B = k.split()
        t = x[x.a.isin([A, B]) | x.b.isin([A, B])]
        g, m = pd.factorize(t.mid)
        w = np.vstack([np.ones(len(m)), r.multinomial(len(m), np.ones(len(m)) / len(m), 400)])[:, g]
        did, due = stand_average(t, A, B, w)
        out.append([f'{name[A]} and {name[B]}', int(v.got), round(float(did[0]), 1), round(float(due[0]), 1), round(float(1.96 * (did - due)[1:].std()), 1)])
    return out, dict(regular=len(p), spread=round(float(z.std()), 3))


def slices(x, y, by):
    """Mean of y per 100 balls in each group, with a match as one piece."""
    out = []
    for k, t in x.assign(y=y).groupby(by, sort=True):
        g = t.groupby('mid')[['y', 'n']].sum()
        m = g.y.sum() / g.n.sum()
        out.append([k, float(100 * m), float(100 * np.sqrt(((g.y - m * g.n) ** 2).sum()) / g.n.sum())])
    return out


def myths(fmt):
    """The six sayings, in the shape scripts/myth_verdicts.py reads -> .refresh/myths/pairs_<part>_<fmt>.json"""
    from myth_data import OUT as MYTHS
    unit, out = json.load(open(OUT / f'{fmt}_unit.json')), {}
    B, C = (pd.read_parquet(OUT / f'{fmt}_{r}.parquet') for r in WHAT)
    game = {h: B[B.half == h].mid.nunique() for h in ('look', 'confirm')}
    lb, lc = ((t.value - t.n * (others(t, 'a', 'value', 600) + others(t, 'b', 'value', 600))) for t in (B, C))
    # leftovers with others are read inside one half, so what is drawn for a half owes nothing to the other
    for t, l in ((B, lb), (C, lc)):
        for h in game:
            k = t.half == h
            l[k] = t[k].value - t[k].n * (others(t[k], 'a', 'value', 600) + others(t[k], 'b', 'value', 600))
    run = B.running.copy()
    for h in game:
        k = B.half == h
        run[k] = B[k].running - B[k].n * others(B[k], 'a', 'running', 600)
    draw = {}
    draw['chemistry'], many = fifths(B.assign(l=lb), together(B), 'l', LEAST[fmt])
    draw['tandem'], both = fifths(C.assign(l=lc), together(C), 'l', LEAST[fmt])
    draw['good-runner'], men = fifths(B.assign(l=run), B.b, 'l', LEAST[fmt])
    pairs_, luck = famous(fmt, B)
    before = shared(B)
    k = (B.half == 'confirm').to_numpy()
    names = np.array(['under 50', '50–149', '150–299', '300–999', '1,000 or more'])
    step = np.searchsorted(STEPS, before, side='right') - 1
    own = B[k].assign(g=man_year(B[k], np.minimum(B[k].down, 9).map(stage).to_numpy())).groupby('g')[['value', 'n']].transform('sum')
    draw['practice'] = [[names[int(a)], *b] for a, *b in slices(B[k], B[k].value - B[k].n * own.value / own.n, step[k])]
    pace = B.groupby('a').got.sum() / B.groupby('a').n.sum()
    fast = {m: pace > pace.reindex(B.a.unique()).loc[B.groupby('a').n.sum() >= LEAST[fmt]].median() for m in (0,)}[0]
    top = (B.down <= 5).to_numpy() & k
    alike = B.a.map(fast).astype(int) + B.b.map(fast).fillna(False).astype(int)
    draw['opposites'] = [[['two slow scorers', 'one of each', 'two quick ones'][int(a)], *b] for a, *b in slices(B[top], B.value[top], alike[top])]
    kc = (C.half == 'confirm').to_numpy() & (C.bowls > 0).to_numpy() & (C.bowls_b > 0).to_numpy()
    kind = (C.bowls >= 3).astype(int) + (C.bowls_b >= 3).astype(int)
    draw['mixture'] = [[['pace and pace', 'one of each', 'spin and spin'][int(a)], *b] for a, *b in slices(C[kc], C.value[kc], kind[kc])]
    for part in game:
        got = {(r['role'], r['what'], r['which']): r for role in WHAT for r in json.load(open(OUT / f'{part}_{fmt}_{role}.json')) if r['band'] == 'all'}
        res = {}
        for id, key, stand in (('chemistry', ('bat', 'value', 'pair'), unit['stand_runs']), ('tandem', ('bowl', 'value', 'pair'), unit['runs'] * C.n.sum() / C.innings.nunique() / 5),
                               ('good-runner', ('bat', 'running', 'partner'), unit['running'] * unit['stand_balls'] / 2)):
            r, s = got[key], (100 * TOP / usual(fmt, key[0], key[1])) ** 2
            e = r['est'] * s
            res[id] = dict(est=e, se=r['se'] * s, n=dict(chemistry=many, tandem=both).get(id, men), runs=float(np.sqrt(max(e, 0)) / 100 * stand), win=None, axis='their edge on the look half')
        for id, role, share in (('practice', 'bat', 2), ('opposites', 'bat', 4), ('mixture', 'bowl', 2)):
            r = got[role, 'value', id]
            res[id] = dict(est=100 * r['est'], se=100 * r['se'], n=r['n'], runs=r['est'] * r['n'] / share / game[part], win=None, axis='balls together before' if id == 'practice' else '')
        for id, r in res.items():
            r['bars'] = [[a, *(round(v, 3) for v in b)] for a, *b in draw[id]]
        res['chemistry'].update(pairs=pairs_, **luck)
        json.dump(res, open(MYTHS / f'pairs_{part}_{fmt}.json', 'w', encoding='utf-8'), ensure_ascii=False)
    print(fmt, json.dumps(draw), pairs_, luck, sep='\n')


if __name__ == '__main__':
    if sys.argv[1] == 'parts':
        parts(sys.argv[2])
    elif sys.argv[1] == 'myths':
        for f in sys.argv[2:] or FORMATS:
            myths(f)
    elif sys.argv[1] == 'verdicts':
        rows, cut = verdicts()
        print('cut', cut)
        for r in rows:
            print(f"{r['fmt']:4} {r['role']:4} {r['what']:8} {r['which']:9} z {r['est'] / r['se']:5.1f} {r['size']:+7.1%} (look {r['look_size']:+.1%}) could miss {r['missed']:.1%} at most {r['most']:.1%}  {r['verdict']}")
    else:
        run(*sys.argv[1:4])
