"""The Long Game: the chance of a win, a draw and a defeat after every over of a Test.

    python scripts/heavy.py scripts/long_game.py states         # one row per over of every Test on file -> .refresh/long/
    python scripts/heavy.py scripts/long_game.py dev            # 2009-2016, each year from earlier Tests only: for building
    python scripts/heavy.py scripts/long_game.py final          # 2017-2026, the same way, looked at once

What it may know at a moment: the innings, runs, wickets, overs bowled so far, whether sides declared, the ground's country, home
side, the date, both sides' results and players' records BEFORE the match, and what has happened in the match so far.
What the files don't say, so it can't know: overs lost to rain and light, the day of the match, the forecast.
The number of days in a file's date list is known only afterwards, so it is never used.

THE TEST, written on 28 December 2026 before any model was fitted or any lookup scored.
Building uses Tests up to 2016 only. The verdict is 2017-2026 (about 390 Tests), every year forecast from earlier years alone, with
the design frozen and committed first. It is looked at once. A second look would need Tests from 2027.
Every match counts the same, however long it lasted: a match's score is the mean over its overs (log-loss of win, draw, loss for the
side batting first). Ranges come from drawing whole matches again, 2,000 times. Ties and the forfeited Test of 2006 are left out.

Rivals, each with its bands and smoothing picked on 2009-2016, so that they are as good as they can be:
  lookup      how often a side in this position went on to win, draw or lose: innings, day (90 overs bowled is a day), lead, wickets
  frequency   the same knowing only the innings and the day
  ratings     the odds before the match from past results (Elo), which never move

It PASSES if all of these hold on 2017-2026:
  1. log-loss beats `lookup`, `frequency` and `ratings`, each with a 95% range above zero.
  2. it is ahead of `lookup` both early (the first 180 overs) and late (after them).
  3. on draws alone (draw or not), it beats `lookup` with a 95% range above zero, and is ahead both early and late.
  4. calibration. States at 45, 135, 225, 315 and 405 overs, those in progress. For each of draw, first side wins, second side wins,
     early (45, 135) and late (225 on): the slope's 99% range contains 1, the 99% range of (share that happened - mean chance given)
     contains 0, and that gap is at most 5 points. (99%, because with twelve ranges at 95% a perfect model would fail half the
     time.) The width of each range is published, so that a pass from too few matches shows as one.
All of it, or there is no page and the result is written up as a failure. Changes after this line are logged in CHANGES.
"""
CHANGES = ['28 December 2026, before any model: rule 4 first asked for twelve 95% ranges, which a perfect model would often fail. Now 99%, with a limit on the size of the miss.',
           '28 December 2026, before the final look: design frozen. Tried on 2009-2016 and kept: working backwards over lead, wickets and overs left; doubt about the pitch and the sides; '
           'the ground and country; men still to bat and settled batters as runs on the lead; a draw correction with its own steepness; a small term for batting first; Tests counting half after four years. '
           'Tried and dropped: the elevens\' batting and bowling averages (no gain beyond ratings), Tests counting half after eight years. On 2009-2016 it fails rule 4: sides batting first won more '
           '(45.6% of late states against 39.4% forecast) than earlier Tests gave any reason to expect.']

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from every_ball import BOWLERS, root  # noqa: E402
from venues import CITY_COUNTRY  # noqa: E402

OUT = HERE.parent / '.refresh' / 'long'
BUILD, FINAL = range(2009, 2017), range(2017, 2027)
DAY = 90
LEFT = {0: (1, 2), 1: (1, 1), 2: (0, 1), 3: (0, 0)}          # innings still to come after this one: own, the other side's


# ---------------------------------------------------------------- what happened
def results():
    """Every Test since 1877 in order: date, sides, winner ('' for a draw), country."""
    h = json.load(open(HERE.parent / 'data/tests/hist_tests_box.json', encoding='utf-8'))
    m = pd.DataFrame(h['matches'], columns=h['match_cols'])
    for t in ('t1', 't2'):
        m[t] = m[t].map(lambda i: h['teams'][i])
    m['winner'] = [next((t for t in (a, b) if str(r).startswith(t + ' won')), '') for a, b, r in zip(m.t1, m.t2, m.result)]
    m['tie'] = m.result.astype(str).str.contains('tie', case=False)
    return m


def states():
    """One row per over: the position before the next ball. An innings that has just ended shows as the next one, 0 for 0.
    The end of the match itself is left out."""
    d = pd.read_parquet(root() / 'every_ball/TEST.parquet', columns='mid date venue inn bat bowl over legal runs extras byes out winner kind bowler_id striker_id'.split())
    d['tot'] = d.runs + d.extras
    d['wkt'] = d.out.fillna('').ne('')
    o = d.groupby(['mid', 'inn', 'over'], sort=False).agg(date=('date', 'first'), venue=('venue', 'first'), bat=('bat', 'first'), bowl=('bowl', 'first'), winner=('winner', 'first'),
                                                         r=('tot', 'sum'), k=('wkt', 'sum'), balls=('legal', 'size')).reset_index()
    o = o.sort_values(['date', 'mid', 'inn', 'over'], kind='stable').reset_index(drop=True)
    o['t'] = o.groupby('mid').cumcount()                      # overs bowled before this one
    g = o.groupby(['mid', 'inn'])
    o['wkts'], o['score'] = g.k.cumsum() - o.k, g.r.cumsum() - o.r
    o['first'] = o.groupby('mid').bat.transform('first')
    home = o.bat == o['first']
    before = o.r.where(home, 0).groupby(o.mid).cumsum() - o.r.where(home, 0), o.r.where(~home, 0).groupby(o.mid).cumsum() - o.r.where(~home, 0)
    o['lead'] = np.where(home, before[0] - before[1], before[1] - before[0])
    o['side'] = (~home).astype(int)                           # 0: the side that batted first is batting
    last = o.groupby('mid').inn.transform('max')
    o['last'] = g.cumcount(ascending=False) == 0              # the innings ends with this over
    o['over_match'] = (o.inn == last) & o['last']
    o['n'] = o.groupby('mid').t.transform('max') + 1          # overs in the match
    o['end'] = np.where(o.winner.fillna('') == '', 1, np.where(o.winner == o['first'], 0, 2))      # 0 first side won, 1 drawn, 2 second side won
    prev = o[o.over == o.groupby(['mid', 'inn']).over.transform('min')].set_index(['mid', 'inn']).bat
    o['follow'] = [i == 2 and prev.get((m, 1)) == b for m, i, b in zip(o.mid, o.inn, o.bat)]
    return o


def matches(o):
    """One row per Test on file, joined to every result before it: Elo as it stood that morning, home side and country."""
    m = o.groupby('mid', sort=False).agg(date=('date', 'first'), first=('first', 'first'), other=('bowl', 'first'), venue=('venue', 'first'), end=('end', 'first'), n=('n', 'first'), winner=('winner', 'first')).reset_index()
    h = results()
    h['country'] = [{'UAE': 'United Arab Emirates'}.get(c, c) for c in (c or CITY_COUNTRY.get(str(x).split(',')[0]) or next((l for v, l in CITY_COUNTRY.items() if v in str(g)), '') for c, x, g in zip(h.country, h.city, h.ground))]
    key = {(d, frozenset((a, b))): (c, t) for d, a, b, c, t in zip(h.date, h.t1, h.t2, h.country, h.tie)}
    got = [key.get((d, frozenset((a, b)))) for d, a, b in zip(m.date, m['first'], m.other)]
    m['country'], m['tie'] = [g and g[0] for g in got], [bool(g and g[1]) for g in got]
    seen = m[m.country != ''].drop_duplicates('venue', keep='last').set_index('venue').country
    m['country'] = [c or seen.get(v, '') for c, v in zip(m.country, m.venue)]
    m = m[(m.date != '2006-08-17') | (m['first'] == 'Bangladesh') | (m.venue != 'The Oval')]                # Pakistan forfeited it
    E = elo(h)
    m['elo'] = [E[d, a] - E[d, b] for d, a, b in zip(m.date, m['first'], m.other)]
    m['home'] = [(a == c) * 1 - (b == c) * 1 for a, b, c in zip(m['first'], m.other, m.country)]
    return m.reset_index(drop=True)


def elo(h, k=30, home=80):          # picked on 1985-2016
    """Each side's rating on the morning of each Test, from results before that day."""
    now, out = {}, {}
    for d, g in h.groupby('date', sort=True):
        for a, b in zip(g.t1, g.t2):
            out[d, a], out[d, b] = now.get(a, 0.), now.get(b, 0.)
        for a, b, w, c in zip(g.t1, g.t2, g.winner, g.country):
            x = 1 / (1 + 10 ** (-(out[d, a] - out[d, b] + home * ((a == c) * 1 - (b == c) * 1)) / 400))
            gain = k * ((.5 if not w else float(w == a)) - x)
            now[a], now[b] = out[d, a] + gain, out[d, b] - gain
    return out


def people(o, m, every=False):
    """Adds, for each state (every: gives, for each ball instead): `left`, the summed batting averages of the men not yet out; `set`, how settled the two at the crease are; and for
    each match how strong the two elevens' batting and bowling are. Averages are from Tests on file before this one, pulled towards 25
    by ten dismissals (batting) and towards 33 by thirty wickets (bowling)."""
    import zipfile
    d = pd.read_parquet(root() / 'every_ball/TEST.parquet', columns='mid date inn over ball bat striker_id non_id bowler_id runs byes extras kind out'.split())
    d = d[d.mid.isin(m.mid)].sort_values(['date', 'mid', 'inn', 'over', 'ball'], kind='stable')
    elevens, name = {}, {}
    with zipfile.ZipFile(root() / 'tests_json.zip') as z:
        for x in m.mid:
            i = json.loads(z.read(f'{x}.json'))['info']
            who = i['registry']['people']
            elevens[x] = {t: [who[p] for p in ps] for t, ps in i['players'].items()}
            name[x] = who
    runs, outs, conc, wkts, balls = ({} for _ in range(5))
    add = lambda a, k, v: a.__setitem__(k, a.get(k, 0) + v)
    bat = lambda p: (runs.get(p, 0) + 250) / (outs.get(p, 0) + 10)
    rows, sides = [], {}
    for x, g in d.groupby('mid', sort=False):
        av = {t: {p: bat(p) for p in ps} for t, ps in elevens[x].items()}
        for t, ps in elevens[x].items():
            use = sorted((-balls.get(p, 0) for p in ps))[:5]
            top = [p for p in ps if -balls.get(p, 0) in use][:5]
            n = sum(balls.get(p, 0) for p in top) or 1
            sides[x, t] = sum(av[t].values()), sum(balls.get(p, 0) / n * (conc.get(p, 0) + 990) / (wkts.get(p, 0) + 30) for p in top) or 33.
        for (_, ), h in g.groupby(['inn'], sort=False):
            t = h.bat.iloc[0]
            alive, faced = dict(av[t]), {}
            for (inn, ov), q in h.groupby(['inn', 'over'], sort=False):
                for i, (s, b, k, w) in enumerate(zip(q.striker_id, q.non_id, q.kind, q.out)):
                    if every or not i:
                        rows.append((x, inn, ov, i, sum(alive.values()), min(faced.get(s, 0), 40) + min(faced.get(b, 0), 40)))
                    faced[s] = faced.get(s, 0) + 1
                    if k:
                        alive.pop(name[x].get(w, w), None)
        for s, b, r, e, k, w in zip(g.striker_id, g.bowler_id, g.runs, g.extras - g.byes, g.kind, g.out):
            add(runs, s, r); add(conc, b, r + e); add(balls, b, 1)
            if k:
                add(outs, name[x].get(w, w), 1)
                if k in BOWLERS:
                    add(wkts, b, 1)
    r = pd.DataFrame(rows, columns=['mid', 'inn', 'over', 'n', 'left', 'set'])
    if every:
        return r
    o = o.merge(r.drop(columns='n'), on=['mid', 'inn', 'over'], how='left')
    m['bat'], m['bowl'] = [np.log(sides[x, a][0] / sides[x, b][0]) for x, a, b in zip(m.mid, m['first'], m.other)], [np.log(sides[x, b][1] / sides[x, a][1]) for x, a, b in zip(m.mid, m['first'], m.other)]
    return o, m


# ---------------------------------------------------------------- the rivals
def bands(o, lead, wickets, day):
    x = o['lead'].to_numpy()
    return pd.DataFrame(dict(inn=o.inn.to_numpy(), day=np.minimum(o.t.to_numpy() // day, 5 * DAY // day - 1), lead=np.floor(np.clip(x, -500, 600) / lead).astype(int), w=o.wkts.to_numpy() // wickets))


def lookup(past, now, chain, k=3., lead=75, wickets=3, day=DAY, half=99.):
    """Shares of (win, draw, defeat) for the side batting in each cell, every Test counting once, leaning on the coarser cell with k Tests' weight.
    chain: the cells from coarse to fine. half: years for a Test to count half. Returned as first side, draw, second side."""
    a, b = bands(past, lead, wickets, day), bands(now, lead, wickets, day)
    y = np.where(past.end == 1, 1, np.where((past.end == 0) == (past.side == 0), 0, 2))
    age = int(now.date.iloc[0][:4]) - past.date.str[:4].astype(int).to_numpy()
    wt = .5 ** (age / half)
    x = wt / past.groupby('mid').t.transform('size').to_numpy()
    P = np.tile(np.bincount(y, x, 3) / x.sum(), (len(now), 1))
    for cols in chain:
        g = a.groupby(cols)
        ka = g.ngroup().to_numpy()
        code = a.assign(c=ka).drop_duplicates('c').set_index(cols).c
        kb = b.join(code, on=cols).c.to_numpy()
        share = wt / a.assign(mid=past.mid.to_numpy()).groupby(['mid'] + cols).lead.transform('size').to_numpy()      # a Test counts once in every cell it passes through
        N = np.stack([np.bincount(ka, share * (y == j), ka.max() + 1) for j in range(3)], 1)
        hit = ~np.isnan(kb)
        n = N[kb[hit].astype(int)]
        P[hit] = (n + k * P[hit]) / (n.sum(1, keepdims=True) + k)
    second = now.side.to_numpy() == 1
    P[second] = P[second][:, ::-1]
    return P


FINE = [['inn'], ['inn', 'day'], ['inn', 'day', 'lead'], ['inn', 'day', 'lead', 'w']]


def ratings(past, now, wt=1.):
    """Odds before a ball is bowled from the two sides' ratings: a multinomial regression on the Tests before them."""
    from scipy.optimize import minimize
    x, y = past.edge.to_numpy(), past.end.to_numpy()
    def odds(t, x):
        z = np.stack([t[0] + t[1] * x, np.zeros(len(x)), t[2] + t[3] * x], 1)
        z = np.exp(z - z.max(1, keepdims=True))
        return z / z.sum(1, keepdims=True)
    t = minimize(lambda t: -(wt * np.log(odds(t, x)[np.arange(len(y)), y])).sum() + .5 * (t[1] ** 2 + t[3] ** 2), [.5, .2, .4, -.2]).x
    return odds(t, now.edge.to_numpy())


# ---------------------------------------------------------------- the marks
def loss(P, y):
    return -np.log(np.clip(P[np.arange(len(y)), y], 1e-3, 1))


def per_match(o, l, keep=None):
    k = np.ones(len(o), bool) if keep is None else keep
    return pd.Series(l[k]).groupby(o.mid.to_numpy()[k]).mean()


def span(x, level=95, n=2000, seed=1):
    """Mean of one number per match, and its range from drawing matches again."""
    x, r = np.asarray(x), np.random.default_rng(seed)
    b = x[r.integers(0, len(x), (n, len(x)))].mean(1)
    return float(x.mean()), *[float(v) for v in np.percentile(b, [50 - level / 2, 50 + level / 2])]


def slope(p, y, mids, level=99, n=1000, seed=1):
    """Calibration of one outcome: the logistic slope of what happened on the log odds given (1 is right), and the share that happened less the mean
    chance given, in points, each with its range from drawing matches again."""
    x, r = np.log(p.clip(.002, .998) / (1 - p.clip(.002, .998))), np.random.default_rng(seed)
    code, u = pd.factorize(mids)
    def fit(w):
        a, b = 0., 1.
        for _ in range(15):
            q = 1 / (1 + np.exp(-(a + b * x)))
            v = w * q * (1 - q) + 1e-9
            H = np.array([[v.sum(), (v * x).sum()], [(v * x).sum(), (v * x * x).sum()]]) + 1e-6 * np.eye(2)
            s = np.clip(np.linalg.solve(H, [np.sum(w * (y - q)), np.sum(w * (y - q) * x)]), -1, 1)
            a, b = a + s[0], b + s[1]
        return b, 100 * np.sum(w * (y - p)) / w.sum()
    ws = r.multinomial(len(u), np.ones(len(u)) / len(u), n)
    B = np.array([fit(w[code].astype(float)) for w in ws])
    lo, hi = np.percentile(B, [50 - level / 2, 50 + level / 2], axis=0)
    b, g = fit(np.ones(len(x)))
    return dict(slope=[round(float(v), 3) for v in (b, lo[0], hi[0])], gap=[round(float(v), 2) for v in (g, lo[1], hi[1])], n=len(u), said=round(100 * float(p.mean()), 1), was=round(100 * float(y.mean()), 1))


def judge(s, R):
    """Everything the rules ask of the odds in R['model'], against the rivals beside them."""
    y, t = s.end.to_numpy(), s.t.to_numpy()
    mark = {k: loss(P, y) for k, P in R.items()}
    only = {k: -np.log(np.where(y == 1, P[:, 1], 1 - P[:, 1]).clip(1e-3)) for k, P in R.items()}
    out = dict(matches=int(s.mid.nunique()), draws=int(s[s.end == 1].mid.nunique()), loss={k: round(float(per_match(s, v).mean()), 4) for k, v in mark.items()}, draw_loss={k: round(float(per_match(s, v).mean()), 4) for k, v in only.items()})
    lead = lambda M, k, i=None: [round(v, 4) for v in span(per_match(s, M[k] - M['model'], i))]
    out['ahead'] = {k: lead(mark, k) for k in R if k != 'model'}
    out['ahead_part'] = {n: lead(mark, 'lookup', i) for n, i in (('early', t < 180), ('late', t >= 180))}
    out['draws'] = lead(only, 'lookup')
    out['draws_part'] = {n: lead(only, 'lookup', i) for n, i in (('early', t < 180), ('late', t >= 180))}
    out['days'] = {k: [round(float(per_match(s, v, t // DAY == d).mean()), 4) for d in range(5)] for k, v in mark.items()}
    out['parts'] = {k: [round(float(per_match(s, v, i).mean()), 4) for i in (t < 180, t >= 180)] for k, v in mark.items()}
    out['calibration'] = {}
    for part, at in (('early', (45, 135)), ('late', (225, 315, 405))):
        i = np.isin(t, at)
        for j, n in enumerate(('first', 'draw', 'second')):
            out['calibration'][f'{n} {part}'] = slope(R['model'][i, j], (y[i] == j) * 1., s.mid.to_numpy()[i])
    c = out['calibration'].values()
    out['rules'] = {'1 beats lookup, frequency and ratings': all(v[1] > 0 for v in out['ahead'].values()),
                    '2 ahead of lookup early and late': all(v[0] > 0 for v in out['ahead_part'].values()),
                    '3 draws alone': out['draws'][1] > 0 and all(v[0] > 0 for v in out['draws_part'].values()),
                    '4 calibration': all(x['slope'][1] <= 1 <= x['slope'][2] and x['gap'][1] <= 0 <= x['gap'][2] and abs(x['gap'][0]) <= 5 for x in c)}
    out['passed'] = all(out['rules'].values())
    return out


settled = {}                                                  # the correction used for each year


def forecast(o, m, years, first=2005):
    """Odds for every state of the years asked, each year from earlier ones, with the three rivals beside them."""
    import long_model as Q
    when, back = m.date.str[:4].astype(int), o.date.str[:4].astype(int)
    raw = pd.concat([raw_year(o, m, y) for y in range(first, max(years) + 1)], ignore_index=True)
    ry = raw.date.str[:4].astype(int)
    S, R, t = [], {k: [] for k in ('model', 'lookup', 'frequency', 'ratings')}, None
    for y in years:
        s = raw[ry == y]
        t = Q.learn(raw[ry < y], y, t)
        past, a, b = o[back < y], m[when < y], m[when == y]
        R['model'].append(Q.odds(t, Q.ready(s)))
        R['lookup'].append(lookup(past, s, FINE, 3., 75, 3, DAY, 8.))
        R['frequency'].append(lookup(past, s, FINE[:2], 1.5, day=45, half=4.))
        r = pd.DataFrame(ratings(a, b, .5 ** ((y - when[when < y].to_numpy()) / 4.)), index=b.mid)
        R['ratings'].append(r.loc[s.mid].to_numpy())
        S.append(s)
        settled[y] = t.tolist()
        print(y, dict(zip(Q.NAMES, t.round(2).tolist())), flush=True)
    return pd.concat(S, ignore_index=True), {k: np.concatenate(v) for k, v in R.items()}


def raw_year(o, m, y):
    """Steps 1 and 2 for one year, kept on disk: about 20 seconds each."""
    import long_model as Q
    f = OUT / f'raw_{y}.parquet'
    if not f.exists():
        Q.year(o, m, y)[0].to_parquet(f)
    return pd.read_parquet(f)


def read():
    o, m = pd.read_parquet(OUT / 'states.parquet'), pd.read_parquet(OUT / 'matches.parquet')
    m['edge'] = (m.elo + 80 * m.home) / 100
    return o, m


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'states':
        o = states()
        m = matches(o)
        o, m = people(o[o.mid.isin(m.mid)].reset_index(drop=True), m)
        o.to_parquet(OUT / 'states.parquet')
        m.to_parquet(OUT / 'matches.parquet')
        print(len(o), len(m), m.country.isna().sum(), m.tie.sum(), m.end.value_counts().to_dict(), o.follow.groupby(o.mid).any().sum())
    elif sys.argv[1] == 'raw':                                  # a few years at once: raw 2005 2016 0 2 does the even ones
        o, m = read()
        a, b, i, n = map(int, sys.argv[2:])
        for y in range(a, b + 1):
            if y % n == i:
                raw_year(o, m, y)
    elif sys.argv[1] in ('dev', 'final'):
        o, m = read()
        s, R = forecast(o, m, BUILD if sys.argv[1] == 'dev' else FINAL)
        s[['a', 'd', 'b']] = R['model']
        s[['mid', 'inn', 'over', 't', 'end', 'a', 'd', 'b']].to_parquet(OUT / f'{sys.argv[1]}.parquet')
        J = judge(s, R)
        json.dump(J, open(OUT / f'{sys.argv[1]}.json', 'w'), indent=1)
        json.dump(settled, open(OUT / f'{sys.argv[1]}_settled.json', 'w'))
        print(json.dumps(J))
