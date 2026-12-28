"""The Arms Race: what the rise in scoring is made of, who came early, and which ideas spread.

THE BREAKDOWN. Runs off the bat a ball = batter + bowler + ground + over and innings + wickets down + competition and season, fitted together on every T20 on
file. The change between two sets of seasons is then exactly the change in each part's average. "Competition and season" is what the same men, at the same
grounds, in the same overs, did faster than before. That part is split once more: the extra wickets they gave up, times what a bigger risk buys, is risk.
What's left is more runs at no more risk: better hitting, truer pitches, shorter ropes and worse bowling plans can't be told apart on these files.
"""
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import cg

BEFORE, AFTER = (2015, 2017), (2024, 2026)
BOTH = ['IPL', 'T20I', 'BBL', 'PSL', 'CPL', 'NTB', 'SMA', 'BPL']                      # played in both sets of seasons
OTHERS, TAU = 60, {'batter': 25., 'bowler': 60., 'ground': 60.}                       # balls to be a man of his own; how far each is pulled to the middle


def extra(d):
    """Wickets down, balls faced and match numbers."""
    d['match'] = d.mid.astype('category').cat.codes.astype('int32')
    d['innings'] = d.match * 2 + d.inn.astype('int32')
    fell = d.w.astype('int8')
    d['down'] = (fell.groupby(d.innings, sort=False).cumsum() - fell).clip(0, 9).astype('int8')
    f = (~d.wide).astype('int16')
    d['bf'] = (f.groupby([d.innings, d.striker_id], sort=False).cumsum() - f).astype('int16')
    return d


def design(d):
    """The parts of the model, each as (name, code for each ball, how many, pull)."""
    def men(col):
        n = col.map(col.value_counts())
        return col.where(n >= OTHERS, 'others').astype('category').cat.codes.to_numpy()
    parts = [('season', (d.comp.astype(str) + d.season.astype(str)).astype('category'), 1e-3),
             ('situation', (d.over * 2 + d.inn).astype('category'), 1e-3), ('wickets', d.down.astype('category'), 1e-3)]
    parts = [(n, c.cat.codes.to_numpy(), p) for n, c, p in parts]
    parts += [('batter', men(d.striker_id), TAU['batter']), ('bowler', men(d.bowler_id), TAU['bowler']), ('ground', men(d.venue.fillna('')), TAU['ground'])]
    return [(n, c.astype('int64'), c.max() + 1, p) for n, c, p in parts]


def fit(parts, y, keep):
    """Each part's value for each ball (ridge by conjugate gradients). Returns {part: value of every ball}."""
    off = np.cumsum([0] + [k for *_, k, _ in parts])
    n = len(y)
    X = sparse.csr_matrix((np.ones(n * len(parts), 'float32'), (np.tile(np.arange(n), len(parts)), np.concatenate([c + o for (_, c, _, _), o in zip(parts, off)]))),
                          shape=(n, off[-1]))
    Z = X[keep]
    m = y[keep].mean()
    P = (Z.T @ Z).tocsr() + sparse.diags(np.concatenate([np.full(k, p) for *_, k, p in parts]))
    b, _ = cg(P, Z.T @ (y[keep] - m), rtol=1e-6, maxiter=2000, M=sparse.diags(1 / P.diagonal()))
    return {name: b[o + c] for (name, c, _, _), o in zip(parts, off)}


def windows(d, comps=BOTH, a=BEFORE, b=AFTER):
    return d.comp.isin(comps).to_numpy(), d.season.between(*a).to_numpy(), d.season.between(*b).to_numpy()


def price(d, keep):
    """What a bigger risk buys: across overs, for men who are in (10+ balls faced) with 3-6 down, extra runs for each extra wicket."""
    x = d[keep & (d.bf >= 10).to_numpy() & d.down.between(3, 6).to_numpy() & ~d.wide.to_numpy()]
    g = x.groupby('over').agg(r=('runs', 'mean'), w=('w', 'mean'), n=('w', 'size')).loc[7:]
    return float(np.polyfit(g.w, g.r, 1, w=np.sqrt(g.n))[0])


def split(d, parts, keep, comps=BOTH):
    """Runs an over added by each part between BEFORE and AFTER, the competitions counting the same."""
    live = ~d.wide.to_numpy()
    use = keep & live
    runs, wk = fit(parts, d.runs.to_numpy('float32'), use), fit(parts, d.w.to_numpy('float32'), use)
    among, a, b = windows(d, comps)
    k = price(d, keep)
    out = []
    for c in comps:
        me = (d.comp == c).to_numpy() & use
        x, y = me & a, me & b
        if not x.any() or not y.any():
            continue
        diff = lambda v: float(v[y].mean() - v[x].mean())
        row = {n: 6 * diff(v) for n, v in runs.items()}
        year = row.pop('season')
        row['risk'] = 6 * k * diff(wk['season'])
        row['same risk'] = year - row['risk']
        row['situation'] += row.pop('wickets')
        # extras, and balls the wides take up: what a real over gives beyond six balls of bat runs
        full = {}
        for w, s in ((0, a), (1, b)):
            z = d[(d.comp == c).to_numpy() & keep & s]
            full[w] = 6 * z.t.sum() / z.legal.sum() - 6 * z.runs[~z.wide].mean()
        row['extras'] = float(full[1] - full[0])
        zs = [d[(d.comp == c).to_numpy() & keep & s] for s in (a, b)]
        row['all'] = float(6 * (zs[1].t.sum() / zs[1].legal.sum() - zs[0].t.sum() / zs[0].legal.sum()))
        out.append(dict(comp=c, price=k, **row))
    return pd.DataFrame(out)


def where(d, comps=BOTH):
    """Where in the innings the extra runs came, and off what: exact counting, no model. Runs an innings of 120 balls."""
    out = {}
    for name, col in (('phase', np.select([d.over < 6, d.over < 15], ['Overs 1 to 6', 'Overs 7 to 15'], 'Overs 16 to 20')),
                      ('faced', np.select([d.bf < 10, d.bf < 30], ['His first 10 balls', 'Balls 11 to 30'], 'After that')),
                      ('kind', np.select([d.runs == 6, d.runs == 4, d.runs > 0], ['Sixes', 'Fours', 'Run'], 'Extras'))):
        rows = []
        among, a, b = windows(d, comps)
        for c in comps:
            me = (d.comp == c).to_numpy()
            s = [d.t[me & w].groupby(col[me & w]).sum() / d.legal[me & w].sum() * 120 for w in (a, b)]
            n = [pd.Series(d.legal[me & w].to_numpy()).groupby(col[me & w]).mean() for w in (a, b)]
            rows.append((s[1] - s[0]))
        out[name] = pd.concat(rows, axis=1).T.mean().to_dict()
    return out


def rates(d, comps=BOTH):
    """Runs a ball by balls faced, before and after: how early do they attack?"""
    among, a, b = windows(d, comps)
    x = d[among & ~d.wide.to_numpy() & (d.bf < 40).to_numpy()]
    g = lambda s: x[s[among & ~d.wide.to_numpy() & (d.bf < 40).to_numpy()]].groupby(['comp', 'bf']).runs.mean().groupby('bf').mean().round(3).tolist()
    return g(a), g(b)


# ---- the impact sub ---------------------------------------------------------------------------------------------------

def jumps(d, parts, gap=3):
    """How much each competition jumped, against the rest, at each season (three seasons from it on, less the three before). Same men, same grounds."""
    use = ~d.wide.to_numpy()
    v = fit(parts, d.runs.to_numpy('float32'), use)['season']
    g = pd.DataFrame(dict(comp=d.comp.to_numpy()[use], season=d.season.to_numpy()[use], v=6 * v[use])).groupby(['comp', 'season']).v.agg(['first', 'size'])
    t = g[g['size'] > 1500]['first'].unstack(0)
    out = []
    for cut in range(2012, 2025):
        x = t.loc[[y for y in t.index if cut <= y < cut + gap]].mean() - t.loc[[y for y in t.index if cut - gap <= y < cut]].mean()
        x = x.dropna()
        for c in x.index:
            rest = x.drop([q for q in ('IPL', 'SMA') if q in x.index and q != c and cut + gap > 2023] + [c])  # both have had the rule since 2022-23
            if len(rest) >= 3:
                out.append((c, cut, x[c] - rest.mean()))
    return pd.DataFrame(out, columns=['comp', 'cut', 'jump']), t


# ---- ahead of their time ----------------------------------------------------------------------------------------------

STYLES = {'six': ('Sixes', lambda d: d.six, lambda d: ~d.wide), 'quick': ('Runs off his first ten balls', lambda d: d.runs, lambda d: ~d.wide & (d.bf < 10)),
          'power': ('Scoring in the first six overs', lambda d: d.runs, lambda d: ~d.wide & (d.over < 6))}


def index(d, top, mask):
    """The whole game's rate each season, comparing like competitions with like: log rate = competition + season."""
    x = pd.DataFrame(dict(comp=d.comp.astype(str), season=d.season, v=top.astype('float64')))[mask]
    g = x.groupby(['comp', 'season']).v.agg(['sum', 'size'])
    g = g[g['size'] >= 1000].reset_index()
    A = pd.get_dummies(g.season).astype(float).to_numpy(), pd.get_dummies(g.comp).astype(float).to_numpy()
    w = np.sqrt(np.minimum(g['size'], 6000))
    b = np.linalg.lstsq(np.c_[A[0], A[1]] * w.to_numpy()[:, None], np.log(g['sum'] / g['size']) * w, rcond=None)[0]
    n = A[0].shape[1]
    level = np.exp(b[:n] + b[n:].mean())
    s = pd.Series(level, sorted(g.season.unique()))
    return s


def ahead(d, style, key='striker_id', least=250, span=3):
    """For every man (or side) and three seasons: his rate against others in the same competition, season and over, pulled in for luck; what that is on the whole
    game's scale; and the first season the whole game reached it. low: the same with his rate one and a half errors lower (nine in ten)."""
    _, top, mask = STYLES[style]
    m = mask(d) & (d.down < 6)
    x = pd.DataFrame(dict(key=d[key].astype(str), comp=d.comp.astype(str), season=d.season, over=d.over, match=d.match, v=top(d).astype('float64')))[m]
    x['e'] = x.groupby(['comp', 'season', 'over']).v.transform('mean')
    x['half'] = x.match % 2
    lvl = index(d, top(d), m)
    out = []
    g = x.groupby(['key', 'season', 'half']).agg(v=('v', 'sum'), e=('e', 'sum'), n=('v', 'size')).reset_index()
    for y in range(2008, int(lvl.index.max()) + 1):
        k = g[(g.season > y - span) & (g.season <= y)]
        t = k.groupby('key')[['v', 'e', 'n']].sum()
        t = t[t.n >= least]
        if len(t) < 20:
            continue
        h = [k[k.half == q].groupby('key')[['v', 'e']].sum().reindex(t.index) for q in (0, 1)]
        r = t.v / t.e
        noise = 1.2 * r.mean() / t.e if style == 'six' else ((x.v.var() / x.v.mean() ** 2) / t.n)
        spread = max(r.var() - noise.mean(), 1e-4)
        pull = spread / (spread + noise)
        mid = r.mean() + pull * (r - r.mean())
        err = np.sqrt(pull * noise)
        base = lvl.reindex(range(y - span + 1, y + 1)).mean()
        out.append(pd.DataFrame(dict(key=t.index, season=y, n=t.n, ratio=mid, err=err, rate=base * mid, low=base * (mid - 1.28 * err),
                                     h0=h[0].v / h[0].e, h1=h[1].v / h[1].e)))
    a = pd.concat(out, ignore_index=True)
    best = lvl.cummax()
    reach = lambda v, y: next((s for s, z in best.items() if s > y and z >= v), None)
    a['caught'] = [reach(v, y) for v, y in zip(a.rate, a.season)]
    a['caught_low'] = [reach(v, y) if v > lvl[y] else y for v, y in zip(a.low, a.season)]
    return a, lvl


# ---- ideas ------------------------------------------------------------------------------------------------------------

def ideas(d, spin):
    """Each idea's share by competition and season. spin: {bowler id: 'Spin' or 'Pace'} for the men we know."""
    kind = d.bowler_id.map(spin)
    o = d.drop_duplicates(['innings', 'over'])[['comp', 'season', 'match', 'innings', 'inn', 'over', 'bowler_id', 'toss_won', 'bowl']].copy()
    o['kind'] = kind[o.index]
    known = o[o.kind.isin(['Spin', 'Pace'])]
    o['next'] = o.groupby('innings').bowler_id.shift(-2)
    legs = o.sort_values(['innings', 'over'])
    out = {}

    def add(name, x, yes):
        g = pd.DataFrame(dict(comp=x.comp.astype(str), season=x.season, match=x.match, v=yes.astype('float64'))).groupby(['comp', 'season'])
        m = g.v.agg(['mean', 'size']).join(g.match.nunique().rename('matches'))
        sd = pd.DataFrame(dict(comp=x.comp.astype(str), season=x.season, match=x.match, v=yes.astype('float64'))).groupby(['comp', 'season', 'match']).v.agg(['sum', 'size'])
        r = m['mean'].reindex(sd.index.droplevel(2)).to_numpy()
        se = np.sqrt((((sd['sum'] - r * sd['size']) ** 2).groupby(level=[0, 1]).sum())) / sd['size'].groupby(level=[0, 1]).sum()
        out[name] = m.assign(se=se)[m.matches >= 10].reset_index()

    add('spin first over', known[known.over == 0], known[known.over == 0].kind == 'Spin')
    p = known[known.over < 6]
    add('spin in the powerplay', p, p.kind == 'Spin')
    p = known[known.over >= 15]
    add('spin at the death', p, p.kind == 'Spin')
    p = known[known.over.between(6, 14)]
    add('spin in the middle', p, p.kind == 'Spin')
    p = legs[legs.next.notna()]
    add('one over and off', p, p.next != p.bowler_id)
    f = o[(o.over == 0) & (o.inn == 0)]
    add('field first', f, ~f.toss_won.astype(bool))
    w = d[(d.over >= 15)]
    add('wides at the death', w, w.wide)
    b = o.groupby(['comp', 'season', 'match', 'innings'], observed=True).bowler_id.nunique().reset_index()
    add('six bowlers or more', b, b.bowler_id >= 6)
    q = d[~d.wide & (d.bf < 10) & (d.down < 6)]
    add('six in his first ten balls', q, q.six)
    dot = d[~d.wide & (d.down < 6)]
    add('dot balls', dot, dot.runs == 0)
    one = d[~d.wide & (d.down < 6)]
    add('twos', one, one.runs == 2)
    return out


def fate(t):
    """An idea's story: log-free, competitions like with like. First, highest and last three seasons, with errors, and one word."""
    A = np.c_[pd.get_dummies(t.season).astype(float).to_numpy(), pd.get_dummies(t.comp).astype(float).to_numpy()]
    w = 1 / np.sqrt(t.se ** 2 + .02 ** 2 * t['mean'].mean())
    C = np.linalg.pinv((A * w.to_numpy()[:, None]).T @ (A * w.to_numpy()[:, None]))
    b = C @ (A * w.to_numpy()[:, None]).T @ (t['mean'] * w).to_numpy()
    ys = sorted(t.season.unique())
    n = len(ys)
    chi = float((((t['mean'] - A @ b) * w) ** 2).sum() / max(len(t) - np.linalg.matrix_rank(A), 1))
    V, mid = C[:n, :n] * max(chi, 1), b[n:].mean()
    s = pd.Series(b[:n] + mid, ys)
    three = np.array([np.r_[np.zeros(i), np.ones(3) / 3, np.zeros(n - i - 3)] for i in range(n - 2)])
    v = three @ b[:n]
    gap = lambda i, j: (v[i] - v[j], float(np.sqrt((three[i] - three[j]) @ V @ (three[i] - three[j]))))
    top, last = int(v.argmax()), n - 3
    up, eu = gap(last, 0)
    fall, ef = gap(top, last)
    rise, er = gap(top, 0)
    word = 'spread' if up > 2 * eu and not (fall > 2 * ef and fall > rise / 2) else 'died out' if rise > 2 * er and fall > 2 * ef and fall > rise / 2 else \
        'went away' if up < -2 * eu else 'no clear change'
    return dict(word=word, seasons=ys, line=s.round(4).tolist(), first=round(v[0] + mid, 4), last=round(v[last] + mid, 4), top=round(v[top] + mid, 4), when=int(ys[top + 1]),
                change=[round(up, 4), round(up - 1.96 * eu, 4), round(up + 1.96 * eu, 4)])
