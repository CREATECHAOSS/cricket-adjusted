"""What every ball did to the match, and what it could have done instead. After great_model.py states and around.

    python scripts/heavy.py --need 1.7 scripts/turning_balls.py models T20      # and ODI, T20 _fresh, ODI _fresh: The Greatest Matches' own odds again, keeping the models -> .refresh/turning/
    python scripts/heavy.py --need 1.5 scripts/turning_balls.py balls           # one row a ball of every tournament match with odds -> balls.parquet, supers.json

- The odds are The Greatest Matches': each match read by a model of other matches from the years around it.
- A match cut by rain has no odds there. If its chase went to the end, its last 18 balls (30 in an ODI) are read here by the same ball-by-ball sums, which only
  need the runs, balls and wickets left. A chase of 20 overs or fewer is read as a T20, whatever the tournament.
- Super overs are worked out the same way: 6 balls and 2 wickets, from how often top-order pairs were out or scored in the last over of a chase.
- The final of 2019 had a rule of its own: level after the super over, the side with more boundaries won, and England had more. So a tie was worth
  more than half to them all through the last over, and New Zealand needed 16 in the super over, not 15, to win.
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import great_model as G  # noqa: E402
from turning_data import OUT  # noqa: E402

END = {'T20': 18, 'ODI': 30}
SETS = [('T20', ''), ('ODI', ''), ('T20', '_fresh'), ('ODI', '_fresh')]
FINAL19 = '1144530'
STOPPED = {'65272', '66205', '412686'}                              # rain ended these at the end of an over, so the files look like shorter chases played out


# ---------------------------------------------------------------- the same models again, kept
def models(g, tag=''):
    made, bs, real, right = [], [], G.Model, G.correct

    class Kept(real):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            made.append(self)

    def correct(*a, **k):
        bs.append(right(*a, **k))
        return bs[-1]
    G.Model, G.correct = Kept, correct
    d, p, raw = G.around(g, tag)
    G.Model, G.correct = real, right
    was = pd.read_parquet(G.OUT / f'{g}{tag}_p.parquet').p.to_numpy()
    print(g, tag, 'furthest from the odds on the page:', float(np.abs(was - p).max()))
    years = np.unique(d.year)
    assert len(made) == 6 * len(years) and len(bs) == 3 * len(years) and np.abs(was - p).max() < 1e-4
    keep = {(int(y), f): dict(p=made[6 * i + f].p, f=made[6 * i + f].f, P=made[6 * i + f].P.astype('float32'), b=made[6 * i + f].b, v=made[6 * i + f].v, fix=bs[3 * i + f]) for i, y in enumerate(years) for f in range(3)}
    with open(OUT / f'{g}{tag}_models.pkl', 'wb') as f:
        pickle.dump(keep, f)


def load_models(g, tag=''):
    keep = pickle.load(open(OUT / f'{g}{tag}_models.pkl', 'rb'))
    out = {}
    for k, v in keep.items():
        m = object.__new__(G.Model)
        m.g, m.full = g, G.OVERS[g] * 6
        for x in ('p', 'f', 'P', 'b', 'v', 'fix'):
            setattr(m, x, v[x])
        out[k] = m
    return out


def folds(n):
    return np.random.default_rng(11).integers(0, 3, n)


def chance(m, inn, left, down, score, s, par, edge):
    """The chasing side's chance in any position. s: the first innings' total (a chase wants s + 1)."""
    d = pd.DataFrame(dict(inn=inn, left=left, down=down, score=score, s=s, par=par, edge=edge)).reset_index(drop=True)
    over = ((d.inn == 0) & ((d.left <= 0) | (d.down >= 10))).to_numpy()              # the first innings ends here: the chase starts
    d.loc[over, 's'] = d.score[over]
    d.loc[over, ['inn', 'left', 'down', 'score']] = [1, m.full, 0, 0]
    done = ((d.inn == 1) & ((d.left <= 0) | (d.down >= 10) | (d.score > d.s))).to_numpy()
    out = np.where(d.score > d.s, 1., np.where(d.score == d.s, .5, 0.))
    if (~done).any():
        x = d[~done]
        z, X = G.terms(m.raw(x), x.inn.to_numpy(), x.left.to_numpy(), x.edge.to_numpy(), m.full)
        out[~done] = G.expit(z + X @ m.fix)
    return out


# ---------------------------------------------------------------- super overs, and the final of 2019
def super_over(f, level=.5):
    """Tables of a super over from a model's frequencies f: Q[b, w, need], the chasing pair's chance with b balls and w wickets left, a level finish worth
    `level` to them; and S[b, w, runs], how the first side's runs still to come fall."""
    most = 40
    Q = np.zeros((7, 3, most))
    Q[:, :, 0] = 1
    Q[0, :, 1] = Q[:, 0, 1] = level
    S = np.zeros((7, 3, most))
    S[0, :, 0] = S[:, 0, 0] = 1
    N = np.arange(most)
    for b in range(1, 7):
        i, _, j = G.cells(b, 0, np.maximum(N, 1))
        q = f[i, 0, j]                                                                 # by the rate wanted
        a = f[i, 0, G.cells(b, 0, 13 * b / 6)[2]]                                      # the first side goes for all it can: as if 13 an over were wanted
        for w in (1, 2):
            for x, (r, out, legal) in enumerate(G.OUTCOMES):
                if legal:
                    Q[b, w, 1:] += q[1:, x] * Q[b - 1, w - out, np.maximum(N[1:] - r, 0)]
                    S[b, w, r:] += a[x] * S[b - 1, w - out, :most - r]
            again = [(x, r, out) for x, (r, out, legal) in enumerate(G.OUTCOMES) if not legal]
            for n in range(1, most):
                Q[b, w, n] += sum(q[n, x] * Q[b, w - out, max(n - r, 0)] for x, r, out in again)
            for n in range(most):
                S[b, w, n] += sum(a[x] * S[b, w - out, n - r] for x, r, out in again if n >= r)
    return Q, S


def before_chase(Q, S, b, w, runs):
    """The second pair's chance while the first is still in, with `runs` made."""
    k = np.arange(S.shape[2])
    need = np.minimum(runs + k + 1, Q.shape[2] - 1)
    return float(S[b, w] @ Q[6, 2, need] / S[b, w].sum())


def level_after(f, balls=36):
    """Chance that a chase ends level, by balls left, wickets down and runs wanted: the same sums as great_model.play_out."""
    most = 6 * balls
    P = np.zeros((balls + 1, 11, most + 1))
    P[0, :, 1] = P[:, 10, 1] = 1
    N, w = np.arange(most + 1), np.arange(10)
    for b in range(1, balls + 1):
        i, j, k = G.cells(b, np.repeat(w[:, None], most, 1), N[None, 1:])
        q = np.concatenate([np.zeros((10, 1, len(G.OUTCOMES))), f[np.broadcast_to(i, k.repeat(10, 0).shape), j, k.repeat(10, 0)]], 1)
        now = sum(q[..., x] * P[b - 1, out:10 + out][:, np.maximum(N - r, 0)] for x, (r, out, legal) in enumerate(G.OUTCOMES) if legal)
        for n in range(1, most + 1):
            P[b, :10, n] = now[:, n] + sum(q[:, n, x] * P[b, out:10 + out, max(n - r, 0)] for x, (r, out, legal) in enumerate(G.OUTCOMES) if not legal and not out)
            P[b, :10, n] += q[:, n, 11] * P[b, 1:11, n - 1]
    return P


# ---------------------------------------------------------------- one row a ball
KEYS = ['comp', 'mid', 'inn']
WHO = [*KEYS, 'over', 'ball', 'striker', 'bowler', 'runs', 'extras', 'byes', 'wide', 'nb', 'legal', 'kind', 'out', 'non']


def raw_balls(comp):
    from every_ball import load
    if comp in ('T20I', 'ODI'):
        return pd.read_parquet(G.OUT / f'fresh/{comp}.parquet')
    d = load('T20')
    return d[d.comp == comp]


def every(cups):
    want = {(f['comp'], f['id']) for c in cups.values() for f in c['fixtures']}
    comps = sorted({c for c, _ in want})
    who = []
    for c in comps:
        d = raw_balls(c)
        d = d[d.mid.isin({i for k, i in want if k == c}) & (d.inn < 2)]
        who.append(d[[*WHO, 'date', 'bat', 'bowl', 'target_runs', 'target_overs', 'overs']])
    who = pd.concat(who, ignore_index=True)
    who['n'] = who.groupby(KEYS).cumcount()
    out, had = [], set()
    for g, tag in SETS:
        d, m = G.read(g, tag)
        d['p'] = pd.read_parquet(G.OUT / f'{g}{tag}_p.parquet').p.astype(float)
        d['to'] = d.p + G.steps(d) / 100
        d['mid'], d['comp'], d['fold'] = m.mid.to_numpy()[d.m], m.comp.to_numpy()[d.m], folds(len(m))[d.m]
        d = d[[k in want and k not in had for k in zip(d.comp, d.mid)]]
        had |= set(zip(d.comp, d.mid))
        d['n'] = d.groupby(KEYS).cumcount()
        out.append(d.drop(columns=['m']).assign(g=g, tag=tag, cut=False))
    out.append(rain(who, had, want))
    d = pd.concat(out, ignore_index=True).merge(who, on=[*KEYS, 'n'])
    assert (d.tot == d.runs + d.extras).all() and len(d) == sum(map(len, out))
    return d.sort_values(['date', 'comp', 'mid', 'inn', 'n'], kind='stable').reset_index(drop=True)


def rain(who, had, want):
    """The last balls of chases that rain had cut, read as said at the top."""
    x = who[[k not in had for k in zip(who.comp, who.mid)]].copy()
    x['tot'], x['wkt'] = x.runs + x.extras, (x.kind != '').astype(int)
    by = x.groupby(KEYS, sort=False)
    x['score'], x['down'] = by.tot.cumsum() - x.tot, by.wkt.cumsum() - x.wkt
    x['done'] = x.legal.astype(int)
    x['fair'] = (~(x.wide | x.nb)).astype(int)
    e = by.agg(s=('tot', 'sum'), w=('wkt', 'sum'), n=('fair', 'sum')).reset_index()
    first = {(c, i): s for c, i, k, s in e[['comp', 'mid', 'inn', 's']].itertuples(index=False) if k == 0}
    x = x[x.inn == 1].copy()
    x['s'] = np.where(x.target_runs.notna(), x.target_runs - 1, [first.get(k, np.nan) for k in zip(x.comp, x.mid)])
    x['cap'] = np.round(x.target_overs.fillna(x.overs) * 6)
    x['left'] = x.cap - x.done
    end = e[e.inn == 1].set_index(['comp', 'mid'])[['s', 'w', 'n']]
    x['g'] = np.where(x.cap <= 120, 'T20', 'ODI')
    keep, full = [], json.loads((OUT / 'files.json').read_text(encoding='utf-8'))
    won = {(f['c'], f['id']): f for f in full}
    for k, v in x.groupby(['comp', 'mid'], sort=False):
        s, w, n = end.loc[k]
        o, r = v.s.iloc[0], won[k]
        if not (n >= v.cap.iloc[0] or w >= 10 or s > o) or s != s or r['none'] or v.cap.iloc[0] < 30:
            continue                                                                   # stopped by rain before the end
        if v.cap.iloc[0] % 6 or s > o + 6 or k[1] in STOPPED:                         # part of an over, or further ahead than one ball can take a side: rain ended it, and nobody knew it would
            continue
        res = 1. if s > o else .5 if s == o else 0.
        if res != .5 and r['won'] != (v.bat if res else v.bowl).iloc[0]:
            continue
        keep.append(v.assign(won2=res))
    x = pd.concat(keep)
    x = x[x.left <= x.g.map(END)]
    x['year'] = x.date.str[:4].astype(int)
    p = np.empty(len(x))
    for g in ('T20', 'ODI'):
        M = load_models(g)
        for y in x.year[x.g == g].unique():
            k = ((x.g == g) & (x.year == y)).to_numpy()
            v = x[k]
            m = M[min(M, key=lambda q: (abs(q[0] - y), q[1]))]
            p[k] = chance(m, 1, v.left.to_numpy(int), v.down.to_numpy(int), v.score.to_numpy(int), v.s.to_numpy(int), G.USUAL[g], 0.)
    x['p'] = p
    last = ~x.duplicated(['comp', 'mid'], keep='last')
    x['to'] = np.where(last, x.won2, x.p.shift(-1))
    print('cut by rain, read at the end:', x.drop_duplicates(['comp', 'mid']).shape[0], 'matches')
    cols = ['inn', 'left', 'down', 'score', 'tot', 'wkt', 'fair', 'year', 's', 'won2', 'p', 'to', 'mid', 'comp', 'n', 'g', 'done0']
    return x.assign(done0=x.done)[cols].assign(par=[float(G.USUAL[g]) for g in x.g], edge=0., fold=0, tag='', cut=True).astype({c: int for c in ('left', 'down', 'score', 's')})


def supers(cups):
    """Every super over in a tournament match, ball by ball, with the chance of the side batting second in it."""
    import zipfile
    from every_ball import FILES, root
    want, out = {(f['comp'], f['id']): f for c in cups.values() for f in c['fixtures'] if f['extra']}, []
    M = {g: load_models(g) for g in ('T20', 'ODI')}
    for comp in sorted({c for c, _ in want}):
        with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
            for (c, i), f in want.items():
                if c != comp:
                    continue
                d = json.loads(z.read(f'{i}.json'))
                inns = [x for x in d['innings'] if x.get('super_over')]
                g = 'T20'                                                              # one-day cups have had one, and six balls are six balls
                m = M[g][min(M[g], key=lambda q: (abs(q[0] - int(f['date'][:4])), q[1]))]
                more = {t: n for t, n in f['fours']}
                own = i == FINAL19
                for r in range(0, len(inns), 2):
                    one, two = inns[r:r + 2]
                    level = .5
                    if own:                                                            # boundaries break the tie
                        level = float(more[two['team']] > more[one['team']])
                    Q, S = super_over(m.f, level)
                    runs, rows = 0, []
                    for side, x in enumerate((one, two)):
                        b, w, mine = 6, 2, 0
                        for o in x['overs']:
                            for q in o['deliveries']:
                                p = before_chase(Q, S, b, w, mine) if side == 0 else float(Q[b, w, max(runs - mine + 1, 0)])
                                e, k = q.get('extras', {}), [v for v in q.get('wickets', []) if v['kind'] not in ('retired hurt', 'retired not out')]
                                rows.append(dict(side=side, left=b, wk=w, score=mine, p=p, striker=q['batter'], bowler=q['bowler'], runs=q['runs']['batter'], extras=q['runs']['extras'],
                                                 byes=e.get('byes', 0) + e.get('legbyes', 0), wide='wides' in e, nb='noballs' in e, kind=k[0]['kind'] if k else '', out=k[0]['player_out'] if k else ''))
                                mine += q['runs']['total']
                                b -= not {'wides', 'noballs'} & set(e)
                                w -= len(k)
                        if side == 0:
                            runs = mine
                    end = 1. if mine > runs else level if mine == runs else 0.
                    for u, v in zip(rows, rows[1:] + [None]):
                        u['to'] = v['p'] if v else end
                    out.append(dict(comp=c, id=i, round=r // 2, one=one['team'], two=two['team'], target=runs + 1, start=rows[0]['p'], level=level, last=r + 2 >= len(inns), balls=rows))
    return out


def balls():
    cups = json.loads((OUT / 'cups.json').read_text(encoding='utf-8'))
    d = every(cups)
    s = supers(cups)
    first = [x['target'] - 1 for x in s]
    print(len(s), 'super overs; first side made', np.mean(first).round(1), '; second side won', np.mean([x['balls'][-1]['to'] for x in s]).round(2), 'said', np.mean([x['start'] for x in s]).round(2))
    # the final of 2019: a tie leaves the chasing side with its chance of the super over, and level again is enough for them
    f = next(x for x in s if x['id'] == FINAL19)
    m = load_models('ODI')
    k = (d.mid == FINAL19) & (d.inn == 1) & (d.left <= 60)
    q = m[int(d.year[k].iloc[0]), int(d.fold[k].iloc[0])]
    L = level_after(q.f, 60)
    n = np.minimum((d.s + 1 - d.score)[k], L.shape[2] - 1)
    tie = L[d.left[k], d.down[k], n]
    v = 1 - f['start']                                                                # England bat first in it: their chance is what's left over
    d.loc[k, 'p'] += (v - .5) * tie
    i = d.index[k]
    d.loc[i[:-1], 'to'] = d.p[i[1:]].to_numpy()
    d.loc[i[-1], 'to'] = v
    print('final of 2019: a tie is worth', round(v, 3), 'to England; chance of a tie before each of the last ten balls', tie[-10:].round(2))
    d.to_parquet(OUT / 'balls.parquet')
    (OUT / 'supers.json').write_text(json.dumps(s), encoding='utf-8')
    print(len(d), 'balls of', d.drop_duplicates(['comp', 'mid']).shape[0], 'matches;', round((d.to - d.p).abs().max(), 2))


if __name__ == '__main__':
    models(*sys.argv[2:]) if sys.argv[1] == 'models' else balls()
