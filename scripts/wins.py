"""Wins: how many more matches a side won because it had a player and not the next man available.

    python scripts/wins_data.py                       # first: the player-by-match tables
    python scripts/heavy.py scripts/wins.py           # writes data/wins/

The sum, for every man in every match:

1. Runs and wickets against the match. In a Test an innings is runs / (the match's runs a wicket) - outs, a spell is wickets - runs / (the
   match's runs a wicket), so both are in wickets. In limited overs both are in runs as a share of the match's usual total. T20s are taken ball by
   ball, against the usual ball of the same over; ODIs from the scorecard, 30% on wickets and 70% on balls, because the balls on file since 2002
   saw next year's results coming no better (wins_check.py) and one sum has to do for a career that began before.
   Added over a side these make its margin, whichever way it won.
2. The other side. Every man has a rating for his career in the format, pulled towards the usual man in his role. A good attack or a good
   order across the match raises what a man's figures were worth. Each time is centred on its own average man: nothing here says
   whether cricket got better (era_ladder.py: scorecards can't).
3. Wins. The straight line between margin and result (win 1, draw or tie 1/2, loss 0): one number a format, and in Tests one that falls as
   the pitch gets flatter, because there a wicket's worth of runs often ends in a draw.
4. The next man. Stand-ins are men who played at most two of their side's last ten matches. What they did, by place in the order (keepers
   apart) and by ball bowled, in each era, is the level a player is held against.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packed  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / '.refresh' / 'wins', ROOT / 'data' / 'wins'
FMTS = ('TEST', 'ODI', 'T20')
# K: how much a rating is pulled to its role's usual (in outs or balls). span: years either side that make "his own time". era: the same for stand-ins.
SET = dict(TEST=dict(K=(8, 15), span=2, era=15, groups=(2, 4, 7, 9)), ODI=dict(K=(80, 100), half=.3, wicket=.5, span=1, era=8, groups=(3, 5, 7, 8)),
           T20=dict(K=(80, 100), half=.2, wicket=.5, span=0, era=4, groups=(3, 5, 7, 8)))
SEEN, STAND = 10, 2                       # a stand-in played at most STAND of his side's last SEEN matches
KEEP = 9                                  # the keeper's own batting group


class Table:
    """One format's matches as arrays. Rows: bat, bowl (an innings or spell), xi (a man in a match)."""

    def __init__(self, fmt, balls=None):
        balls = fmt == 'T20' if balls is None else balls
        m = pd.read_parquet(DATA / f'{fmt}_match.parquet')
        m = m[m.res.notna()].reset_index(drop=True)
        m['year'] = m.date.str[:4].astype(int)
        at = pd.Series(m.index, m.mk)
        x, b, w = (pd.read_parquet(DATA / f'{fmt}_{k}.parquet') for k in ('xi', 'bat', 'bowl'))
        if fmt == 'ODI':
            b[['cost', 'pr', 'pc']], w[['cost', 'pr', 'pc']] = np.nan, np.nan
            if balls:
                B, W = (pd.read_parquet(DATA / f'ODIB_{k}.parquet') for k in ('bat', 'bowl'))
                have = set(B.mk)
                b, w = pd.concat([b[~b.mk.isin(have)], B], ignore_index=True), pd.concat([w[~w.mk.isin(have)], W], ignore_index=True)
        x, b, w = (d[d.mk.isin(at.index)].reset_index(drop=True) for d in (x, b, w))
        more = pd.concat([x[['mk', 'side', 'pid']], b[['mk', 'side', 'pid']], w[['mk', 'side', 'pid']]]).drop_duplicates(['mk', 'pid'])
        x = more.merge(x.drop(columns='side'), on=['mk', 'pid'], how='left').fillna(0)
        for d in (x, b, w):
            d['m'] = d.mk.map(at).astype(int)
            d['side'] = d.side.astype(int)
        # a man is rated apart in each league: the standard differs, and so does the average man he is held against
        comp = m.comp.to_numpy()
        who = pd.concat([d.pid + '|' + comp[d.m] for d in (x, b, w)])
        code, self.key = pd.factorize(who)
        cut = np.cumsum([len(x), len(b)])
        x['p'], b['p'], w['p'] = np.split(code, cut)
        self.fmt, self.balls, self.m, self.x, self.b, self.w = fmt, balls, m, x, b, w
        self.P, self.M = len(self.key), len(m)
        self.team = np.where(np.arange(2) == 0, m.t0.to_numpy()[:, None], m.t1.to_numpy()[:, None])
        self.when = m.comp + ' ' + (m.season if fmt == 'T20' else m.year.astype(str))
        self.wc, wk = pd.factorize(self.when)
        per = pd.DataFrame(dict(comp=[k.split(' ')[0] for k in wk], first=m.groupby(self.wc).year.min().to_numpy()))
        span = SET[fmt]['span']
        self.near = ((per.comp.to_numpy()[:, None] == per.comp.to_numpy()) & (abs(per['first'].to_numpy()[:, None] - per['first'].to_numpy()) <= span)).astype(float)
        if not span:
            self.near = np.eye(len(per))
        self.per, self.era = per, None
        self.order = np.lexsort((m.mk, m.date))
        self.level = np.nan if fmt == 'TEST' else w.pr.sum() / w.balls[w.pr.notna()].sum() * (300 if fmt == 'ODI' else 120) if balls else 1.
        self.roles()
        self.standins()

    def roles(self):
        """Keeper: the man of the eleven who stumps and catches most in his career. Batting group by place, bowling group by share of the balls."""
        x, b, w, cuts = self.x, self.b, self.w, SET[self.fmt]['groups']
        g = x.groupby('pid')
        n, st, ct = g.st.transform('size'), g.st.transform('sum'), g.ct.transform('sum')
        bowled = x.pid.map(w.groupby('pid').balls.sum()).fillna(0) / n
        x['glove'] = np.where(((st >= 1) | (ct / n > 1.4)) & (bowled < 12), (st + .3 * ct + .2) / (n + 3) + 5 * (x.st > 0), 0)
        top = x.groupby(['m', 'side']).glove.transform('max')
        x['keeper'] = (x.glove == top) & (top > 0) & ~x.assign(t=x.glove.eq(top) & (top > 0)).groupby(['m', 'side']).t.cumsum().gt(1)
        code = lambda d: d.m.to_numpy() * self.P + d.p.to_numpy()
        kept = np.isin(code(b), code(x[x.keeper]))
        b['g'] = np.where(kept, KEEP, np.searchsorted(cuts, b.pos))
        b['g'] = np.where(kept & (b.pos > cuts[-1]), KEEP, b.g)
        w['share'] = w.balls / w.groupby(['m', 'side', 'inn']).balls.transform('sum').clip(lower=1)
        # a man's usual role, for the rating to be pulled to
        self.gb = pd.Series(b.g.to_numpy()).groupby(b.p.to_numpy()).agg(lambda s: np.bincount(s).argmax()).reindex(range(self.P), fill_value=0).to_numpy()
        self.gw = np.digitize(np.bincount(w.p, w.share, self.P) / np.maximum(np.bincount(x.p, minlength=self.P), 1), [.05, .12])

    def standins(self):
        """Who had hardly played for the side lately. Only matches already played are looked at, so a man who later became great still counts."""
        x, m = self.x, self.m
        rank = np.empty(self.M, int)
        rank[self.order] = np.arange(self.M)
        x['team'] = self.team[x.m, x.side]
        x['comp'] = m.comp.to_numpy()[x.m]
        x['r'] = rank[x.m]
        games = x[['comp', 'team', 'r']].drop_duplicates().sort_values('r')
        games['n'] = games.groupby(['comp', 'team']).cumcount()
        x['n'] = x.merge(games, on=['comp', 'team', 'r'], how='left').n.to_numpy()
        s = x.sort_values('r')
        last = np.zeros(len(s), int)
        for _, i in s.groupby(['p', 'team'], sort=False).indices.items():
            n = s.n.to_numpy()[i]
            last[i] = np.arange(len(i)) - np.searchsorted(n, n - SEEN)
        x['lately'] = pd.Series(last, s.index)
        x['stand'] = (x.lately <= STAND) & (x.n >= SEEN)
        at = pd.Series(x.stand.to_numpy(), x.m * self.P + x.p)
        for d in (self.b, self.w):
            d['stand'] = at.reindex(d.m * self.P + d.p).to_numpy()


def value(T, weight=None, price=None, turns=6):
    """Every row's worth, in matches won against an average man, and the level of the next man. weight: matches counted 0, 1, 2... times
    (0 leaves a match out of everything fitted, for the tests on years not seen and for the ranges). price: the same for the price of a win only."""
    b, w, S, M, P = T.b, T.w, SET[T.fmt], T.M, T.P
    wt = np.ones(M) if weight is None else weight.astype(float)
    bm, wm, bs, ws, bp, wp = (d.to_numpy() for d in (b.m, w.m, b.side, w.side, b.p, w.p))
    wb, ww = wt[bm], wt[wm]
    add = lambda i, v, n: np.bincount(i, v, n)
    runs, outs, conc, wkts, bb, wbls = (d.to_numpy(float) for d in (b.runs, b.outs, w.conc, w.wkts, b.balls.fillna(0), w.balls))
    near, wc = T.near, T.wc
    C = len(near)
    if weight is not None:                                                                # a season with nothing counted near it borrows the last one before it
        there, comp, first = near @ add(wc, wt, C) > 0, T.per.comp.to_numpy(), T.per['first'].to_numpy()
        near = near.copy()
        for c in np.flatnonzero(~there):
            old = [i for i in np.flatnonzero(there) if comp[i] == comp[c]] or list(np.flatnonzero(there))
            near[c] = near[min(old, key=lambda i: (abs(first[i] - first[c]), i))]
    roll = lambda i, v: near @ add(wc[i], v, C)
    if T.fmt == 'TEST':
        lb, lw = roll(bm, runs * wb) / np.maximum(roll(bm, outs * wb), 1), roll(wm, conc * ww) / np.maximum(roll(wm, wkts * ww), 1)
        # innings: the fourth is harder than the first, by an amount that changed over the years
        yr = T.per['first'].to_numpy()
        wide = (abs(yr[:, None] - yr) <= 15).astype(float)
        ib, iw = b.inn.to_numpy().clip(1, 4) - 1, w.inn.to_numpy().clip(1, 4) - 1
        by = lambda i, k, v: wide @ add(wc[i] * 4 + k, v, C * 4).reshape(C, 4)
        f = (by(bm, ib, runs * wb) + 600) / (by(bm, ib, outs * wb) + 600 / np.maximum(lb, 1)[:, None])
        f = f / np.maximum(lb, 1)[:, None]
        fb, fw = f[wc[bm], ib], f[wc[wm], iw]
        lv = (add(bm, runs / fb, M) + 8 * lb[wc]) / (add(bm, outs, M) + 8)                 # the match's runs a wicket
        k = (lw / np.maximum(lb, 1))[wc]
        ub, uw = runs / (lv[bm] * fb) - outs, wkts - conc / (lv[wm] * k[wm] * fw)
        nb, nw = (runs / (lv[bm] * fb) + outs) / 2, (wkts + conc / (lv[wm] * k[wm] * fw)) / 2
        env = np.log(lv / 30).clip(-.6, .6)
    else:
        full = 300 if T.fmt == 'ODI' else 120
        tot, n, o = add(wm, conc, M), add(wm, wbls, M), add(bm, outs, M)
        usual = roll(wm, conc * ww) / np.maximum(roll(wm, wbls * ww), 1)
        rate = (tot + full / 2 * usual[wc]) / (n + full / 2)                               # the match's runs a ball
        T.par = par = rate * full
        A, h = (tot + 5 * (30 if T.fmt == 'ODI' else 24)) / (o + 5), S.get('half', .5)
        if T.fmt == 'ODI':
            ball_b, ball_w = b.cost.notna().to_numpy(), w.cost.notna().to_numpy()
        else:
            ball_b, ball_w = np.full(len(b), T.balls), np.full(len(w), T.balls)
        kb, kw = par[bm] / T.level, par[wm] / T.level
        worth = lambda d: (S['wicket'] * (d.cost - d.pc) + d.pr).fillna(0).to_numpy()          # the runs a usual man makes, or gives, with the same balls and wickets
        ub = np.where(ball_b, runs - kb * worth(b), runs - h * outs * A[bm] - (1 - h) * bb * rate[bm]) / par[bm]
        uw = np.where(ball_w, kw * worth(w) - conc, h * wkts * A[wm] + (1 - h) * wbls * rate[wm] - conc) / par[wm]
        nb, nw = bb, wbls
        env = np.zeros(M)
    gb, gw, Kb, Kw = T.gb, T.gw, *S['K']
    rb, rw = np.zeros(P), np.zeros(P)
    cb, cw = np.zeros(C), np.zeros(C)
    kinds = np.zeros(C, int) if T.fmt != 'ODI' else None
    side_b, side_w = 2 * bm + bs, 2 * wm + ws

    def usual_of(v, n, i, p, g, w_, K):
        """Career rate a unit, pulled to the usual man of the role."""
        a, c = add(p, v * w_, P), add(p, n * w_, P)
        t, d = add(g, a, 20), np.maximum(add(g, c, 20), 1e-9)
        return (a + K * (t / d)[g]) / (c + K)
    nbs, nws = np.maximum(add(side_b, nb, 2 * M), 1e-9), np.maximum(add(side_w, nw, 2 * M), 1e-9)
    for _ in range(turns):
        order, attack = add(side_b, nb * rb[bp], 2 * M) / nbs, add(side_w, nw * rw[wp], 2 * M) / nws       # each side's batting and bowling
        c = ((order[::2] + order[1::2]) - (attack[::2] + attack[1::2])) / 2                                # what that did to the match's level
        vb = ub + nb * (attack[side_b ^ 1] + c[bm])
        vw = uw + nw * (order[side_w ^ 1] - c[wm])
        cb, cw = roll(bm, vb * wb) / np.maximum(roll(bm, nb * wb), 1e-9), roll(wm, vw * ww) / np.maximum(roll(wm, nw * ww), 1e-9)
        vb, vw = vb - nb * cb[wc[bm]], vw - nw * cw[wc[wm]]                                                # his own time's average man is 0
        rb, rw = usual_of(vb, nb, bm, bp, gb, wb, Kb), usual_of(vw, nw, wm, wp, gw, ww, Kw)
    # margin -> result
    pw = wt if price is None else price.astype(float)
    res = T.m.res.to_numpy() - .5
    z = (add(bm, np.where(bs == 0, ub, -ub), M) + add(wm, np.where(ws == 0, uw, -uw), M)) / 2      # each side's sum is the margin, so halve the two
    if T.fmt == 'TEST':
        X = np.c_[z, z * env]
        a = np.linalg.solve((X * pw[:, None]).T @ X, (X * pw[:, None]).T @ res)
        s = a[0] + a[1] * env
    else:
        cc, _ = pd.factorize(T.m.comp)
        num, den = add(cc, pw * z * res, cc.max() + 1), add(cc, pw * z * z, cc.max() + 1)
        a = (num + 200 * (num.sum() / den.sum()) * den.sum() / pw.sum()) / (den + 200 * den.sum() / pw.sum())
        s = a[cc]
    # the next man: stand-ins' worth an innings by place, and a ball by how much they bowl
    yr = T.per['first'].to_numpy()
    same = T.per.comp.to_numpy()[:, None] == T.per.comp.to_numpy()
    era = same * np.exp(-((yr[:, None] - yr) / S['era']) ** 2)
    sb, sw = b.stand.to_numpy(), w.stand.to_numpy() & (w.share.to_numpy() >= .1)
    g = b.g.to_numpy()

    def level(i, k, v, n, w_, on, prior):
        G = k.max() + 1
        a, c = add(k[on], (v * w_)[on], G), add(k[on], (n * w_)[on], G)
        base = a / np.maximum(c, 1e-9)
        A_, C_ = era @ add(wc[i[on]] * G + k[on], (v * w_)[on], C * G).reshape(C, G), era @ add(wc[i[on]] * G + k[on], (n * w_)[on], C * G).reshape(C, G)
        return (A_ + prior * base) / (C_ + prior), base
    one = np.ones(len(b))
    lb_, base_b = level(bm, g, vb, one, wb, sb, 60)
    lw_, base_w = level(wm, np.zeros(len(w), int), vw, wbls, ww, sw, 60 * (120 if T.fmt == 'TEST' else 50 if T.fmt == 'ODI' else 22))
    return dict(vb=vb * s[bm], vw=vw * s[wm], ub=ub * s[bm], uw=uw * s[wm], nextb=lb_[wc[bm], g] * s[bm], nextw=lw_[wc[wm], 0] * wbls * s[wm], z=z * s, slope=a, s=s,
                order=order, attack=attack, rb=rb, rw=rw, base_b=base_b, base_w=base_w, level_b=lb_, level_w=lw_)


def per_match(T, V):
    """One row a man a match: batting and bowling wins against the average man (ab, aw) and over the next man (b, w)."""
    x = T.x[['m', 'side', 'pid', 'p', 'team', 'comp', 'keeper', 'stand', 'lately', 'ct', 'st', 'ro']].copy()
    key = x.m.to_numpy() * T.P + x.p.to_numpy()
    for name, d, v, base in (('b', T.b, V['vb'], V['nextb']), ('w', T.w, V['vw'], V['nextw'])):
        k = d.m.to_numpy() * T.P + d.p.to_numpy()
        a = pd.DataFrame(dict(a=v, r=v - base)).groupby(k).sum().reindex(key).fillna(0)
        x['a' + name], x[name] = a.a.to_numpy(), a.r.to_numpy()
    x['year'], x['season'] = T.m.year.to_numpy()[x.m], T.m.season.to_numpy()[x.m]
    x['wins'] = x.b + x.w
    return x


def own_next(T, x, k=60, width=4, before=False):
    """What stand-ins did for this side about that year, over the level of stand-ins everywhere, for each row: a strong side has better men waiting.
    before: from the side's earlier matches only, so that a match has no say in its own test."""
    side = pd.factorize(x.comp + '|' + x.team)[0]
    y, w, stand = x.year.to_numpy(), x.wins.to_numpy(), x.stand.to_numpy()
    if before:
        rank = np.empty(T.M, int)
        rank[T.order] = np.arange(T.M)
        day = pd.to_datetime(T.m.date).to_numpy().astype('datetime64[D]').astype(int) / 365.25
        cells = pd.DataFrame(dict(side=side, m=x.m.to_numpy(), w=w * stand, n=stand * 1.)).groupby(['side', 'm'])[['w', 'n']].sum().reset_index()
        cells = cells.assign(r=rank[cells.m], day=day[cells.m]).sort_values(['side', 'r'])
        out, S, C, was, at = np.zeros(len(cells)), 0., 0., None, 0.
        for i, (t, w_, n_, d) in enumerate(zip(cells.side, cells.w, cells.n, cells.day)):
            if t != was:
                S, C, was, at = 0., 0., t, d
            f = np.exp(-(d - at) / width)
            S, C, at = S * f, C * f, d
            out[i] = S / (C + k)
            S, C = S + w_, C + n_
        return pd.Series(out, cells.side * T.M + cells.m).reindex(side * T.M + x.m.to_numpy()).to_numpy()
    y0, Y, n = y.min(), y.max() - y.min() + 1, side.max() + 1
    cell = side * Y + y - y0
    s, c = (np.bincount(cell[stand], v[stand], n * Y).reshape(n, Y) for v in (w, np.ones(len(w))))
    g = np.exp(-(np.subtract.outer(np.arange(Y), np.arange(Y)) / width) ** 2)
    S, C = (s @ g).ravel()[cell], (c @ g).ravel()[cell]
    return S / (C + k)


SHOW = dict(TEST='TEST', ODI='ODI', T20='T20I')        # what is published; the T20 leagues failed the forecast test (wins_check.py)
LEAST, DEALS = 10, 300                                 # matches in a format before a man is listed; times the matches are dealt again for the ranges


def ranges(T, x, deals=DEALS, seed=7):
    """Half the width of the 90% range of each man's career wins: every match dealt again 0, 1, 2... times, everything fitted afresh, and his
    total put back to the matches he played."""
    rng = np.random.default_rng(seed)
    n = np.bincount(x.p, minlength=T.P)
    out = np.zeros((deals, T.P), 'float32')
    for d in range(deals):
        w = rng.poisson(1, T.M)
        V = value(T, w)
        got = np.bincount(T.b.p, (V['vb'] - V['nextb']) * w[T.b.m], T.P) + np.bincount(T.w.p, (V['vw'] - V['nextw']) * w[T.w.m], T.P)
        out[d] = got * n / np.maximum(np.bincount(x.p, w[x.m], T.P), 1)
    lo, hi = np.quantile(out, [.05, .95], axis=0)
    return (hi - lo) / 2


def export(names, link, deals=DEALS):
    who = lambda pid: link.get(pid, pid)                                                           # one man, one number: a newcomer's ODIs carry Cricsheet's until he is in the Test file
    people, years, meta, teams = {}, {}, {}, []
    for fmt, show in SHOW.items():
        T = Table(fmt)
        V = value(T)
        x = per_match(T, V)
        x['own'] = x.wins - own_next(T, x)
        half = ranges(T, x, deals)
        on = (T.m.comp == show).to_numpy()
        x = x[on[x.m]].copy()
        res = T.m.res.to_numpy()[x.m]
        x['res'] = np.where(x.side == 0, res, 1 - res)
        x['won'], x['drew'], x['lost'] = x.res == 1, x.res == .5, np.where(x.res == 0, x.wins, 0)
        g = x.groupby('p')
        n = g.m.transform('size')
        noise = ((x.wins - g.wins.transform('mean')) ** 2).sum() / (len(x) - x.p.nunique())
        spread = np.sqrt((g.wins.var(ddof=0) * g.size() + 20 * noise) / (g.size() + 20))       # how much one match of his swings, for the ranges of a season
        side = 2 * x.m + x.side
        nobody = -(np.bincount(2 * T.b.m + T.b.side, V['nextb'], 2 * T.M) + np.bincount(2 * T.w.m + T.w.side, V['nextw'], 2 * T.M))
        per = pd.Series(T.m.year[on])
        meta[show] = dict(matches=int(on.sum()), first=str(T.m.date[on].min()), last=str(T.m.date[on].max()), stand_ins=round(float(.5 - nobody.reshape(-1, 2)[on].mean()), 3),
                          stand_in_share=round(float(x.stand.mean()), 3), price=[round(float(v), 4) for v in np.atleast_1d(V['slope'])[:2]] if fmt == 'TEST' else round(float(V['s'][on][0]), 4))
        if fmt == 'TEST':                                                                          # what 30 runs are worth when wickets cost 20, 30 and 45 runs
            meta[show]['by_pitch'] = {k: round(float(V['slope'][0] + V['slope'][1] * np.log(k / 30)) * 30 / k, 4) for k in (20, 30, 45)}
        tot = pd.DataFrame(dict(runs=T.b.groupby('p').runs.sum(), outs=T.b.groupby('p').outs.sum(), balls=T.b.balls.fillna(0).groupby(T.b.p).sum(), place=T.b.groupby('p').pos.median(),
                                conc=T.w.groupby('p').conc.sum(), wkts=T.w.groupby('p').wkts.sum(), sent=T.w.groupby('p').balls.sum())).fillna(0)
        c = g.agg(pid=('pid', 'first'), n=('m', 'size'), first=('year', 'min'), last=('year', 'max'), won=('won', 'sum'), drew=('drew', 'sum'), bat=('b', 'sum'), bowl=('w', 'sum'), own=('own', 'sum'),
                  lost=('lost', 'sum'), keep=('keeper', 'mean'), ct=('ct', 'sum'), st=('st', 'sum')).join(tot).fillna(0)
        c['half'], c['swing'] = half[c.index], spread
        main = x.groupby(['p', 'team']).size().reset_index(name='k').sort_values('k', ascending=False)
        side_of = main.groupby('p').team.agg(list)
        y = x.groupby(['p', 'year']).agg(n=('m', 'size'), won=('won', 'sum'), drew=('drew', 'sum'), bat=('b', 'sum'), bowl=('w', 'sum'), own=('own', 'sum'), lost=('lost', 'sum'))
        y = y.round(3).reset_index()
        for t in sorted(set(x.team)):
            if t not in teams:
                teams.append(t)
        for p, r in c[c.n >= LEAST].iterrows():
            q = people.setdefault(who(r.pid), dict(name=names.get(who(r.pid), names.get(r.pid, r.pid)), teams=[], f={}))
            q['teams'] += [i for i in (teams.index(t) for t in side_of[p]) if i not in q['teams']]
            ints = [int(r[k]) for k in ('n', 'first', 'last', 'won', 'drew')]
            q['f'][show] = ints + [round(float(r[k]), 2) for k in ('bat', 'bowl', 'half', 'own', 'lost')] + [int(r.runs), int(r.outs), int(r.balls), int(r.place), int(r.conc), int(r.wkts), int(r.sent), round(float(r.keep), 2), int(r.ct), int(r.st), round(float(r.swing), 4)]
        listed = dict(zip(c.index[c.n >= LEAST], c.pid[c.n >= LEAST].map(who)))
        for r in y[y.p.isin(listed)].itertuples(index=False):
            years.setdefault(listed[r.p], {}).setdefault(show, []).append([int(r.year), int(r.n), int(r.won), int(r.drew), r.bat, r.bowl, r.own, r.lost])
        print(show, meta[show], 'men', len(listed), flush=True)
    order = sorted(people, key=lambda p: -sum(f[5] + f[6] for f in people[p]['f'].values()))
    OUT.mkdir(parents=True, exist_ok=True)
    clean = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':')).replace('-0.0,', '0,').replace('-0.0]', '0]')
    head = dict(script='scripts/wins.py', least=LEAST, deals=deals, formats=meta)
    cols = 'n first last won drew bat bowl half own lost runs outs balls place conc wkts sent keep ct st swing'.split()
    for name, d in (('players', dict(meta=head, teams=teams, cols=cols, players=[[p, people[p]['name'], people[p]['teams'], people[p]['f']] for p in order])),
                    ('years', dict(cols='year n won drew bat bowl own lost'.split(), players=[years[p] for p in order]))):
        packed.save(OUT / f'{name}.json', json.loads(clean(d)))
        print(name, len(order), 'men', (OUT / f'{name}.json').stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    from wins_data import linked, names
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--deals', type=int, default=DEALS)
    export(names(), linked(), ap.parse_args().deals)
