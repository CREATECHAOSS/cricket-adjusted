"""What was known about every IPL signing on the day he was signed, for The Auction Brain.

    python scripts/heavy.py --need 3 scripts/auction_data.py WORK        # WORK/auction.pkl and WORK/auction_people.pkl

One row per man under contract and season (new contracts and ones still running), with two kinds of columns:
  known   from T20 balls bowled before that winter's auction, or before the deadline for keeping players if he was kept:
          his rating with bat and ball, how much he has played and where, his last two IPLs, age, home or overseas
  real    what he then did in that IPL. Men who never got a game stay in, with nothing. That is the outcome, never a feature.

The rating is a ridge fit of the value of every ball (runs, and what a wicket costs at that point) on batter and bowler, all
12 competitions together, each competition with its own mean for batters and for bowlers, so runs against weak attacks count for less.
Older balls count for less. Refitted at every date, on the past only.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import cg

import ipl_value as iv
from every_ball import BOWLERS, load, root

ROOT = Path(__file__).resolve().parent.parent
AUCTION = {2008: '2008-02-20', 2009: '2009-02-06', 2010: '2010-01-19', 2011: '2011-01-08', 2012: '2012-02-04', 2013: '2013-02-03', 2014: '2014-02-12',
           2015: '2015-02-16', 2016: '2016-02-06', 2017: '2017-02-20', 2018: '2018-01-27', 2019: '2018-12-18', 2020: '2019-12-19', 2021: '2021-02-18',
           2022: '2022-02-12', 2023: '2022-12-23', 2024: '2023-12-19', 2025: '2024-11-24', 2026: '2025-12-16'}
KEPT = {2011: '2010-12-08', 2014: '2014-01-10', 2018: '2018-01-04', 2022: '2021-11-30', 2025: '2024-10-31'}      # deadline for keeping players
SPARE = .05                                    # a stand-in gives away about this much a ball, batting or bowling: the cheapest men's rate
S2, T2, POOL2, LS2 = 2.6, .10 ** 2, .12 ** 2, .10 ** 2      # variance of a ball's value; of talent, of a competition's mean, of a season's scoring


def day(s):
    return (pd.Timestamp(s) - pd.Timestamp('2000-01-01')).days


def balls():
    d = load('T20', 'comp mid date venue inn bat bowl over ball legal striker striker_id bowler_id bowler runs extras wide nb kind'.split())
    d = d[d.inn < 2].sort_values(['date', 'comp', 'mid', 'inn', 'over', 'ball'], kind='stable').reset_index(drop=True)
    i = d.groupby(['comp', 'mid', 'inn'], sort=False).ngroup()
    fell = (d.kind != '') & (d.kind != 'retired out')
    P = pd.Categorical(pd.concat([d.striker_id, d.bowler_id]))
    n, C = len(d), pd.Categorical(d.comp)
    a = dict(i=i.to_numpy(), over=d.over.to_numpy(int), down=(fell.astype(int).groupby(i).cumsum() - fell).clip(upper=9).to_numpy(),
             tot=(d.runs + d.extras).to_numpy(float), fell=fell.to_numpy(float), wkt=d.kind.isin(BOWLERS).to_numpy(float), inn=d.inn.to_numpy(),
             faced=(~d.wide).to_numpy(float), legal=(~(d.wide | d.nb)).to_numpy(float),
             bat=P.codes[:n].astype(int), bowl=P.codes[n:].astype(int), comp=C.codes.astype(int), day=(pd.to_datetime(d.date) - pd.Timestamp('2000-01-01')).dt.days.to_numpy(),
             year=d.date.str[:4].astype(int).to_numpy())
    name = pd.concat([d[['striker_id', 'striker']].set_axis(['id', 'n'], axis=1), d[['bowler_id', 'bowler']].set_axis(['id', 'n'], axis=1)]).groupby('id').n.last()
    team = pd.concat([d.loc[d.comp == 'T20I', ['striker_id', 'bat']].set_axis(['id', 't'], axis=1), d.loc[d.comp == 'T20I', ['bowler_id', 'bowl']].set_axis(['id', 't'], axis=1)]).groupby('id').t.last()
    sma = set(d.striker_id[d.comp == 'SMA']) | set(d.bowler_id[d.comp == 'SMA'])
    other = set(d.striker_id[~d.comp.isin(['SMA', 'IPL', 'T20I'])])
    # where he is from isn't hindsight: his country if he has one, else India if he has played its state cup
    abroad = np.array([team[p] != 'India' if p in team.index else p not in sma and p in other for p in P.categories])
    return a, list(P.categories), [name[p] for p in P.categories], abroad, list(C.categories)


def values(a, k):
    """Runs value of each ball to the batting side, from averages over the balls `k` alone."""
    c = a['over'] * 10 + a['down']
    f = k & (a['inn'] == 0)
    n = np.bincount(c[f], minlength=200).reshape(20, 10) + 0.
    r, w = np.bincount(c[f], a['tot'][f], 200).reshape(20, 10), np.bincount(c[f], a['fell'][f], 200).reshape(20, 10)
    by = lambda x: (x + 80 * x.sum(1, keepdims=True) / np.maximum(n.sum(1, keepdims=True), 1)) / (n + 80)      # thin cells lean on their over
    r, w = by(r), by(w)
    V, W = np.zeros(11), np.zeros((20, 10))
    for o in range(19, -1, -1):
        for b in range(6):
            if b == 3:
                W[o] = V[:10] - V[1:]
            V = np.r_[r[o] * 1.04 + (1 - w[o]) * V[:10] + w[o] * V[1:], 0]
    c = c[k]
    return a['tot'][k] - r.ravel()[c] - np.maximum(W, 0).ravel()[c] * (a['fell'][k] - w.ravel()[c])


def rate(a, cut, P, comps, half=4.):
    """Ratings the day `cut`: runs a ball better than the average IPL ball, for every man with bat and ball, and the weight behind them."""
    k = a['day'] < cut
    v, w = values(a, k), .5 ** ((cut - a['day'][k]) / 365.25 / half)
    n, C = k.sum(), comps
    bat, bowl, comp = a['bat'][k], a['bowl'][k], a['comp'][k]
    ls = comp * 40 + a['year'][k] - 2000
    share = lambda who: (lambda T: T / np.maximum(T.sum(1, keepdims=True), 1e-9))(np.bincount(who * C + comp, w, P * C).reshape(P, C))
    Sb, Sw = share(bat), share(bowl)
    at, one = np.arange(n), np.ones(n)
    X = sparse.hstack([sparse.csr_matrix((one, (at, bat)), (n, P)), sparse.csr_matrix((one, (at, bowl)), (n, P)), sparse.csr_matrix(Sb)[bat], sparse.csr_matrix(Sw)[bowl],
                       sparse.csr_matrix((one, (at, ls)), (n, 40 * C)), sparse.csr_matrix(np.ones((n, 1)))], 'csr')
    pen = np.r_[np.full(2 * P, S2 / T2), np.full(2 * C, S2 / POOL2), np.full(40 * C, S2 / LS2), 1e-3]
    XW = X.multiply(w[:, None]).tocsr()
    A = (XW.T @ X).tocsr() + sparse.diags(pen)
    b, info = cg(A, XW.T @ v, rtol=1e-6, maxiter=800, M=sparse.diags(1 / A.diagonal()))
    assert info == 0
    pb, pw = b[2 * P:2 * P + C], b[2 * P + C:2 * P + 2 * C]
    ipl = iv_ipl(C)
    zero = np.average(b[bat[comp == ipl]] + (Sb @ pb)[bat[comp == ipl]]) if (comp == ipl).any() else 0
    zerw = np.average(b[P + bowl[comp == ipl]] + (Sw @ pw)[bowl[comp == ipl]]) if (comp == ipl).any() else 0
    return b[:P] + Sb @ pb - zero, -(b[P:2 * P] + Sw @ pw - zerw), np.bincount(bat, w, P), np.bincount(bowl, w, P)


def iv_ipl(C, _={}):
    return _['ipl'] if not isinstance(C, list) and 'ipl' in _ else _.setdefault('ipl', C.index('IPL'))


def born():
    """{Cricsheet name: (birth date in years, year of his first international)}, only where one man has the name. A birth date is on file
    because he played for his country, so it may be used only once he has: knowing it sooner would give his future away."""
    from career_data import load as careers
    out, twice = {}, set()
    for f in ('test', 'odi', 't20i'):
        c = careers(f)
        debut = np.where((c.y['m'] > 0).any(1), c.y0 + (c.y['m'] > 0).argmax(1), 9999)
        for n, b, y in zip(c.names, c.born, debut):
            if np.isfinite(b):
                if n in out and abs(out[n][0] - b) > .1:
                    twice.add(n)
                out[n] = (b, min(y, out[n][1] if n in out else 9999))
    return {n: b for n, b in out.items() if n not in twice}


def contracts(ids, names):
    """New and running contracts, by man and season. A signing who never played an IPL match is looked up among all T20 players."""
    ps, sal, _ = iv.build(root())
    known, all_ = set(ids), list(zip(ids, names))
    lost = 0
    for r in sal[sal.cid.isna()].itertuples():
        sc = [(iv.name_score(r.player, n), p) for p, n in all_]
        top = max(s for s, _ in sc)
        w = [p for s, p in sc if s == top]
        if top >= 88 and len(w) == 1:
            sal.loc[r.Index, 'cid'] = w[0]
        else:                                                        # never seen in a T20 on file, or two men fit: nothing is known of him
            sal.loc[r.Index, 'cid'] = '?' + re.sub(r'\W+', '_', str(r.player).lower())
            lost += 1
    sal = sal.sort_values(['cid', 'year', 'rank', 'purse_pct'], ascending=[True, True, True, False]).drop_duplicates(['cid', 'year'])
    real = ps.groupby(['cid', 'season']).agg(bat=('bat_ra', 'sum'), bowl=('bowl_ra', 'sum'), bf=('bf', 'sum'), bb=('bb', 'sum'), fr=('fr', 'last'), name=('name', 'last'))
    rows = [dict(cid=r.cid, season=r.year, pct=r.purse_pct, fr=r.fr, new=1, kept=int(r.kind in ('retained', 'icon')), player=r.player) for r in sal.itertuples()]
    have = {(x['cid'], x['season']) for x in rows}
    for r in ps[ps.price_src == 'carried'].itertuples():
        if (r.cid, r.season) not in have:
            rows.append(dict(cid=r.cid, season=r.season, pct=r.purse_pct, fr=r.contract_fr, new=0, kept=0, player=r.name))
            have.add((r.cid, r.season))
    t = pd.DataFrame(rows).merge(real.drop(columns='fr').reset_index(), on=['cid', 'season'], how='left')
    t['played'] = t.bf.notna().astype(int)
    t = t.fillna({'bat': 0, 'bowl': 0, 'bf': 0, 'bb': 0})
    print(len(t), 'men under contract;', int(t.new.sum()), 'new contracts, of whom', int((t.new * (1 - t.played)).sum()), 'never played that season;', lost, 'signings nobody can be found for')
    return t, real.reset_index()


def main(work):
    a, ids, names, abroad, comps = balls()
    iv_ipl(comps)
    P, C, at = len(ids), len(comps), {p: k for k, p in enumerate(ids)}
    t, real = contracts(ids, names)
    ages = born()
    real['worth'] = real.bat + real.bowl + SPARE * (real.bf + real.bb)
    past = {(r.cid, r.season): r for r in real.itertuples()}
    t['worth'] = t.bat + t.bowl + SPARE * (t.bf + t.bb)
    t['cut'] = [day(KEPT[s] if k and s in KEPT else AUCTION[s]) for s, k in zip(t.season, t.kept)]
    out = []
    ipl = comps.index('IPL')
    for cut, g in t.groupby('cut'):
        R = {h: rate(a, cut, P, C, h) for h in (2., 5.)}
        year = (a['day'] < cut) & (a['day'] >= cut - 365)
        big = ~np.isin(a['comp'], [ipl, comps.index('SMA')])
        n = lambda who, k: np.bincount(a[who][k], minlength=P)
        use = {'bf1': n('bat', year), 'bb1': n('bowl', year), 'bf1o': n('bat', year & big), 'bb1o': n('bowl', year & big), 'bfs': n('bat', year & (a['comp'] == comps.index('SMA'))), 'bbs': n('bowl', year & (a['comp'] == comps.index('SMA')))}
        before = a['day'] < cut
        first = np.full(P, cut + 0)
        last = np.zeros(P)
        for who in ('bat', 'bowl'):
            np.minimum.at(first, a[who][before], a['day'][before])
            np.maximum.at(last, a[who][before], a['day'][before])
        ever = np.bincount(a['bat'][before], minlength=P) + np.bincount(a['bowl'][before], minlength=P)
        death = lambda who: np.bincount(a[who][before & (a['over'] >= 15)], minlength=P)
        db, dw = death('bat'), death('bowl')
        for r in g.itertuples():
            p = at.get(r.cid)
            x = dict(row=r.Index, seen=0)
            if p is not None and ever[p]:
                x.update(seen=1, abroad=int(abroad[p]), first=(cut - first[p]) / 365.25, idle=(cut - last[p]) / 365.25, ever=int(ever[p]), dbat=int(db[p]), dbowl=int(dw[p]),
                         age=2000 + cut / 365.25 - ages[names[p]][0] if names[p] in ages and ages[names[p]][1] < int(2000 + cut / 365.25) else np.nan, **{k: int(v[p]) for k, v in use.items()})
                for h, (b, w, nb, nw) in R.items():
                    x.update({f'rb{h:.0f}': b[p], f'rw{h:.0f}': w[p], f'nb{h:.0f}': nb[p], f'nw{h:.0f}': nw[p]})
            for back in (1, 2, 3):
                q = past.get((r.cid, r.season - back))
                x.update({f'worth{back}': q.worth if q else 0., f'ibf{back}': q.bf if q else 0, f'ibb{back}': q.bb if q else 0, f'in{back}': int(q is not None)})
            out.append(x)
        print(pd.Timestamp('2000-01-01') + pd.Timedelta(days=cut), len(g), 'men; seen before', sum(z['seen'] for z in out[-len(g):]), flush=True)
    t = t.join(pd.DataFrame(out).set_index('row'))
    t.to_pickle(f'{work}/auction.pkl')
    q = real.groupby('season').worth.sum()
    print('worth a season', q.round(0).to_dict())
    print(t[t.new == 1].groupby('season').agg(n=('cid', 'size'), played=('played', 'mean'), seen=('seen', 'mean'), age=('age', 'count'), abroad=('abroad', 'mean'), worth=('worth', 'mean')).round(2).to_string())
    for y in (2016, 2026):
        g = t[(t.season == y) & (t.nb5 > 200)]
        print(y, 'best bats', g.nlargest(8, 'rb5')[['player', 'rb5']].round(2).values.tolist(), 'best balls', t[(t.season == y) & (t.nw5 > 200)].nlargest(8, 'rw5')[['player', 'rw5']].round(2).values.tolist())


if __name__ == '__main__':
    main(sys.argv[1])
