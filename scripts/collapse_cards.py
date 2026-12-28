"""The Collapse, from scorecards: which sides collapse more than their batters deserve, and the unlikeliest collapses of all. Tests since 1877.

    python scripts/collapse_cards.py table        # .refresh/collapse/cards_test.parquet from the scorecard archive (to March 2024). Light: 200 MB
    python scripts/collapse_cards.py try          # practice, see THE RULES in collapse.py

An innings is a row of partnerships. The chance that one ends at the next run depends on how good the two men are (their careers without this match), how
long they have been together, the wicket, the other side's bowling, how hard runs were in the rest of this match, and the year. On top, each innings
has a difficulty of its own, the same from first wicket to last. That is luck and a hard day. A collapse beyond both is the side's.
"""
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from every_ball import FULL_MEMBERS, root  # noqa: E402

WORK = Path(__file__).resolve().parent.parent / '.refresh' / 'collapse'
CUTS = np.array([0, 1, 5, 15, 40, 1e9])                                       # runs a stand has lasted
RUNS, FALL = 30, 5                                                         # a collapse: five wickets for 30 runs or fewer
FILES = {'test': 'archive (2).zip'}                                        # an ODI ends on overs, not runs, so it is left to the balls (collapse.py)


def table(f):
    z = zipfile.ZipFile(root() / 'historical' / FILES[f])
    M = pd.read_csv(z.open(f'{f}_Matches_Data.csv'), low_memory=False)
    M['date'] = pd.to_datetime(M['Match Start Date' if f == 'test' else 'Match Date'], errors='coerce')
    M = M[M['Team1 Name'].isin(FULL_MEMBERS) & M['Team2 Name'].isin(FULL_MEMBERS)].drop_duplicates('Match ID').set_index('Match ID')
    B = pd.read_csv(z.open(f'{f}_Batting_Card.csv'), usecols=['Match ID', 'innings', 'team', 'batsman', 'runs', 'isOut', 'wicketType'])
    F = pd.read_csv(z.open(f'{f}_Fow_Card.csv')).dropna(subset=['wicket', 'runs'])
    P = pd.read_csv(z.open(f'{f}_Partnership_Card.csv'), usecols=['Match ID', 'innings', 'for wicket', 'player1', 'player2', 'partnership runs']).dropna(subset=['player1', 'player2', 'for wicket'])
    B, F, P = (x[x['Match ID'].isin(M.index)].copy() for x in (B, F, P))
    P['team'] = pd.read_csv(z.open(f'{f}_Partnership_Card.csv'), usecols=['team']).loc[P.index, 'team']
    B['out'] = B.isOut.astype(str).str.lower().eq('true').astype(int)
    B['runs'] = pd.to_numeric(B.runs, errors='coerce').fillna(0)
    B['year'] = B['Match ID'].map(M.date.dt.year)
    era = B.groupby('year')[['runs', 'out']].sum().rolling(5, center=True, min_periods=1).sum()
    B['par'] = B.year.map(era.runs / era.out)
    # a man's worth: runs an out over the going rate, his career without this match, with eight outs of a man of his place in the order
    B['at'] = B.groupby(['Match ID', 'innings', 'team']).cumcount().clip(upper=10)
    norm = (B.groupby('at').runs.sum() / (B.out * B.par).groupby(B['at']).sum())
    B['eo'] = B.out * B.par
    s = B.groupby('batsman')[['runs', 'eo']].transform('sum') - B.groupby(['batsman', 'Match ID'])[['runs', 'eo']].transform('sum')
    slot = B.groupby('batsman')['at'].transform('median').round().map(norm)
    B['good'] = np.log((s.runs + 8 * slot * B.par) / (s.eo + 8 * B.par))
    worth = B.drop_duplicates(['Match ID', 'batsman']).set_index(['Match ID', 'batsman']).good
    key = ['Match ID', 'innings', 'team']
    tot = B.groupby(key)[['runs', 'out', 'eo']].sum()
    # the rest of the match, and the bowling side's other matches
    match = tot.groupby(level=0).sum()
    opp = {(m, a): b for m, a, b in zip(np.r_[M.index, M.index], np.r_[M['Team1 Name'], M['Team2 Name']], np.r_[M['Team2 Name'], M['Team1 Name']])}
    tot['opp'] = [opp.get((m, t)) for m, _, t in tot.index]
    tot['year'] = tot.index.get_level_values(0).map(M.date.dt.year)
    tot['par'] = tot.year.map(era.runs / era.out)
    g = tot.groupby(['opp', 'year'])[['runs', 'eo']].sum()
    near = {k: g.loc[k[0]].loc[lambda x: (x.index >= k[1] - 2) & (x.index <= k[1] + 2)].sum() for k in g.index}
    rows, info = [], []
    F, P = F.sort_values(key + ['wicket']), P.drop_duplicates(key + ['for wicket']).set_index(key + ['for wicket']).sort_index()
    falls = {k: x.runs.to_numpy(float) for k, x in F.groupby(key)}
    pair = {k: (a, b) for k, a, b in zip(P.index, P.player1, P.player2)}
    for k, t in tot.iterrows():
        r = falls.get(k)
        total = max(t.runs, r[-1] if r is not None and len(r) else 0)
        if r is None or len(r) != t.out or np.any(np.diff(r) < 0):         # a card whose wickets don't add up is left out
            continue
        rest = match.loc[k[0]] - t[['runs', 'out', 'eo']]
        hard = np.log((rest.runs + 5 * t.par) / (rest.eo + 5 * t.par))
        n = near[t.opp, t.year]
        bowl = np.log((n.runs - t.runs + 40 * t.par) / (n.eo - t.eo + 40 * t.par))
        c = len(info)
        info.append((k[0], k[1], k[2], t.opp, M.date[k[0]], total, len(r)))
        ends = np.r_[r, total] if len(r) < 10 else r
        for w, (a, b) in enumerate(zip(np.r_[0, ends[:-1]], ends)):
            q = pair.get((*k, w + 1))
            v = sorted((worth.get((k[0], x), np.nan) for x in q), reverse=True) if q else (np.nan, np.nan)
            rows.append((c, w, b - a, w < len(r), v[0], v[1], hard, bowl, np.log(t.par / 30), k[1]))
    R = pd.DataFrame(rows, columns='i w s out hi lo hard bowl par inn'.split())
    for v in ('hi', 'lo'):
        R[v] = R[v].fillna(R.groupby('w')[v].transform('mean'))
    I = pd.DataFrame(info, columns='mid inn side opp date total down'.split())
    # where luck's copies must stop: a declaration or a win at the real total, and a chase that fell short at its target
    text = I.mid.map(M['Match Result Text']).fillna('').astype(str)
    short = text.str.extract(r'^(.*?) won by (\d+) runs')
    I['cap'] = np.where(I.down < 10, I.total, np.where((I.inn == 2) & short[0].notna() & (short[0] != I.side), I.total + pd.to_numeric(short[1]).fillna(0) + 1, 1e9))
    R.to_parquet(WORK / f'cards_{f}.parquet'); I.to_parquet(WORK / f'cards_{f}_innings.parquet')
    print(f, len(M), 'matches', len(I), 'innings kept of', len(tot), len(R), 'stands', I.date.min().date(), I.date.max().date())


def load(f):
    R, I = pd.read_parquet(WORK / f'cards_{f}.parquet'), pd.read_parquet(WORK / f'cards_{f}_innings.parquet')
    I['year'] = I.date.dt.year
    return R, I


def design(R):
    w = np.eye(10)[R.w.to_numpy()][:, [0, 1, 2, 4, 5, 6, 7, 8, 9]]
    return np.column_stack([np.ones(len(R)), w, R.hi, R.lo, R.hard, R.bowl, R.par, R.inn == 2, (R.w >= 7) * R.hi])


def pieces(s):
    """Runs spent in each stretch of a stand. Half a run is added: a stand of nought still had its chance."""
    return np.clip(np.asarray(s, float)[:, None] + .5 - CUTS[:-1], 0, np.diff(CUTS))


def fit(R, n):
    """Chance of a wicket at each run: exp(X b) x the stretch it is in, x the innings's own difficulty (gamma, mean 1, variance v)."""
    from scipy.special import gammaln
    X, T, y = design(R), pieces(R.s), R.out.to_numpy(float)
    at = np.searchsorted(CUTS, R.s.to_numpy(), 'right') - 1
    b, h, i = np.zeros(X.shape[1]), np.full(len(CUTS) - 1, y.sum() / T.sum()), R.i.to_numpy()
    v, z = .02, np.ones(len(y))
    D = np.bincount(i, y, n)
    like = lambda v, E: (gammaln(D + 1 / v) - gammaln(1 / v) - np.log(v) / v - (D + 1 / v) * np.log(E + 1 / v))[E > 0].sum()
    grid = np.r_[.0005, np.arange(.005, .4, .005)]
    for _ in range(25):
        e = np.exp(X @ b)
        h = np.bincount(at, y, len(CUTS) - 1) / ((T * (z * e)[:, None]).sum(0) + 1e-9)
        t = T @ h
        for _ in range(2):
            m = z * t * np.exp(X @ b)
            b = b + np.linalg.solve((X * m[:, None]).T @ X + np.eye(len(b)), X.T @ (y - m) - b)
        E = np.bincount(i, t * np.exp(X @ b), n)
        v = grid[np.argmax([like(q, E) for q in grid])]
        z = ((D + 1 / v) / (E + 1 / v))[i]
    return b, h, v


def steepest(F):
    """Fewest runs in which FALL wickets went, from scores at the fall of each (nan if it didn't fall). Last axis: wickets."""
    g = F[..., FALL - 1:] - F[..., :11 - FALL]
    return np.nanmin(np.where(np.isnan(g), 1e9, g), -1)


def grid(R, I):
    """Innings by wicket: scores at the fall, and the model's design for every stand that could have been."""
    n = len(I)
    F = np.full((n, 10), np.nan)
    o = R.out.to_numpy()
    F[R.i[o], R.w[o]] = R.groupby('i').s.cumsum()[o]
    full = pd.MultiIndex.from_product([range(n), range(10)], names=['i', 'w'])
    Q = R.set_index(['i', 'w'])[['hi', 'lo', 'hard', 'bowl', 'par', 'inn']].reindex(full).reset_index()
    for c in ('hard', 'bowl', 'par', 'inn'):
        Q[c] = Q.groupby('i')[c].ffill()
    for c in ('hi', 'lo'):
        Q[c] = Q[c].fillna(Q.groupby('w')[c].transform('mean'))
    return F, Q


def copies(Q, I, b, h, v, n, seed=1, contagion=0.):
    """Innings of the same men on the same day from luck alone: scores at the fall of each wicket, stopped at the real total unless the side was bowled out."""
    rng, k = np.random.default_rng(seed), len(I)
    e = np.exp(design(Q) @ b + (Q['own'] if 'own' in Q else 0)).to_numpy().reshape(k, 10) if 'own' in Q else np.exp(design(Q) @ b).reshape(k, 10)
    z = rng.gamma(1 / v, v, (n, k)) if v > .001 else np.ones((n, k))
    cap = I.cap.to_numpy()
    H = np.r_[0, np.cumsum(h[:-1] * np.diff(CUTS)[:-1])]
    F, score, hot = np.empty((n, k, 10), 'float32'), np.zeros((n, k)), np.zeros((n, k))
    for w in range(10):
        q = rng.exponential(1, (n, k)) / (z * e[:, w] * np.exp(contagion * hot))
        j = np.searchsorted(H, q, 'right') - 1
        s = np.floor(CUTS[j] + (q - H[j]) / h[j])
        hot = (s < 10).astype(float)                                       # contagion, when planted: a stand after a short one is likelier to be short
        score = score + s
        F[:, :, w] = np.where(score <= cap, score, np.nan)
    return F


def lean(R, I, par, blocks):
    """How much worse or better than its batters each side was in each block, wickets all counted alike: log of wickets over expected, pulled towards none."""
    b, h, v = par
    e = pieces(R.s) @ h * np.exp(design(R) @ b)
    k = blocks[R.i.to_numpy()]
    y, x = np.bincount(k, R.out), np.bincount(k, e)
    return np.log((y + .5) / (x + .5)) * .0144 / (.0144 + (1 + 9 * v) / np.maximum(y, 1))      # sides differ by about 12%


def counts(a, b, n=200, seed=1, deserve=True):
    """Fitted on innings of the years a; real and luck-only collapses in the years b. deserve=False: also allows each side its own level in each five years."""
    R, I = load('test')
    par = fit_on(R, I, a)
    F, Q = grid(R, I)
    if not deserve:
        blocks = (I.side + (I.year // 5).astype(str)).astype('category').cat.codes.to_numpy()
        Q['own'] = lean(R, I, par, blocks)[blocks[Q.i.to_numpy()]]
    k = I.year.between(*b).to_numpy()
    J = I[k].reset_index(drop=True)
    S = np.concatenate([steepest(copies(Q[np.repeat(k, 10)], J, *par, 100, seed + x)) for x in range(n // 100)])
    J['real'] = steepest(F[k])
    J['got'], J['chance'] = J.real <= RUNS, (S <= RUNS).mean(0)
    return J, S, par


def fit_on(R, I, a):
    on = I.year.between(*a).to_numpy()[R.i.to_numpy()]
    return fit(R[on], len(I))


def carry(fitted, learn, test, n=200):
    """Does a side's record of collapsing, against what its men deserved, over the ten years before tell you anything about its next innings?"""
    out = {}
    for name, deserve in (('batters', True), ('own level', False)):
        J, S, _ = counts(fitted, (learn[0] - 10, test[1]), n, deserve=deserve)
        p, y, yr = np.clip(J.chance.to_numpy(), .002, .95), J.got.to_numpy(float), J.year.to_numpy()
        g = J.groupby(['side', 'year'])[['got', 'chance']].sum()
        old = np.zeros(len(J))
        for (side, q), k in J.groupby(['side', 'year']).indices.items():
            h = g.loc[side]
            h = h[(h.index >= q - 10) & (h.index < q)].sum()
            old[k] = np.log((h.got + 10) / (h.chance + 10))
        ll = lambda q: y * np.log(q) + (1 - y) * np.log(1 - q)
        tilt = lambda k: np.clip(p * np.exp(k * old), .001, .97)
        a, b = (yr >= learn[0]) & (yr <= learn[1]), (yr >= test[0]) & (yr <= test[1])
        ks = np.arange(-.5, 2.01, .05)
        k = ks[np.argmax([ll(tilt(x))[a].sum() for x in ks])]
        _, m = np.unique(J.mid[b], return_inverse=True)
        d = np.bincount(m, (ll(tilt(k)) - ll(p))[b])
        r = np.random.default_rng(5).poisson(1, (4000, len(d))) @ d
        each = (S[:, b] <= RUNS).sum(1)
        out[name] = dict(innings=int(b.sum()), real=int(y[b].sum()), luck=round(float(each.mean()), 1), range=np.percentile(each, [2.5, 97.5]).round(1).tolist(), carried=round(float(k), 2),
                         gain=[round(float(v), 3) for v in (d.sum(), *np.percentile(r, [2.5, 97.5]), (r <= 0).mean())])
    return out


def practice(a=(1877, 1989), b=(1990, 2005)):
    for deserve in (True, False):
        J, S, (beta, h, v) = counts(a, b, deserve=deserve)
        each = (S <= RUNS).sum(1)
        print('\nagainst their batters' if deserve else '\nagainst their own level', 'innings', len(J), 'spread of innings', v, 'chance a run', h.round(4))
        for r in (10, 20, 30, 45, 60):
            q = (S <= r).sum(1)
            print('   five for', r, 'or fewer: real', int((J.real <= r).sum()), 'luck', q.mean().round(1), np.percentile(q, [2.5, 97.5]))
        g = J.assign(x=J.got - J.chance, q=J.chance * (1 - J.chance), block=(J.year // 5) * 5).groupby(['side', 'block']).agg(n=('x', 'size'), got=('got', 'sum'), luck=('chance', 'sum'), x=('x', 'sum'), q=('q', 'sum')).reset_index()
        g['z'] = g.x / g.q ** .5
        g = g[g.n >= 20]
        nxt = g.assign(block=g.block - 5)[['side', 'block', 'z']].merge(g, on=['side', 'block'], suffixes=('_next', ''))
        print('  side-periods', len(g), 'spread of z', g.z.std().round(2), 'link with the next five years', nxt[['z', 'z_next']].corr().iloc[0, 1].round(2), len(nxt))
        print(g.sort_values('z').round(1).iloc[[0, 1, -3, -2, -1]].to_string(), '\n', g[g.side.isin(['England', 'Pakistan'])].round(1).to_string())


if __name__ == '__main__':
    if sys.argv[1] == 'try':
        practice()
        print(json.dumps(carry((1877, 1985), (1955, 1985), (1986, 2005))))
    elif sys.argv[1] == 'table':
        WORK.mkdir(parents=True, exist_ok=True)
        for f in FILES:
            table(f)
