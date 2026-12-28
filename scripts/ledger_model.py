"""The new forecasts in The Ledger: fixed once a quarter, before it starts, and never moved until it ends.

    python scripts/heavy.py scripts/ledger_model.py practice     # the years the design was chosen on -> .refresh/ledger/practice.json
    python scripts/heavy.py scripts/ledger_model.py final        # the one look -> data/ledger/check.json

Cricsheet has no fixture list, so nobody here knows who plays whom next month. Two kinds of forecast don't need to.

1. MATCHES. A strength for every side, fixed on the day, so that the chance is settled for any two sides who happen to meet, at home, away or on
   neutral ground. ODIs, T20Is and the leagues take the rating of Greatest Sides (sides.py), with each side's usual eleven, since nobody knows
   who'll be picked. Tests take plain past results (Elo), which did better than that rating on the latest Tests.
   How far to trust a lead is learnt from earlier quarters forecast the same way: all of them, but in T20Is only the last three years, because
   the sides playing them have changed so much.
   The guess to beat: past results alone (Elo). For Tests, who is at home.
2. MEN. Runs and wickets in the quarter, over every match on file (Tests, ODIs, T20Is between full members, 11 leagues). A small regression on
   what he did in each of the last eight quarters gives one number, and the range is what the middle 80%
   of men with that number went on to do (the lowest 80% where many did nothing at all).
   The guesses to beat: a quarter of his last year, and what he did in the same quarter a year ago.

THE RULES, written on 28 December 2026 before `final` was run. A group is passed if, on quarters forecast from earlier ones only:
  matches  from 2021 (T20Is 2023) to 2026, the log-loss is below the guess's, with a 90% range on the lead above 0 (matches dealt again), and
           the odds need a stretch of between .8 and 1.25. Not a fresh look: sides_check.py opened these years once, with odds made on the
           morning of each match. Only the freezing for a quarter is new, and the T20I odds are a mend made after they failed there. So T20Is
           and Tests, whose rating failed, stay "on trial" whatever this says, until matches from 2027 on have been marked.
  men      from 2020 to the third quarter of 2026, for runs and for wickets: the typical miss of the middle is below both guesses', with a 95%
           range on each lead above 0 (whole quarters dealt again), and the 80% range holds 75% to 85% of the time, for all men and for the
           hundred with the highest forecasts.
A group that fails isn't forecast in The Ledger.
Said in advance: the pandemic stopped nearly all cricket in the second quarter of 2020, which no forecast here could know; it stays in. And on the
practice years to 2020 the leagues' odds needed a stretch of 1.36: they were too timid, so that part of the rule may well fail.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
WORK, OUT = HERE.parent / '.refresh' / 'ledger', HERE.parent / 'data' / 'ledger'
GROUPS = {'TEST': 1990, 'ODI': 1985, 'T20I': 2010, 'LEAGUES': 2011}              # the first year forecast
FINAL = {'TEST': 2021, 'ODI': 2021, 'T20I': 2023, 'LEAGUES': 2021}
KNOWN = {'TEST': 8, 'ODI': 8, 'T20I': 8, 'LEAGUES': 5}                           # matches both sides need behind them
RECENT = 3                                                                       # years of T20Is that say how far to trust a lead
MEN = dict(first=2008, final=2020, matches=8, runs=100, wkts=8, bins=40)


def quarter(date):
    return f'{date[:4]}Q{(int(date[5:7]) + 2) // 3}'


def starts(q):
    return f'{q[:4]}-{3 * int(q[-1]) - 2:02d}-01'


def after(q, n=1):
    k = int(q[:4]) * 4 + int(q[-1]) - 1 + n
    return f'{k // 4}Q{k % 4 + 1}'


# ---------------------------------------------------------------- matches
def snapshots(name, days):
    """What is known about every side on each of the days (all matches before it), and the matches themselves."""
    from sides import ELO, SET, Games, eleven, kalman
    s = dict(SET[name])
    F = Games(name)
    lev = eleven(F, *s.pop('elevens'), both=True)[F.on]
    H = F.only()
    S, L = len(H.teams), len(H.lands)
    date = H.m.date.astype(str).str[:10].to_numpy()
    cut = np.searchsorted(date, days)                                                # matches before each day
    e, r, new = ELO[name], ELO[name]['new'] * H.late, {}
    n, usual, grounds = np.zeros(S, int), [[] for _ in range(S)], [[] for _ in range(S)]
    states = {}

    def note(i, m):                                                                  # after i matches
        states[i] = dict(m=m.copy(), r=r.copy(), n=n.copy(), u=np.array([np.mean(v[-5:]) if v else 0. for v in usual]), g=[v[-20:] for v in grounds],
                         last=[last[t] for t in range(S)])
    want, last = set(cut.tolist()), [''] * S
    site = H.m.venue.str.split(',').str[0].to_numpy()

    def see(i, m, P):
        a, b = H.a[i], H.b[i]
        x = e['K'] * (H.res[i] - 1 / (1 + 10 ** (-(r[a] - r[b] + e['home'] * H.home[i]) / 400)))
        r[a] += x
        r[b] -= x
        for t, v in ((a, lev[i, 0]), (b, lev[i, 1])):
            n[t] += 1
            usual[t].append(v)
            grounds[t].append(site[i])
            last[t] = date[i]
        if i + 1 in want:
            note(i + 1, m)
    kalman(H, lev[:, 0] - lev[:, 1], **s, see=see)
    D = draw_rates(H) if name == 'TEST' else None
    return H, date, site, cut, states, D


def draw_rates(H, half=4., pull=12.):
    """sides.draws, as it stood after each match: the log-odds of a draw everywhere, and what each country adds."""
    L = len(H.lands)
    s, n, t, out = np.zeros(L), np.zeros(L), H.day[0], {}
    lo = lambda p: np.log(p / (1 - p))
    for i in range(H.M):
        f = .5 ** ((H.day[i] - t) / 365.25 / half)
        s, n, t = s * f, n * f, H.day[i]
        s[H.land[i]] += H.res[i] == .5
        n[H.land[i]] += 1
        a = (s.sum() + .9) / (n.sum() + 3)
        out[i + 1] = lo(a), lo((s + pull * a) / (n + pull)) - lo(a)
    return out


def fixed(name, H, st, D=None):
    """One day's knowledge as plain numbers: everything a chance needs but the scales."""
    from sides import ELO
    S, L = len(H.teams), len(H.lands)
    m, league = st['m'], name == 'LEAGUES'
    comp = {c: float(m[S + L + j]) for j, c in enumerate(H.comps)}
    side = {}
    for t in np.flatnonzero(st['n'] >= KNOWN[name]):
        v = dict(s=round(float(m[t] + m[-1] * st['u'][t]), 4), r=round(float(st['r'][t]) / 400, 4), last=st['last'][t])
        if league:
            g = st['g'][t]
            v['at'] = {k: round(g.count(k) / (len(g) + 3), 3) for k in sorted(set(g))}
        side[H.teams[t] if league else H.teams[t].split('|')[1]] = v
    out = dict(sides=side, home={c: round(v, 4) for c, v in comp.items()}, land={c: round(float(m[S + j]), 4) for j, c in enumerate(H.lands) if c}, elo_home=round(ELO[name]['home'] / 400, 4))
    if D:
        out.update(draw=round(float(D[0]), 4), draw_land={c: round(float(v), 4) for c, v in zip(H.lands, D[1]) if c})
    return out


def leads(name, F, a, b, land='', ground='', comp=None):
    """(lead by the forecast, lead by the simple guess, draw numbers), or None if a side wasn't known on the day. a and b: names, 'IPL|Mumbai Indians' in a league."""
    x, y = F['sides'].get(a), F['sides'].get(b)
    if not x or not y:
        return None
    home = x['at'].get(ground, 0.) - y['at'].get(ground, 0.) if name == 'LEAGUES' else float(land == a) - float(land == b)
    elo = x['r'] - y['r'] + F['elo_home'] * home
    if name == 'TEST':
        return elo, home, (F['draw'], F['draw_land'].get(land, 0.))
    edge = F['home'].get(comp or name, 0.) + F['land'].get(land, 0.)
    return x['s'] - y['s'] + home * edge, elo, None


def chance(c, d, draw=None):
    """(a wins, draw, b wins) from a lead and its scale."""
    from sides import odds
    return odds(np.asarray(c, float), np.array([d]), None if draw is None else np.array([draw]))[0]


def replay(name, upto='2026Q4'):
    """Every quarter from the first forecast year, each match with the leads fixed on the quarter's first day."""
    first, qs = f'{GROUPS[name] - 6 if name in ("TEST", "ODI") else GROUPS[name] - 3}Q1', []
    while first <= upto:
        qs.append(first)
        first = after(first)
    H, date, site, cut, states, D = snapshots(name, [starts(q) for q in qs])
    rows = []
    for q, i0, i1 in zip(qs, cut, [*cut[1:], H.M]):
        if i0 not in states:
            continue
        F = fixed(name, H, states[i0], D and D[i0])
        for i in range(i0, i1):
            key = (lambda t: H.teams[t]) if name == 'LEAGUES' else (lambda t: H.teams[t].split('|')[1])
            z = leads(name, F, key(H.a[i]), key(H.b[i]), H.lands[H.land[i]], site[i], H.comps[H.comp[i]])
            if z:
                rows.append((q, int(q[:4]), H.res[i], z[0], z[1], *(z[2] or (0, 0)), H.comps[H.comp[i]]))
    return pd.DataFrame(rows, columns='q year res d g d0 d1 comp'.split()), (H, states, D, cut)


def scales(name, X, before):
    """How far to trust each lead, from the quarters before."""
    from sides import learn
    on = (X.q < before).to_numpy()
    if name == 'T20I':
        on = on & (X.year >= int(before[:4]) - RECENT).to_numpy()
    D = X[['d0', 'd1']].to_numpy() if name == 'TEST' else None
    return [learn(X[k].to_numpy(), D, X.res.to_numpy(), on) for k in ('d', 'g')]


def judged(name, X, first, last):
    from sides import loss, odds
    X = X.dropna(subset='res').reset_index(drop=True)
    D = X[['d0', 'd1']].to_numpy() if name == 'TEST' else None
    P, G, back = (np.full((len(X), 3), np.nan) for _ in range(3))
    for q in sorted(X.q[X.year >= first].unique()):
        now, (c, g) = (X.q == q).to_numpy(), scales(name, X, q)
        P[now], G[now] = (odds(v, X[k].to_numpy()[now], None if D is None else D[now]) for v, k in ((c, 'd'), (g, 'g')))
    res, on = X.res.to_numpy(), ((X.year >= first) & (X.year <= last) & ((X.res != .5) | (name == 'TEST'))).to_numpy()
    a, b = loss(P[on], res[on]), loss(G[on], res[on])
    rng = np.random.default_rng(1)
    lead = [rng.choice(b - a, len(a)).mean() for _ in range(2000)]
    f = np.linspace(.4, 2.2, 181)
    x = np.log(P[on][:, 0] / P[on][:, 2])                                          # stretched on the odds of a win against a defeat, draws as they are
    w, r = P[on][:, 0] + P[on][:, 2], res[on]
    ok = r != .5
    s = f[np.argmin([-np.log(np.where(r[ok] == 1, 1 / (1 + np.exp(-k * x[ok])), 1 / (1 + np.exp(k * x[ok])))).mean() for k in f])]
    p, y = np.r_[P[on][:, 0], P[on][:, 2]], np.r_[r == 1, r == 0]
    bins = [[round(float(p[k].mean()), 3), round(float(y[k].mean()), 3), int(k.sum())] for lo in np.arange(0, 1, .1) if (k := (p >= lo) & (p < lo + .1)).sum() >= 20]
    return dict(matches=int(on.sum()), first=first, last=last, loss=round(float(a.mean()), 4), guess=round(float(b.mean()), 4),
                lead=[round(float(v), 4) for v in ((b - a).mean(), *np.quantile(lead, (.05, .95)))], stretch=round(float(s), 2),
                right=round(float((P[on].argmax(1) == np.where(r == 1, 0, np.where(r == 0, 2, 1))).mean()), 3), bins=bins)


# ---------------------------------------------------------------- men
def tallies():
    """Runs, wickets and matches of every man in every quarter: three tables, man by quarter."""
    from every_ball import BOWLERS, GROUPS as COMPS, load
    R, W, M, names = [], [], [], {}
    for g in COMPS:
        d = load(g, ['mid', 'date', 'striker', 'striker_id', 'bowler', 'bowler_id', 'runs', 'kind'])
        d['q'] = d.date.str[:4] + 'Q' + ((d.date.str[5:7].astype(int) + 2) // 3).astype(str)
        R.append(d.groupby(['striker_id', 'q']).runs.sum())
        W.append(d[d.kind.isin(BOWLERS)].groupby(['bowler_id', 'q']).size())
        on = pd.concat([d[['striker_id', 'q', 'mid']].drop_duplicates().rename(columns={'striker_id': 'p'}), d[['bowler_id', 'q', 'mid']].drop_duplicates().rename(columns={'bowler_id': 'p'})]).drop_duplicates()
        M.append(on.groupby(['p', 'q']).size())
        names.update(zip(d.striker_id, d.striker))
        names.update({k: v for k, v in zip(d.bowler_id, d.bowler) if k not in names})
    add = lambda v: pd.concat([x.rename_axis(['p', 'q']) for x in v]).groupby(level=[0, 1]).sum().unstack(fill_value=0)
    T = [add(v) for v in (R, W, M)]
    cols, q = [], min(t.columns.min() for t in T)
    while q <= max(t.columns.max() for t in T):
        cols.append(q)
        q = after(q)
    who = sorted(set().union(*(t.index for t in T)))
    return dict(zip(('runs', 'wkts', 'm'), (t.reindex(index=who, columns=cols, fill_value=0) for t in T))), names


def men_at(T, what, q):
    """Who is forecast for quarter q, and what is known of him: the last eight quarters, latest first, and his matches in the last four."""
    past = [after(q, -k) for k in range(1, 9)]
    A, M = (T[k].reindex(columns=past, fill_value=0).to_numpy(float) for k in (what, 'm'))
    on = (M[:, :4].sum(1) >= MEN['matches']) & (A[:, :4].sum(1) >= MEN[what])
    X = np.c_[np.ones(len(A)), A, M[:, 0], M[:, 3], M[:, :4].sum(1)]
    return np.flatnonzero(on), X[on]


def middle80(y):
    """Low, middle and high of a range that holds 80%. Where more than a tenth did nothing at all it starts at 0, so all of the missing fifth is at the top."""
    lo, mid, a, b = np.quantile(y, (.1, .5, .8, .9))
    return lo, mid, b if lo > 0 else a


def learn_men(T, what, before):
    """The regression and the ranges, from every quarter that was over before this one."""
    X, y, q = [], [], f'{MEN["first"]}Q1'
    while q < before:
        i, x = men_at(T, what, q)
        X.append(x)
        y.append(T[what][q].to_numpy(float)[i])
        q = after(q)
    X, y = np.concatenate(X), np.concatenate(y)
    w = 1 / (X[:, 1:5].sum(1) / 4 + (15 if what == 'runs' else 1.5))
    A = X * w[:, None]
    b = np.linalg.solve(A.T @ A + 1e-6 * np.eye(X.shape[1]), A.T @ (y * w))
    mu = X @ b
    o = np.argsort(mu, kind='stable')
    cut = np.array_split(o, MEN['bins'])
    at = np.array([mu[c].mean() for c in cut])
    Q = np.maximum.accumulate(np.array([middle80(y[c]) for c in cut]), 0)
    top = Q[-1] / max(at[-1], 1e-9)                                                  # beyond the last bin the range grows with the number
    return b, at, Q, top


def say_men(fit, X):
    b, at, Q, top = fit
    mu = X @ b
    out = np.stack([np.interp(mu, at, Q[:, j]) for j in range(3)], 1)
    far = mu > at[-1]
    out[far] = np.outer(mu[far], top)
    return mu, out


def judged_men(T, what, first, last):
    rows, q = [], first
    while q <= last:
        i, X = men_at(T, what, q)
        mu, Z = say_men(learn_men(T, what, q), X)
        y = T[what][q].to_numpy(float)[i]
        rows.append(pd.DataFrame(dict(q=q, y=y, lo=Z[:, 0].round(), mid=Z[:, 1].round(), hi=Z[:, 2].round(), mu=mu, year=X[:, 1:5].sum(1) / 4, same=X[:, 4])))
        q = after(q)
    d = pd.concat(rows, ignore_index=True)
    d['in'], d['rank'] = (d.y >= d.lo) & (d.y <= d.hi), d.groupby('q').mu.rank(ascending=False)
    out = dict(first=first, last=last)
    rng = np.random.default_rng(1)
    for tag, e in (('all', d), ('top', d[d['rank'] <= 100])):
        miss = {k: (e.y - e[c]).abs() for k, c in (('forecast', 'mid'), ('year', 'year'), ('same', 'same'))}
        o = dict(forecasts=len(e), held=round(float(e['in'].mean()), 3), under=round(float((e.y < e.lo).mean()), 3), over=round(float((e.y > e.hi).mean()), 3),
                 miss={k: round(float(v.mean()), 2) for k, v in miss.items()}, ahead={})
        g = pd.DataFrame({k: miss[k] - miss['forecast'] for k in ('year', 'same')}).groupby(e.q)
        s, n = g.sum(), g.size().to_numpy()
        for k in ('year', 'same'):
            b = [(s[k].to_numpy()[j].sum() / n[j].sum()) for j in rng.integers(0, len(n), (2000, len(n)))]
            o['ahead'][k] = [round(float(v), 3) for v in (s[k].sum() / n.sum(), *np.quantile(b, (.025, .975)))]
        out[tag] = o
    out['passed'] = all(v[1] > 0 for t in ('all', 'top') for v in out[t]['ahead'].values()) and all(.75 <= out[t]['held'] <= .85 for t in ('all', 'top'))
    return out


def main(look):
    out = dict(look=look, matches={}, men={})
    for name in GROUPS:
        X, _ = replay(name)
        first, last = (GROUPS[name], FINAL[name] - 1) if look == 'practice' else (FINAL[name], 2026)
        o = judged(name, X, first, last)
        o['passed'] = o['lead'][1] > 0 and .8 <= o['stretch'] <= 1.25
        out['matches'][name] = o
        print(name, json.dumps(o), flush=True)
    T, _ = tallies()
    for what in ('runs', 'wkts'):
        o = judged_men(T, what, *(('2012Q1', '2019Q4') if look == 'practice' else ('2020Q1', '2026Q3')))
        out['men'][what] = o
        print(what, json.dumps(o), flush=True)
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / f'{look}.json').write_text(json.dumps(out, indent=1))
    if look == 'final':
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / 'check.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main(sys.argv[1])
