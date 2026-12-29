"""Unfinished Business: every drawn men's Test since 1877 played to a finish. Who would have won with one more day, or with all the time in the world?

THE RULE, written on 29 December 2026 before any forecast was made.
WHAT CAN BE CHECKED. Nobody knows how a drawn Test would have ended, so no forecast for one can be marked. What can be marked: Tests that DID finish,
stopped at moments like those where draws end, and the winner forecast from there.
  Stops. In a finished Test, every fall of a wicket and every start of an innings.
  Weights. Draws end late, with few wickets down or many, and rarely in the first innings; stops don't. So each stop is weighted until the stops look like
    the ends of draws by innings (four), wickets down (0-2, 3-5, 6-9) and the lead of the side batting (cut at -300, -150, 0 and 150). No stop counts for more
    than ten times the average. How many draws end where no finished Test has a stop is reported.
  Two groups, judged apart. A: Tests known only from their scorecards, up to the ball data (about 2001). B: Tests with ball data.
  Years. Everything is chosen and learnt on ODD years. EVEN years are opened once, when the design is committed. (The long-game model behind group B was
    built and judged on all of 2009-2026 for a different question, so B's even years are not wholly unseen; its reading of a year never uses that year.)
  A tie, and the forfeited Test of 2006, are left out.
WITH UNLIMITED TIME, a group is published if on its even years, with the weights above and ranges from drawing whole Tests again:
  1. the log-loss of the winner is lower than each of these, with the 95% range of the gain above none:
     a. 50-50;  b. whoever leads on first innings (before that is known, whoever is ahead), given the share such sides win in odd years;
     c. strength before the Test: the plain Elo and the Greatest Sides rating, whichever does better there, its odds learnt on odd years.
  2. it is well calibrated: the slope's 95% range takes in 1, and in each fifth of the forecasts what happened has a 99% range that takes in what was said.
WITH ONE MORE DAY (90 overs) there can be a draw again, so it is judged on real Tests, draws too, at the first over where the plain clock expects 90 overs or
fewer to be left, weighted to look like the ends of draws as above. Only group B can be judged: scorecards don't say when anything happened.
  3. its log-loss of win, draw and defeat is lower than the odd years' plain shares and than strength alone, with 95% ranges above none, and the slopes for "a
     result" and for "who wins" take in 1.
What fails is not on the page and is written up in the README. Whatever passes says so: these are the chances from where play stopped, not what would have happened.

CHOICES, all on odd years, before the even ones were opened (29 December 2026).
- With unlimited time both groups use the scorecard model below. On group B's odd years it scored 0.391; the long-game model asked with five days left
  scored 0.468, or 0.436 with its odds put right by a line. That model has little to learn from about endless time. The timeless-Test engine wasn't tried: it plays
  two elevens from the first ball, not from the middle of a Test.
- Both groups teach one scorecard model. Group B alone gave settings that jumped about.
- A small chance of anything at all was added: without it, sides said to have 0.2% won 3% of the time.
- One more day uses the long-game model asked with 90 overs left, put right by two lines (a result or not; who wins) learnt on the odd years, held near no change.
  Those lines carry the usual rain and bad light, since they come from real last days. Without them it gave too few draws: 22% against 32%.
"""
import json
import sys
import zipfile

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

import long_game as L
import long_model as Q

OUT = L.HERE.parent / '.refresh' / 'unfinished'
DEST = L.HERE.parent / 'data' / 'unfinished'
ODDS = ['a', 'd', 'b']
DAY, EVER = 90., 455.                                       # overs of one more day; the most the long-game model can be asked for, about five days
logit = lambda p: np.log(np.clip(p, 1e-4, 1 - 1e-4) / (1 - np.clip(p, 1e-4, 1 - 1e-4)))
expit = lambda x: 1 / (1 + np.exp(-np.clip(x, -500, 500)))


# ---------------------------------------------------------------- the stops
def cards(path):
    """The scorecard set: for each Test its innings (side, runs, wickets, balls) and the score at every wicket."""
    z = zipfile.ZipFile(path)
    get = lambda f, c: pd.read_csv(z.open(f'test_{f}.csv'), usecols=c)
    b = get('Batting_Card', ['Match ID', 'innings', 'team']).groupby(['Match ID', 'innings']).team.first()
    w = get('Bowling_Card', ['Match ID', 'innings', 'balls']).groupby(['Match ID', 'innings']).balls.sum()
    f = get('Fow_Card', ['Match ID', 'innings', 'wicket', 'runs']).dropna().sort_values(['Match ID', 'innings', 'wicket'])
    f = {k: list(zip(g.wicket.astype(int), g.runs.astype(int))) for k, g in f.groupby(['Match ID', 'innings'])}
    m = pd.read_csv(z.open('test_Matches_Data.csv'))
    out = {}
    for r in m.to_dict('records'):
        k, inn, seen = r['Match ID'], [], {}
        for i in range(1, 5):
            if (k, i) not in b.index:
                break
            t = b[k, i]
            seen[t] = seen.get(t, 0) + 1
            n = 1 if t == r['Team1 Name'] else 2
            runs, down = (r[f'Innings{seen[t]} Team{n} {c}'] for c in ('Runs Scored', 'Wickets Fell'))
            inn.append(dict(side=t, runs=int(runs), down=int(down), balls=int(w.get((k, i), 0)), falls=[x for x in f.get((k, i), []) if x[0] <= down and x[1] <= runs]))
        out[r['Match Start Date'], frozenset((r['Team1 Name'], r['Team2 Name']))] = inn
    return out


def stops():
    """One row per stop: every start of an innings and fall of a wicket, and (now=True) where the play ended in a draw."""
    h = L.results()
    h['date'] = h.date.astype(str).str[:10]
    o, m = L.read()
    from every_ball import root
    C = cards(root() / 'historical' / 'archive (2).zip')
    balls = {(d, frozenset((a, b))): k for k, d, a, b in zip(m.mid, m.date, m['first'], m.other)}
    G = dict(list(o.groupby('mid', sort=False)))
    E, S = L.elo(h), sides(h)
    rows, lost = [], []
    for i, x in enumerate(h.itertuples()):
        key = x.date, frozenset((x.t1, x.t2))
        if x.tie or (x.date == '2006-08-17' and x.t1 in ('England', 'Pakistan')):
            continue
        mid = balls.get(key)
        got = []                                             # innings, side batting, its lead, wickets down, runs and wickets so far by each side (by order of batting), over
        if mid:
            g = G[mid]
            first = g['first'].iloc[0]
            new = ((g.wkts != g.wkts.shift()) | (g.inn != g.inn.shift())).to_numpy()
            tot = {s: [0, 0] for s in (0, 1)}
            r, k = g.r.to_numpy(), g.k.to_numpy()
            for j, (inn, side, lead, w) in enumerate(zip(g.inn, g.side, g['lead'], g.wkts)):
                if new[j]:
                    got.append((inn, side, lead, w, *tot[0], *tot[1], j))
                tot[side][0] += r[j]
                tot[side][1] += k[j]
            e = g.iloc[-1]
            end = (e.inn, e.side, e['lead'] + e.r, e.wkts + e.k, *tot[0], *tot[1], len(g))
        elif key in C and C[key]:
            inns = C[key]
            first, tot = inns[0]['side'], {0: [0, 0], 1: [0, 0]}
            for p, v in enumerate(inns):
                s = int(v['side'] != first)
                was = list(tot[s])
                for w, runs in [(0, 0), *v['falls']]:
                    if w < 10 and not (p == len(inns) - 1 and w >= v['down'] and x.winner):
                        tot[s] = [was[0] + runs, was[1] + w]
                        got.append((p, s, tot[s][0] - tot[1 - s][0], w, *tot[0], *tot[1], -1))
                tot[s] = [was[0] + v['runs'], was[1] + v['down']]
            end = (p, s, tot[s][0] - tot[1 - s][0], v['down'], *tot[0], *tot[1], -1)
        else:
            lost.append((x.date, x.t1, x.t2, x.result))
            continue
        other = x.t2 if first == x.t1 else x.t1
        if not x.winner:
            p, s, lead, w, *t, at = end
            if w >= 10 and p < 3:                            # the next man in is the other side's opener
                follow = p == 1 and lead <= -200
                s, p, lead, w = (s, p + 1, lead, 0) if follow else (1 - s, p + 1, -lead, 0)
            got = [(*g, False) for g in got] + [(p, s, lead, min(w, 9), *t, at, True)]
        else:
            got = [(*g, False) for g in got]
        home = (first == x.country) * 1 - (other == x.country) * 1
        elo = (E[x.date, first] - E[x.date, other] + 80 * home) / 100
        for g in got:
            rows.append((i, x.date, mid or '', first, other, x.winner, elo, S[i] if first == x.t1 else -S[i], *g))
    d = pd.DataFrame(rows, columns='test date mid first other winner elo sides inn side lead wkts r0 k0 r1 k1 at now'.split())
    d['year'] = d.date.str[:4].astype(int)
    d['won'] = np.where(d.winner == '', np.nan, (np.where(d.side == 0, d['first'], d.other) == d.winner) * 1.)      # for the side batting
    return d, lost


def sides(h):
    """The Greatest Sides rating before each Test: what it expects of the first-named side, home edge and all."""
    import sides as W
    s = dict(W.SET['TEST'])
    F = W.Games('TEST')
    lev = W.eleven(F, *s.pop('elevens'))[F.on]
    H = F.only()
    mu = W.kalman(H, lev, **s)[0]
    name = [t.split('|')[1] for t in H.teams]
    key = {}
    for d, a, b, v in zip(H.m.date.astype(str).str[:10], H.a, H.b, mu):
        key[d, name[a], name[b]], key[d, name[b], name[a]] = v, -v
    return np.array([key.get((d, a, b), 0.) for d, a, b in zip(h.date, h.t1, h.t2)])


def grid():
    """The long-game model asked at every stop, and at every start of an over, with 90 overs left and with 455, whatever the clock said."""
    d = pd.read_parquet(OUT / 'stops.parquet')
    o, m = L.read()
    import long_page as P
    years, out = m.date.str[:4].astype(int), []
    for y in sorted(years.unique()):
        M, t = P.fitted(o, m, y)
        now = m[years == y].set_index('mid')
        s = o[o.mid.isin(now.index)]
        z = d[d.now & d.mid.isin(now.index)]                 # where the draws ended, as one more row each
        last = s.groupby('mid').tail(1).set_index('mid')
        e = last.loc[z.mid].reset_index()
        same = (e.inn.to_numpy() == z.inn) & ((e.wkts + 0).to_numpy() == z.wkts)
        for c in ('inn', 'side', 'lead', 'wkts'):
            e[c] = z[c].to_numpy()
        for c in ('left', 'set'):                            # after a wicket or a new innings, the usual men
            e[c] = np.where(same, e[c], e.wkts.map(M.usual[c]))
        e['left'], e['set'], e['t'] = e['left'].astype(float), e['set'].astype(float), e.n
        e[['r', 'k', 'score']] = 0
        s = pd.concat([s.astype({'left': float, 'set': float}), e], ignore_index=True).sort_values(['date', 'mid', 't'], kind='stable').reset_index(drop=True)
        T = M.clock.left(s.mid.map(now.country).to_numpy(), s.t.to_numpy())
        for k, v in M.so_far(s, T.mean(1)).items():
            s[k] = v
        s['plain'] = T.mean(1)
        low = s.groupby('mid').plain.transform(lambda v: (v <= DAY) & ((v <= DAY).cumsum() == 1))
        new = (s.wkts != s.groupby('mid').wkts.shift()) | (s.inn != s.groupby('mid').inn.shift())
        s['day'], s['stop'], s['now'] = low.astype(bool), new & (s.t < s.n), s.t == s.n
        for k in ('edge', 'country', 'venue'):
            s[k] = s.mid.map(now[k]).to_numpy()
        s['ground_rpw'], s['ground_speed'] = M.ground(now, s.mid)
        s['unit'] = M.edge
        s = s[s.day | s.stop | s.now].reset_index(drop=True)
        more = M.shift(s)
        V = {}
        for a, x in enumerate(Q.SCALE):
            B = Q.backwards(M, x)
            for k in (DAY, EVER):
                V[k, a] = Q.ask(B, s, np.full((len(s), 1), k), more)
            del B
        for k, c in ((DAY, 'day'), (EVER, 'ever')):
            for a in range(3):
                for b in range(3):
                    s[f'w{a}{b}'], s[f'd{a}{b}'] = V[k, a][:, b].T
            s['rest'] = k
            s[[f'{c}_{i}' for i in ODDS]] = Q.odds(t, Q.ready(s))
        out.append(s['mid date inn side lead wkts t n end edge plain day stop now left set'.split() + [f'{c}_{i}' for c in ('day', 'ever') for i in ODDS]])
        print(y, len(s), flush=True)
    pd.concat(out, ignore_index=True).to_parquet(OUT / 'grid.parquet')

# ---------------------------------------------------------------- the scorecard model: no clock at all
WAYS = 256                                                  # ways each stop is played on
START = dict(pull=np.log(20.), pitch=np.log(.35), edge=.18, form=.5, doubt=np.log(.4), spread=np.log(1.))


def noise(n=WAYS, seed=3):
    from scipy.stats import qmc
    return norm.ppf(qmc.Sobol(6, seed=seed).random(n)).T    # pitch, the gap between the sides, and up to four spells of batting


def par(d):
    """For each Test, runs a wicket in the twenty years before it, recent Tests counting more; the first Tests borrow from 1877-1889. By the four innings too."""
    last = d.groupby('test').tail(1)
    runs, outs, y = (last.r0 + last.r1).to_numpy(float), (last.k0 + last.k1).to_numpy(float), last.date.str[:4].astype(float).to_numpy()
    out = []
    for v in y:
        w = np.where(y < v, .5 ** ((v - y) / 5), 0) if v >= 1890 else (y < 1890) * 1.
        out.append((w @ runs) / (w @ outs))
    return pd.Series(out, last.test.to_numpy())


def shape(d):
    """Learnt from the stops of the Tests given: runs from one wicket to the next against the usual of the time, by wickets down and by innings."""
    n = d.groupby('test')[['r0', 'k0', 'r1', 'k1']].shift(-1)
    mine = d.side == 0
    s = d.assign(add=np.where(mine, n.r0 - d.r0, n.r1 - d.r1), fell=np.where(mine, n.k0 - d.k0, n.k1 - d.k1))[n.r0.notna()]      # a declared innings leaves runs and no wicket
    wk = np.array([s['add'][s.wkts == k].sum() / s.fell[s.wkts == k].sum() / np.average(s.usual[s.wkts == k], weights=s.fell[s.wkts == k] + 1e-9) for k in range(10)])
    full = s.fell * wk[s.wkts.to_numpy()] * s.usual
    return wk, np.array([s['add'][s.inn == p].sum() / full[s.inn == p].sum() for p in range(4)])


def play(v, d, wk, inns, Z):
    """Share of the ways in which the side batting wins, played on until it is settled."""
    k = np.exp(v['pull'])
    got = (d.r0 + d.r1).to_numpy(float)
    out = (d.k0 + d.k1).to_numpy(float)
    mid = np.log((got + k * d.usual) / ((out + k) * d.usual)).to_numpy()
    mine = np.where(d.side == 0, d.r0, d.r1), np.where(d.side == 0, d.k0, d.k1)
    his = np.where(d.side == 0, d.r1, d.r0), np.where(d.side == 0, d.k1, d.k0)
    form = np.log((mine[0] + 10 * d.usual) / (mine[1] + 10) / ((his[0] + 10 * d.usual) / (his[1] + 10))).to_numpy()
    gap = v['edge'] * d.edge.to_numpy() + v['form'] * form
    pitch = mid[:, None] + np.exp(v['pitch']) * np.sqrt(k / (k + out))[:, None] * Z[0]
    gap = gap[:, None] + np.exp(v['doubt']) * Z[1]
    u, inn, w = d.usual.to_numpy(), d.inn.to_numpy(), d.wkts.to_numpy()
    left, sq = np.r_[np.cumsum(wk[::-1])[::-1], 0], np.r_[np.cumsum(wk[::-1] ** 2)[::-1], 0]
    a = np.exp(v['spread'])                                  # above 1: stands vary more than the simplest chance would have it

    def spell(on, from_, p, side, z):
        """Runs in the rest of an innings, from so many wickets down."""
        m, s = left[from_], sq[from_] * a
        q = np.maximum(m * m / np.maximum(s, 1e-9), .05)     # the shape of the total
        x = np.maximum(1 - 1 / (9 * q[:, None]) + z / (3 * np.sqrt(q[:, None])), 0) ** 3
        return on[:, None] * (m * inns[p] * u)[:, None] * np.exp(pitch + side * gap / 2) * x
    zero = np.zeros(len(d), int)
    lead = d['lead'].to_numpy()[:, None] + spell(np.ones(len(d)), w, inn, 1, Z[2])
    lead = lead - spell((inn <= 2) * 1., zero, np.minimum(inn + 1, 3), -1, Z[3])      # the other side's next
    lead = lead + spell((inn <= 1) * 1., zero, np.minimum(inn + 2, 3), 1, Z[4])        # his second
    lead = lead - spell((inn == 0) * 1., zero, np.full(len(d), 3), -1, Z[5])
    return expit(lead / 3.).mean(1)                          # a run or two either way is nobody's


KEYS = list(START)


def learn(d, w, wk, inns):
    """The six numbers and the two of the last correction, from the stops of finished Tests, weights w."""
    Z, y, x0 = noise(), d.won.to_numpy(), np.array([START[k] for k in KEYS])
    loose = np.array([.6, .4, .06, .4, .4, .3])

    def f(x):
        p = play(dict(zip(KEYS, x)), d, wk, inns, Z).clip(1e-3, 1 - 1e-3)
        return -(w * (y * np.log(p) + (1 - y) * np.log(1 - p))).sum() + .5 * (((x - x0) / loose) ** 2).sum()
    x = minimize(f, x0, method='L-BFGS-B', options=dict(maxiter=15, eps=1e-3)).x
    p = play(dict(zip(KEYS, x)), d, wk, inns, Z)
    return dict(zip(KEYS, x)), wk, inns, settle(logit(p), y, w)


def bend(b, x):
    """A line through the log odds, and a small chance of anything at all: last pairs do things no sum expects."""
    e = np.exp(b[2])
    return e + (1 - 2 * e) * expit(b[0] + b[1] * x)


def settle(x, y, w):
    def f(b):
        p = bend(b, x)
        return -(w * (y * np.log(p) + (1 - y) * np.log(1 - p))).sum() + .5 * (b[0] ** 2 + (b[1] - 1) ** 2) / .2 ** 2 + .5 * (b[2] - np.log(.006)) ** 2 / .5 ** 2
    return minimize(f, [0., 1., np.log(.006)], method='BFGS').x


def straighten(x, y, w):
    """A line through the log odds."""
    f = lambda b: -(w * (y * np.log(expit(b[0] + b[1] * x).clip(1e-9)) + (1 - y) * np.log(expit(-b[0] - b[1] * x).clip(1e-9)))).sum() + .5 * (b[0] ** 2 + (b[1] - 1) ** 2) / .5 ** 2
    return minimize(f, [0., 1.], method='BFGS').x


def say(fit, d):
    v, wk, inns, b = fit
    return bend(b, logit(play(v, d, wk, inns, noise())))


# ---------------------------------------------------------------- weights, rivals, marks
def cell(d):
    return d.inn.to_numpy() * 100 + np.digitize(d.wkts, [3, 6]) * 10 + np.digitize(d['lead'], [-300, -150, 0, 150])


def like(d, ends):
    """Weights that make stops look like the ends of draws, averaging 1; and the share of draws that end where there is no stop."""
    a, n = np.unique(cell(ends), return_counts=True)
    b, k = np.unique(cell(d), return_counts=True)
    r = {c: x / len(ends) for c, x in zip(a, n)}
    q = {c: x / len(d) for c, x in zip(b, k)}
    w = np.array([r.get(c, 0) / q[c] for c in cell(d)])
    return np.minimum(w, 10), 1 - sum(v for c, v in r.items() if c in q)


def read():
    d = pd.read_parquet(OUT / 'stops.parquet')
    d['usual'] = d.test.map(par(d))
    d['edge'] = np.where(d.side == 0, d.elo, -d.elo)
    d['rating'] = np.where(d.side == 0, d.sides, -d.sides)
    g = d.groupby('test')
    one = d.inn.ge(2).to_numpy()
    r2 = d[d.inn >= 2].groupby('test').head(1)               # the lead on first innings, seen by the side batting at the time
    lead = pd.Series(np.where(r2.side == 0, r2['lead'], -r2['lead']), r2.test)
    x = d.test.map(lead).to_numpy()
    d['ahead'] = np.where(one, np.where(d.side == 0, x, -x), d['lead'])
    d['known'] = one
    return d


def rivals(b, bw, d):
    """What each simple rule says at stops d, its shares learnt at stops b."""
    y = b.won.to_numpy()
    out = {'50-50': np.full(len(d), .5)}
    lead = np.zeros(len(d))
    for k in (False, True):
        i, j = (b.known == k).to_numpy(), (d.known == k).to_numpy()
        s = np.sign(b.ahead[i]).to_numpy()
        won = np.where(s > 0, y[i], 1 - y[i])[s != 0]
        p = (np.sum(bw[i][s != 0] * won) + 1) / (bw[i][s != 0].sum() + 2)
        t = np.sign(d.ahead[j]).to_numpy()
        lead[j] = np.where(t > 0, p, np.where(t < 0, 1 - p, .5))
    out['leader'] = lead
    for n, c in (('elo', 'edge'), ('sides', 'rating')):
        u = b[c].std()
        v = straighten(b[c].to_numpy() / u, y, bw)
        out[n] = expit(v[0] + v[1] * d[c].to_numpy() / u)
    return out


def drawn(test, w, f, n=1000, seed=1, level=95):
    """f(weights) and its range from drawing whole Tests again."""
    code, u = pd.factorize(test)
    r = np.random.default_rng(seed)
    B = np.array([f(w * k[code]) for k in r.multinomial(len(u), np.ones(len(u)) / len(u), n)])
    return [float(f(w)), *[float(x) for x in np.percentile(B, [50 - level / 2, 50 + level / 2])]]


def tilt(x, y, w):
    a, b = 0., 1.
    for _ in range(12):
        q = expit(a + b * x)
        v = w * q * (1 - q) + 1e-9
        H = np.array([[v.sum(), (v * x).sum()], [(v * x).sum(), (v * x * x).sum()]])
        s = np.clip(np.linalg.solve(H, [np.sum(w * (y - q)), np.sum(w * (y - q) * x)]), -1, 1)
        a, b = a + s[0], b + s[1]
    return b


def mark(d, w, p, R):
    y, t = d.won.to_numpy(), d.test.to_numpy()
    ll = lambda q: -np.log(np.where(y == 1, q, 1 - q).clip(1e-4))
    out = dict(stops=len(d), tests=int(d.test.nunique()), loss=round(float(np.average(ll(p), weights=w)), 4), rivals={k: round(float(np.average(ll(q), weights=w)), 4) for k, q in R.items()})
    out['ahead'] = {k: [round(v, 4) for v in drawn(t, w, lambda z, g=ll(q) - ll(p): np.average(g, weights=z))] for k, q in R.items()}
    out['slope'] = [round(v, 3) for v in drawn(t, w, lambda z: tilt(logit(p), y, z), 400)]
    out['fifths'] = []
    r = np.argsort(p, kind='stable')
    place = np.empty(len(p))
    place[r] = (np.cumsum(w[r]) - w[r] / 2) / w.sum()
    for a in range(5):
        i = np.minimum((place * 5).astype(int), 4) == a
        if i.sum() and w[i].sum() > 0:
            c = drawn(t[i], w[i], lambda z: np.average(y[i], weights=z) if z.sum() else .5, level=99)
            out['fifths'].append(dict(tests=int(pd.unique(t[i]).size), said=round(100 * float(np.average(p[i], weights=w[i])), 1), was=[round(100 * v, 1) for v in c]))
    out['right'] = round(100 * float(np.average((p > .5) == (y == 1), weights=w)), 1)
    s = 'elo' if out['rivals']['elo'] <= out['rivals']['sides'] else 'sides'
    out['strength'] = s
    out['rules'] = {'1 beats all three': all(out['ahead'][k][1] > 0 for k in ('50-50', 'leader', s)), '2 calibrated': out['slope'][1] <= 1 <= out['slope'][2] and all(f['was'][1] <= f['said'] <= f['was'][2] for f in out['fifths'])}
    return out



def group(d, g):
    return d[(d.mid == '') if g == 'A' else (d.mid != '')]


def fitted(d, on):
    """The scorecard model from the finished Tests of the years `on`, each group's stops weighted to look like its own draws of those years."""
    e = d[on(d.year)]
    B, W = [], []
    for g in 'AB':
        x = group(e, g)
        b = x[x.won.notna()]
        w = like(b, x[x.now])[0]
        B.append(b)
        W.append(w / w.sum() * b.test.nunique())             # a Test's stops are about one piece of news
    b, w = pd.concat(B), np.concatenate(W)
    wk, inns = shape(b)
    i = (w > 0) & (np.arange(len(b)) % 2 == 0)
    return learn(b[i], 2 * w[i], wk, inns)


def answers(d, say_, on, at):
    """For each group: its finished stops in the years `at`, their weights, the odds and the rivals, all learnt in the years `on`."""
    out = {}
    for g in 'AB':
        e = group(d, g)
        b, x = e[on(e.year) & e.won.notna()], e[at(e.year) & e.won.notna()]
        ends = e[e.now & on(e.year)]
        bw, (xw, miss) = like(b, ends)[0], like(x, e[e.now & at(e.year)])
        out[g] = x, xw, say_(x), rivals(b, bw, x), miss
    return out


def practice():
    """Odd years only: each half of them forecast from the other half."""
    d, got = read(), {'A': [], 'B': []}
    for h in (1, 3):
        on, at = (lambda y: (y % 2 == 1) & (y % 4 != h)), (lambda y: y % 4 == h)
        fit = fitted(d, on)
        print({k: round(float(v), 2) for k, v in fit[0].items()}, fit[1].round(2), fit[2].round(2), fit[3].round(2), flush=True)
        for g, v in answers(d, lambda x: say(fit, x), on, at).items():
            got[g].append(v)
    keep = []
    for g, v in got.items():
        x, w, p = pd.concat([a[0] for a in v]), np.concatenate([a[1] for a in v]), np.concatenate([a[2] for a in v])
        print(g, json.dumps(mark(x, w, p, {k: np.concatenate([a[3][k] for a in v]) for k in v[0][3]})))
        keep.append(x.assign(w=w, p=p))
    pd.concat(keep).to_parquet(OUT / 'practice.parquet')


# ---------------------------------------------------------------- one more day
def mend(b, P, edge):
    d, w = expit(b[0] + b[1] * logit(P[:, 1])), expit(b[2] + b[3] * logit(P[:, 0] / (P[:, 0] + P[:, 2])) + b[4] * edge)
    X = np.stack([(1 - d) * w, d, (1 - d) * (1 - w)], 1).clip(.005)
    return X / X.sum(1, keepdims=True)


def last_days():
    g = pd.read_parquet(OUT / 'grid.parquet')
    g['year'] = g.date.str[:4].astype(int)
    return g[g.day].reset_index(drop=True), g[g.now].reset_index(drop=True)


DAYS = ['day_a', 'day_d', 'day_b']


def learn_day(s, ends):
    w, y, P, r = like(s, ends)[0], s.end.to_numpy(), s[DAYS].to_numpy(), np.arange(len(s))
    w = w / w.mean()
    f = lambda b: -(w * np.log(mend(b, P, s.edge.to_numpy())[r, y])).sum() + .5 * ((b - [0, 1, 0, 1, 0]) ** 2).sum() / .4 ** 2
    return minimize(f, [0., 1, 0, 1, 0], method='BFGS').x


def mark_day(b, bw, s, w, P):
    y, t, r = s.end.to_numpy(), s.mid.to_numpy(), np.arange(len(s))
    base = np.bincount(b.end, weights=bw, minlength=3) / bw.sum()
    i = (b.end != 1).to_numpy()
    v = straighten(b.edge.to_numpy()[i], (b.end[i] == 0).to_numpy() * 1., bw[i])
    q = expit(v[0] + v[1] * s.edge.to_numpy())
    R = {'shares': np.tile(base, (len(s), 1)), 'elo': np.stack([(1 - base[1]) * q, np.full(len(s), base[1]), (1 - base[1]) * (1 - q)], 1)}
    ll = lambda X: -np.log(X[r, y].clip(1e-4))
    i = y != 1
    out = dict(tests=len(s), loss=round(float(np.average(ll(P), weights=w)), 4), rivals={k: round(float(np.average(ll(X), weights=w)), 4) for k, X in R.items()},
               ahead={k: [round(x, 4) for x in drawn(t, w, lambda z, g=ll(X) - ll(P): np.average(g, weights=z))] for k, X in R.items()},
               result=[round(x, 3) for x in drawn(t, w, lambda z: tilt(logit(1 - P[:, 1]), i * 1., z), 400)],
               who=[round(x, 3) for x in drawn(t[i], w[i], lambda z: tilt(logit((P[:, 0] / (P[:, 0] + P[:, 2]))[i]), (y[i] == 0) * 1., z), 400)],
               said=[round(100 * float(v), 1) for v in np.average(P, axis=0, weights=w)], was=[round(100 * float(v), 1) for v in np.bincount(y, weights=w, minlength=3) / w.sum()])
    out['rules'] = {'3 beats both and calibrated': all(v[1] > 0 for v in out['ahead'].values()) and all(out[k][1] <= 1 <= out[k][2] for k in ('result', 'who'))}
    return out


def final():
    """Even years, once, from odd ones."""
    f = OUT / 'final.json'
    assert not f.exists(), 'the even years have been opened'
    d, odd, even = read(), (lambda y: y % 2 == 1), (lambda y: y % 2 == 0)
    fit = fitted(d, odd)
    out = {}
    for g, (x, w, p, R, miss) in answers(d, lambda x: say(fit, x), odd, even).items():
        out[g] = dict(mark(x, w, p, R), years=[int(x.year.min()), int(x.year.max())], draws_unlike=round(100 * miss, 1))
    s, e = last_days()
    b, x = s[odd(s.year)], s[even(s.year)]
    (bw, _), (xw, miss) = like(b, e[odd(e.year)]), like(x, e[even(e.year)])
    out['day'] = dict(mark_day(b, bw, x, xw, mend(learn_day(b, e[odd(e.year)]), x[DAYS].to_numpy(), x.edge.to_numpy())), draws_unlike=round(100 * miss, 1))
    f.write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


# ---------------------------------------------------------------- the drawn Tests
def published():
    """The design as it passed, learnt again from every finished Test, and kept: data/unfinished/model.json. Written once."""
    f = DEST / 'model.json'
    if f.exists():
        v, wk, inns, b, lines = (json.loads(f.read_text(encoding='utf-8'))[k] for k in ('model', 'wickets', 'innings', 'last', 'range'))
        return (v, np.array(wk), np.array(inns), np.array(b)), {k: np.array(x) for k, x in lines.items()}
    c = json.loads((OUT / 'final.json').read_text())
    assert all(all(c[g]['rules'].values()) for g in 'AB')
    d = read()
    # how sure: each half of the years forecast from the other. Then, group by group and for every chance said, how far off such stops were: the wider at each end
    # of a line through them all and of those nearby alone, 90% ranges from drawing whole Tests again
    X = {'A': [], 'B': []}
    for k in (0, 1):
        on, at = (lambda y: y % 2 != k), (lambda y: y % 2 == k)
        h = fitted(d, on)
        for g, (x, w, p, _, _) in answers(d, lambda x: say(h, x), on, at).items():
            X[g].append((x.test.to_numpy(), logit(p), x.won.to_numpy(), w))
    lines, r, P = {}, np.random.default_rng(5), np.r_[.005, np.arange(.01, 1, .01), .995]
    for g, v in X.items():
        test, x, y, w = (np.concatenate([a[i] for a in v]) for i in range(4))
        code, u = pd.factorize(test)
        w = w / w.sum() * len(u)
        near = np.exp(-.5 * ((logit(P)[:, None] - x) / .35) ** 2)
        a, b = [], []
        for n in r.multinomial(len(u), np.ones(len(u)) / len(u), 400):
            z = w * n[code]
            k = straighten(x, y, z)
            a.append(expit(k[0] + k[1] * logit(P)))
            b.append((near @ (z * (y - expit(x))) + 0.) / (near @ z))
        a, b = np.array(a) - np.mean(a, 0), np.array(b) - np.mean(b, 0)
        lo, hi = (f(np.percentile(a, q, axis=0), np.percentile(b, q, axis=0)) for f, q in ((np.minimum, 5), (np.maximum, 95)))
        lines[g] = np.stack([P, np.clip(P + lo, .001, .999), np.clip(P + hi, .001, .999)], 1).round(4).tolist()
    fit = fitted(d, lambda y: y > 0)
    f.parent.mkdir(exist_ok=True)
    save('model.json', dict(note='Written once by unfinished.py write: the scorecard model learnt from every finished Test, and, for scorecard and ball-data Tests, each chance said with its 90% range.',
                            learnt=str(d.date.max()), model={k: round(float(v), 4) for k, v in fit[0].items()}, wickets=fit[1].round(4).tolist(), innings=fit[2].round(4).tolist(), last=fit[3].round(4).tolist(), range=lines))
    save('check.json', c, indent=1)
    return published()


def save(f, x, **k):
    (DEST / f).write_text(json.dumps(x, ensure_ascii=False, **(k or dict(separators=(',', ':')))) + '\n', encoding='utf-8', newline='\n')


def draws():
    """Every drawn Test with the chance the side batting first would have won it, from where play stopped."""
    d = read()
    fit, lines = published()
    e = d[d.now].reset_index(drop=True)
    p = say(fit, e)
    raw = logit(play(fit[0], e, fit[1], fit[2], noise(4096)))
    g = np.where(e.mid == '', 'A', 'B')
    lo, hi = (np.where(g == 'A', *(np.interp(p, lines[k][:, 0], lines[k][:, c]) for k in 'AB')) for c in (1, 2))
    f = lambda x: np.where(e.side == 0, x, 1 - x)
    e['p'], e['raw'] = f(p), np.where(e.side == 0, raw, -raw)
    e['lo'], e['hi'] = np.minimum(np.where(e.side == 0, lo, 1 - hi), e.p), np.maximum(np.where(e.side == 0, hi, 1 - lo), e.p)
    h = L.results()
    for c in ('ground', 'city', 'country', 'test_no'):
        e[c] = h[c].to_numpy()[e.test]
    return e


def series(h):
    """A number for each run of Tests between two sides in one country, no two more than 50 days apart."""
    out, last = np.zeros(len(h), int), {}
    for i, (d, a, b, c) in enumerate(zip(pd.to_datetime(h.date), h.t1, h.t2, h.country)):
        k = frozenset((a, b)), c
        n, was = last.get(k, (None, None))
        out[i] = n if n is not None and (d - was).days <= 50 else out.max() + 1
        last[k] = out[i], d
    return out


def reckon(h, e):
    """Each series with a drawn Test: how it ended, and the chances of each result had the drawn ones been played out from where they stopped."""
    h = h.assign(series=series(h))
    first = dict(zip(e.test, np.where(e['first'] == h.t1.to_numpy()[e.test], e.p, 1 - e.p)))      # chance of h.t1
    out = []
    for n, g in h[h.series.isin(h.series[e.test])].groupby('series'):
        a, b = g.t1.iloc[0], g.t2.iloc[0]
        won = [int((g.winner == t).sum()) for t in (a, b)]
        q = np.zeros(2 * len(g) + 1)                         # the margin for a, from -len to len
        q[len(g) + won[0] - won[1]] = 1
        for i, t1 in zip(g.index[g.index.isin(e.test)], g.t1[g.index.isin(e.test)]):
            x = first[i] if t1 == a else 1 - first[i]
            q = x * np.r_[0, q[:-1]] + (1 - x) * np.r_[q[1:], 0]
        P = [float(q[len(g) + 1:].sum()), float(q[len(g)]), float(q[:len(g)].sum())]
        now = 0 if won[0] > won[1] else 2 if won[0] < won[1] else 1
        out.append(dict(tests=g.index.tolist(), a=a, b=b, start=g.date.iloc[0], end=g.date.iloc[-1], country=g.country.iloc[0], won=won, now=now, P=P, drawn=int(g.index.isin(e.test).sum())))
    return out


def championship(h, e, n=100000):
    """The three finished World Test Championships: who would have been in the top two had every drawn Test been played out?"""
    import wtc_model as W
    m = W.scorecards()
    chance = {(d, a): p for d, a, p in zip(e.date, e['first'], e.p)} | {(d, a): 1 - p for d, a, p in zip(e.date, e.other, e.p)}
    r, out = np.random.default_rng(2), []
    C = W.cycles()
    for name in ('2019-21', '2021-23', '2023-25'):
        T = W.joined(name, C[name], m)
        sides = sorted({t[k] for t in T for k in ('home', 'away')})
        at = {s: i for i, s in enumerate(sides)}
        got, had, left = np.zeros((n, len(sides))), np.zeros(len(sides)), np.zeros(len(sides))
        k = 0
        for t in T:
            a, b, w = at[t['home']], at[t['away']], t['worth']
            for x in (a, b):
                left[x] += w
            for s, v in t['docked']:
                got[:, at[s]] -= v
                had[at[s]] -= v
            if t['res'] == .5 and (t['played'], t['home']) in chance:
                k += 1
                x = r.random(n) < chance[t['played'], t['home']]
                got[:, a] += w * x
                got[:, b] += w * ~x
                for y in (a, b):
                    had[y] += w / 3
            else:
                for y, z in ((a, t['res']), (b, 1 - t['res'])):
                    v = w * (1 if z == 1 else 0 if z == 0 else 1 / 3)
                    got[:, y] += v
                    had[y] += v
        real, new = had / left, got / left
        top = np.argsort(-new, 1)[:, :2]
        through = np.array([(top == i).any(1).mean() for i in range(len(sides))])
        out.append(dict(name=name, drawn=k, rows=[[sides[i], round(100 * real[i], 1), round(100 * float(new[:, i].mean()), 1), round(float(through[i]), 3)] for i in np.argsort(-real)]))
    return out


FAMOUS = [('2005-08-11', 'England', 'Old Trafford 2005'), ('2009-07-08', 'England', 'Cardiff 2009'), ('2021-01-07', 'Australia', 'Sydney 2021'), ('2023-07-19', 'Australia', 'Old Trafford 2023'),
          ('1963-06-20', 'West Indies', 'Lord’s 1963'), ('1995-11-30', 'South Africa', 'Johannesburg 1995'), ('1939-03-03', 'South Africa', 'Durban 1939'), ('2011-11-22', 'West Indies', 'Mumbai 2011')]


def write():
    """data/unfinished/page.json: everything the page shows."""
    e = draws()
    e.to_parquet(OUT / 'draws.parquet')
    h = L.results()
    h['date'] = h.date.astype(str).str[:10]
    where = {(d, frozenset((a, b))): c for d, a, b, c in zip(*(L.read()[1][k] for k in ('date', 'first', 'other', 'country')))}      # the newest Tests' countries are blank in the box scores
    h['country'] = [c or where.get((d, frozenset((a, b))), '') for d, a, b, c in zip(h.date, h.t1, h.t2, h.country)]
    e['country'] = h.country.to_numpy()[e.test]
    S = reckon(h, e)
    teams = sorted(set(e['first']) | set(e.other))
    at = {x: i for i, x in enumerate(teams)}
    of = {i: n for n, x in enumerate(S) for i in x['tests']}
    pc = lambda v: round(100 * float(v), 1)
    rows = [[r.date, at[r.first_], at[r.other], r.ground, r.country or '', int(r.test_no), int(r.inn), int(r.side), int(r.lead), int(r.wkts), pc(r.p), pc(r.lo), pc(r.hi), int(r.mid != ''), of[r.test]]
            for r in e.rename(columns={'first': 'first_'}).itertuples()]
    ser = [[x['start'][:4] if x['start'][:4] == x['end'][:4] else f"{x['start'][:4]}–{x['end'][2:4]}", at[x['a']], at[x['b']], x['country'] or '', *x['won'], x['drawn'], *[pc(v) for v in x['P']]] for x in S]
    q = pd.concat([pd.DataFrame(dict(s=e['first'], p=e.p)), pd.DataFrame(dict(s=e.other, p=1 - e.p))]).groupby('s').p
    sides_ = [[at[k], len(v), int((v < .25).sum()), int((v > .75).sum()), round(float((v - .5).sum()), 1)] for k, v in q]
    top = np.maximum(e.p, 1 - e.p)
    dec = e.year // 10 * 10
    eras = [[int(k), len(v), *[int(((v >= a) & (v < b)).sum()) for a, b in ((.9, 2), (.75, .9), (.6, .75), (0, .6))]] for k, v in top.groupby(dec)]
    fam = [[n, int(e.index[(e.date == d) & (e['first'] == a)][0])] for d, a, n in FAMOUS]
    all_ = h[~h.tie]
    save('page.json', dict(last=str(h.date.max()), counted=str(e.date.max()), tests=len(all_), missing=int(((all_.winner == '') & all_.result.str.contains('drawn', case=False)).sum() - len(e)), teams=teams, rows=rows, series=ser, sides=sides_, eras=eras, famous=fam, wtc=championship(h, e)))


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'stops':
        d, lost = stops()
        d.to_parquet(OUT / 'stops.parquet')
        t = d.drop_duplicates('test')
        print(len(d), 'stops,', len(t), 'Tests,', int((t.winner == '').sum()), 'drawn,', int((t.mid != '').sum()), 'with ball data; not on file:', lost[:40])
    elif sys.argv[1] == 'grid':
        grid()
    elif sys.argv[1] == 'practice':
        practice()
    elif sys.argv[1] == 'final':
        final()
    elif sys.argv[1] == 'write':
        write()
