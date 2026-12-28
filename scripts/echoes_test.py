"""Echoes: do the matches that looked like this one say how it will end? The rule was written, and committed, before any result was seen.

    python scripts/heavy.py --need 2 scripts/echoes_test.py states        # raw/every_ball -> .refresh/echoes/<FORMAT>.npz
    python scripts/heavy.py --need 2 scripts/echoes_test.py tune          # settles the weights, on matches of 2016 to 2020 only
    python scripts/heavy.py --need 2 scripts/echoes_test.py test          # the one look at 2021 on: data/echoes/result.json

THE RULE
A position is the score at the end of an over: after overs 2 to 19 of a T20 innings, every fifth over of an ODI innings, every tenth of a Test
innings. Full-length matches only (no revised targets), with a result, or a draw in Tests. Ties and no results are left out.

Look-alikes. Only matches that began before 1 January of the position's year may be used. For T20s and ODIs they are at the same over of the same
innings; for Tests in the same innings of the match. The nearest 50 different matches are taken, by the distance between: runs (in a chase, runs
still needed; in Tests, the lead), wickets down, and the score and wickets half-way to this point, which is the shape of the innings; in Tests
also the overs left in the match and the overs this innings has lasted. Runs are divided by how fast runs came in that competition in the three
years up to then. The weights are settled on 2016 to 2020 and then left alone.

Test 1, the forecast. The share of the 50 that the side batting went on to win (in Tests, the shares won, drawn and lost) is the forecast. The
rival is a plain model: logistic regression on runs, wickets and time left (in a chase the runs needed; in Tests the lead), with their squares and
products, one for each innings, fitted afresh each year on the same earlier matches, with the same allowance for the times. Both are scored on
every position of every match from 2021 on, by squared error (0 is perfect), each match counting once. In each format the look-alikes pass if
their average error is no greater than the plain model's. Where they fail, the page makes no forecast for that format from them: it shows the
matches as look-alikes and says that the plain model does better. The 95% range comes from drawing the matches again.

Test 2, the likeness. The 50 must be alike in what came next, not only in what we matched them on. For every first innings (in Tests, every
innings) from 2021 on: how far were the runs the side still added from the runs each look-alike still added? The rival is the 50 matches with the
nearest plain score at that over, whatever the wickets, the shape or the times. A format passes if the look-alikes are closer, with the whole 95%
range on their side. And in nine positions of ten the tenth nearest must be within 10% of the runs or 10 runs, and one wicket. A format that
fails either isn't published at all.

Nothing above changes after the test has been run."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
WORK = ROOT / '.refresh/echoes'
MARKS = {'T20': range(2, 20), 'ODI': range(5, 50, 5), 'TEST': range(10, 200, 10)}
FULL = {'T20': 20, 'ODI': 50}
NEAR, TEST_OVERS = 50, 450


def states(fmt):
    """One row for each position: match, date, competition, innings, over, runs, wickets, the same half-way, lead or need, overs left, runs still to come, result for the side batting."""
    from every_ball import load
    d = load(fmt, ['comp', 'mid', 'date', 'inn', 'bat', 'over', 'runs', 'extras', 'kind', 'winner', 'target_runs', 'target_overs', 'overs'])
    d['r'], d['w'] = d.runs + d.extras, (d.kind != '').astype(int)
    g = d.groupby(['comp', 'mid', 'inn', 'over'], sort=True).agg(date=('date', 'first'), bat=('bat', 'first'), r=('r', 'sum'), w=('w', 'sum'), winner=('winner', 'first'),
                                                              target=('target_runs', 'first'), tov=('target_overs', 'first'), overs=('overs', 'first')).reset_index()
    rows = []
    for (comp, mid), m in g.groupby(['comp', 'mid'], sort=False):
        won, top = m.winner.iloc[0], FULL.get(fmt)
        if top and (not won or m.overs.iloc[0] != top or (m.tov.dropna() != top).any() or m.inn.max() != 1):
            continue
        made, bowled = {}, 0
        for inn, x in m.groupby('inn', sort=True):
            bat, over = x.bat.iloc[0], x.over.to_numpy()
            r, w = np.zeros(over.max() + 2, int), np.zeros(over.max() + 2, int)
            r[over + 1], w[over + 1] = x.r, x.w
            r, w = r.cumsum(), w.cumsum()
            lead0 = made.get(bat, 0) - sum(v for k, v in made.items() if k != bat)
            res = 1 if won == bat else 0 if won else .5
            for o in MARKS[fmt]:
                if o > over.max() or w[o] >= 10 or (top and inn == 1 and r[o] > made_first):
                    break
                h = o // 2
                rows.append((comp, mid, x.date.iloc[0], inn, o, r[o], w[o], r[h], w[h], lead0 + r[o], (top or TEST_OVERS) - bowled - o if not top else top - o, r[-1] - r[o], res))
            made[bat] = made.get(bat, 0) + r[-1]
            made_first = r[-1] if inn == 0 else made_first
            bowled += over.max() + 1
    s = pd.DataFrame(rows, columns=['comp', 'mid', 'date', 'inn', 'over', 'r', 'w', 'rh', 'wh', 'lead', 'left', 'more', 'res'])
    s['year'] = s.date.str[:4].astype(int)
    first = g[g.inn == 0] if fmt != 'TEST' else g
    pace = first.assign(year=first.date.str[:4].astype(int)).groupby(['comp', 'year']).agg(r=('r', 'sum'), n=('r', 'size')).reset_index()
    WORK.mkdir(parents=True, exist_ok=True)
    s.to_parquet(WORK / f'{fmt}.parquet')
    pace.to_parquet(WORK / f'{fmt}-pace.parquet')
    print(fmt, s.groupby(['comp', 'mid']).ngroups, 'matches', len(s), 'positions,', s.date.min(), 'to', s.date.max())


def paces(fmt):
    """{(competition, year): runs an over in the three years up to it, leaning on all of the format by 1,000 overs}; `now` is what was known on 1 January."""
    p = pd.read_parquet(WORK / f'{fmt}-pace.parquet')
    own, now = {}, {}
    for c in p.comp.unique():
        for y in range(p.year.min(), p.year.max() + 2):
            for out, lo, hi in ((own, y - 2, y), (now, y - 3, y - 1)):
                a = p[p.year.between(lo, hi)]
                a = a if len(a) else p[p.year == p.year.min()]
                b = a[a.comp == c]
                base = a.r.sum() / a.n.sum()
                out[c, y] = (b.r.sum() + 1000 * base) / (b.n.sum() + 1000)
    return own, now


def shape(s, pace, fmt, wt):
    """The numbers two positions are compared on, already weighted, so that distance is plain distance. Runs come out as today's at 1 run an over = 1."""
    f = np.array([pace[k] for k in zip(s.comp, s.year)])
    main = np.where(s.inn == 1, -s.lead, s.r) if fmt != 'TEST' else s.lead
    scale = s.over.to_numpy() ** .5 * 2.2 if fmt != 'TEST' else 60.
    cols = [main / f / scale * (5 if fmt != 'TEST' else 3), s.w * wt['w'], s.rh / f / np.sqrt(s.over / 2) * 5 / 2.2 * wt['shape'] if fmt != 'TEST' else s.r / f / 20 * wt['shape'], s.wh * wt['w'] * wt['shape']]
    if fmt == 'TEST':
        cols += [np.clip(s.left, 0, None) / 45 * wt['time'], s.over / 20 * wt['shape']]
    return np.stack([np.asarray(c, float) for c in cols], 1).astype('float32')


def nearest(Q, P, match, k=NEAR, spare=10):
    """The k nearest rows of P to each row of Q, one from each match."""
    out = np.empty((len(Q), k), int)
    for a in range(0, len(Q), 256):
        d = ((Q[a:a + 256, None] - P[None]) ** 2).sum(2)
        n = min(k * spare, d.shape[1])
        i = np.argpartition(d, n - 1, 1)[:, :n]
        i = np.take_along_axis(i, np.argsort(np.take_along_axis(d, i, 1), 1), 1)
        for j, row in enumerate(i):
            _, at = np.unique(match[row], return_index=True)
            out[a + j] = row[np.sort(at)[:k]]
    return out


def plain(s, pace, fmt):
    f = np.array([pace[k] for k in zip(s.comp, s.year)])
    if fmt == 'TEST':
        x = [s.lead / f / 30, s.w / 3, np.clip(s.left, 0, None) / 150]
    else:
        T = FULL[fmt]
        x = [np.where(s.inn == 1, -s.lead, s.r) / f / T * 2, s.w / 3, s.left / T * 2]
    x = np.stack([np.asarray(c, float) for c in x], 1)
    if fmt != 'TEST':
        x = np.c_[x, np.where(s.inn == 1, np.clip(x[:, 0] / x[:, 2], 0, 4), x[:, 0] / (2 - x[:, 2]))]          # the rate needed, or the rate so far
    n = x.shape[1]
    return np.c_[x, *[x[:, i] * x[:, j] for i in range(n) for j in range(i, n)]]


def run(fmt, years, wt, model=True, naive=True):
    """Every position of these years with both forecasts' errors and both sets' distance in what came next."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    s = pd.read_parquet(WORK / f'{fmt}.parquet')
    own, now = paces(fmt)
    s['match'] = s.groupby(['comp', 'mid'], sort=False).ngroup()
    fo = np.array([own[k] for k in zip(s.comp, s.year)])
    s['next'] = s.more / fo
    lab = [0, .5, 1] if fmt == 'TEST' else [0, 1]
    out = []
    for y in years:
        for inn in sorted(s.inn.unique()):
            q, p = s[(s.year == y) & (s.inn == inn)], s[(s.year < y) & (s.inn == inn)]
            if not len(q): continue
            if model:
                X, Z = plain(p, own, fmt), plain(q, now, fmt)
                sc = StandardScaler().fit(X)
                m = LogisticRegression(C=1., max_iter=3000).fit(sc.transform(X), (p.res * 2).astype(int), sample_weight=1 / p.groupby('match').match.transform('size'))
                pr = m.predict_proba(sc.transform(Z))
                assert list(m.classes_) == [int(2 * v) for v in lab]
            for o in (sorted(q.over.unique()) if fmt != 'TEST' else [None]):
                a, b = (q, p) if o is None else (q[q.over == o], p[p.over == o])
                i = nearest(shape(a, now, fmt, wt), shape(b, own, fmt, wt), b.match.to_numpy())
                res, nxt = b.res.to_numpy()[i], b.next.to_numpy()[i]
                share = np.stack([(res == v).mean(1) for v in lab], 1)
                truth = np.stack([a.res == v for v in lab], 1).astype(float)
                half = 1 if fmt == 'TEST' else .5
                r = a[['comp', 'mid', 'match', 'year', 'inn', 'over']].copy()
                r['near'] = ((share - truth) ** 2).sum(1) * half
                r['chance'] = share[:, -1]
                fq = np.array([now[k] for k in zip(a.comp, a.year)])
                if model:
                    e = pr if o is None else pr[(q.over == o).to_numpy()]
                    r['plain'] = ((e - truth) ** 2).sum(1) * half
                real = a.more.to_numpy() / fq
                r['far'] = np.abs(nxt - real[:, None]).mean(1) * fq
                if naive:
                    u, v = (a.lead, b.lead) if fmt == 'TEST' else (a.r, b.r)
                    n = np.stack([u, a.over * 1e3], 1).astype('float32'), np.stack([v, b.over * 1e3], 1).astype('float32')
                    k = nearest(*n, b.match.to_numpy())
                    r['far_naive'] = np.abs(b.more.to_numpy()[k] - a.more.to_numpy()[:, None]).mean(1)
                ten = b.iloc[i[:, 9]]
                here, there = (a.lead, ten.lead) if (fmt == 'TEST' or inn == 1) else (a.r, ten.r)
                ft = np.array([own[k] for k in zip(ten.comp, ten.year)])
                gap = np.abs(here.to_numpy() - there.to_numpy() / ft * fq)
                r['close'] = (gap <= np.maximum(10, .1 * np.abs(here.to_numpy()))) & (np.abs(a.w.to_numpy() - ten.w.to_numpy()) <= 1)
                out.append(r)
    return pd.concat(out)


def by_match(r, cols):
    return r.groupby('match')[cols].mean()


def spread(v, times=2000, seed=1):
    v = v.to_numpy()
    b = v[np.random.default_rng(seed).integers(0, len(v), (times, len(v)))].mean(1)
    return [round(float(x), 5) for x in (v.mean(), *np.quantile(b, [.025, .975]))]


GRID = [dict(w=w, shape=s, time=t) for w in (.7, 1., 1.5, 2.2) for s in (0., .3, .6) for t in (.5, 1., 2.)]


def tune():
    out = {}
    for fmt in ('T20', 'ODI', 'TEST'):
        best = []
        for wt in GRID:
            if fmt != 'TEST' and wt['time'] != 1.: continue
            r = run(fmt, range(2016, 2021), wt, model=False, naive=False)
            best.append((by_match(r, ['near']).near.mean(), wt))
            print(fmt, wt, round(best[-1][0], 5), flush=True)
        out[fmt] = min(best, key=lambda b: b[0])[1]
    (ROOT / 'data/echoes').mkdir(exist_ok=True)
    (ROOT / 'data/echoes/weights.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(out)


def test():
    wts, out = json.loads((ROOT / 'data/echoes/weights.json').read_text()), {}
    for fmt in ('T20', 'ODI', 'TEST'):
        r = run(fmt, range(2021, 2027), wts[fmt])
        e = by_match(r, ['near', 'plain'])
        f = by_match(r if fmt == 'TEST' else r[r.inn == 0], ['far', 'far_naive'])
        d, g = spread(e.near - e.plain), spread(f.far - f.far_naive)
        close = float(r.close.mean())
        out[fmt] = dict(matches=len(e), positions=len(r), near=round(float(e.near.mean()), 5), plain=round(float(e.plain.mean()), 5), gap=d, forecast=bool(d[0] <= 0),
                        next=round(float(f.far.mean()), 2), next_rival=round(float(f.far_naive.mean()), 2), next_gap=g, close=round(close, 4), alike=bool(g[2] < 0 and close >= .9))
        print(fmt, json.dumps(out[fmt]), flush=True)
    (ROOT / 'data/echoes/result.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    job = sys.argv[1]
    if job == 'states':
        for fmt in MARKS: states(fmt)
    else:
        dict(tune=tune, test=test)[job]()
