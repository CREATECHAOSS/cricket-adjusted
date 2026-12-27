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
man's own pace allowed for), `practice` (stands after 300 balls together against stands before 50, each man's leftover with others allowed for) and, for bowlers,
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
CHANGES = []                                    # anything altered after the first commit, and when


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
    T: a table() already cut to the halves wanted, summed over that axis."""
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
