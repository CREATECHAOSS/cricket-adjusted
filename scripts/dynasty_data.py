"""The Next Ten Years, the tables: every side's strength at every year-end, the men it had, and how it did in every year. Nothing here looks ahead.

    python scripts/heavy.py --need 2 scripts/dynasty_data.py          # after sides_data.py; writes .refresh/dynasties/*.parquet (git-ignored)

Strengths are Greatest Sides' own (sides.py): the lead a side would have over the average of the eight strongest that day, as a share of a win.

    sides   fmt year side v sd n last   v: strength after the last match of that year, for sides with 20 matches behind them (Tests 10) and one in the last two years
    did     fmt year side o n     how the side did in that year's n matches: its result against each opponent, allowing for the opponent's strength and the ground
    men     fmt year side pid name age share value k1 k3 k5 k10
            share: of the side's matches in the last two years. value: what he adds a match, from the elevens' records, pulled to a newcomer's.
            k: the part of the side's matches he is expected to play that many years on, by Career Forecasts' model learnt up to that year-end
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import careers  # noqa: E402
from career_data import load  # noqa: E402
import sides  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / '.refresh' / 'dynasties'
FROM = {'TEST': 1950, 'ODI': 1977, 'T20I': 2010}
KNOWN = {'TEST': 10, 'ODI': 20, 'T20I': 20}
AHEAD = (1, 3, 5, 10)
RECORD = (12., 4.)                                                                      # matches' worth of a newcomer in every man's record, and the years in which it halves


def ratings(fmt):
    """Greatest Sides' filter over every match, read off at each year-end; and every match's result against what the two strengths said."""
    s = dict(sides.SET[fmt])
    F = sides.Games(fmt)
    lev = sides.eleven(F, *s.pop('elevens'), both=True)[F.on]
    H = F.only()
    S = len(H.teams)
    names = [t.split('|')[1] for t in H.teams]
    usual, count, last, now = np.zeros((S, 5)), np.zeros(S, int), np.full(S, -10 ** 6), [None]
    pre, rows = np.full((H.M, 2), np.nan), []

    def see(i, m, P):
        for j, t in enumerate((H.a[i], H.b[i])):
            if now[0] is not None:
                pre[i, j] = now[0][t]
            usual[t] = np.r_[usual[t, 1:], lev[i, j]] if count[t] else lev[i, j]
            count[t] += 1
            last[t] = H.day[i]
        k = np.flatnonzero((count >= KNOWN[fmt]) & (last > H.day[i] - 730))
        if len(k) < 4:
            return
        u = usual.mean(1)
        v = m[:S] + m[-1] * u
        top = k[np.argsort(-v[k])[:sides.TOP]]
        now[0] = v - v[top].mean()
        if i + 1 == H.M or H.year[i + 1] > H.year[i]:
            W = np.zeros((len(k), len(m)))
            W[np.arange(len(k)), k] = 1
            W[:, top] -= 1 / len(top)
            W[:, -1] = u[k] - u[top].mean()
            for y in range(H.year[i], H.year[i + 1] if i + 1 < H.M else H.year[i] + 1):
                for t, d in zip(k, np.sqrt(np.einsum('ij,jk,ik->i', W, P, W))):
                    rows.append((fmt, y, names[t], now[0][t], d, int(count[t]), sides.day(last[t])))

    mu, _ = sides.kalman(H, lev[:, 0] - lev[:, 1], **s, see=see)
    y = s['w'] * 9 * np.tanh(H.z / 9) + (1 - s['w']) * (H.res - .5)
    e = y - mu
    d = pd.DataFrame(dict(year=np.r_[H.year, H.year], side=[names[t] for t in np.r_[H.a, H.b]], o=np.r_[pre[:, 0] + e, pre[:, 1] - e])).dropna()
    g = d.groupby(['year', 'side']).o.agg(['mean', 'size', 'std']).reset_index().set_axis('year side o n s'.split(), axis=1)
    g.insert(0, 'fmt', fmt)
    return F, H, pd.DataFrame(rows, columns='fmt year side v sd n last'.split()), g


def chances(fmt, years):
    """{(man, year): the part of his side's matches he is expected to play 1, 3, 5, 10 years on}, each year's model learnt from that year and before."""
    c, old = load({'TEST': 'test', 'ODI': 'odi', 'T20I': 't20i'}[fmt]), load('odi') if fmt == 'T20I' else None
    who = [(n, c.teams[t]) for n, t in zip(c.names, c.team[:, -1])] if c.ids is None else c.ids
    out = {}
    for y in years:
        m = careers.Model(c, y, careers.Model(old, y) if old else None)
        o = careers.simulate(m, max(AHEAD), 200, seed=y)
        lv = np.maximum(m.level[m.team[o['who']]], 1)
        for j, p in enumerate(o['who']):
            out[who[p], y] = [round(float(min(o['path']['m'][h - 1][j].mean() / lv[j], 1)), 3) for h in AHEAD]
        print(fmt, y, len(o['who']), flush=True)
    born = {who[p]: c.born[p] for p in range(len(who))}
    return out, born


def men(fmt, F, H, R):
    """Who each side had at each year-end: his share of its matches in two years, his age and what he adds."""
    keep, on = {}, np.flatnonzero(F.on)
    names = [t.split('|')[1] for t in F.teams]
    n, s, when = np.zeros(len(F.pids)), np.zeros(len(F.pids)), np.zeros(len(F.pids))
    K, half = RECORD
    fade, debut = np.log(2) / (half * 365.25), -.02
    recent, on = {}, set(on)
    ends = np.flatnonzero(np.r_[F.year[1:] > F.year[:-1], True])
    ends = dict(zip(ends, F.year[ends]))
    book = R.groupby('year').side.apply(set).to_dict()
    rows = []
    for i in range(F.M):
        t, lev = F.day[i], []
        for p in F.men[i]:
            n[p], s[p], when[p] = n[p] * np.exp(-fade * (t - when[p])), s[p] * np.exp(-fade * (t - when[p])), t
            lev.append(((s[p] + K * debut) / (n[p] + K)).sum())
        for k, p in enumerate(F.men[i]):
            s[p] += F.did[i][k] + lev[1 - k] / max(len(p), 1)
            n[p] += 1
            if i in on:
                recent.setdefault(names[(F.a, F.b)[k][i]], []).append((F.year[i], p))
        if i in ends:
            y = int(ends[i])
            for side in book.get(y, ()):
                g = [p for w, p in recent.get(side, []) if w > y - 2]
                recent[side] = [x for x in recent.get(side, []) if x[0] > y - 2]
                if not g:
                    continue
                q, c = np.unique(np.concatenate(g), return_counts=True)
                f = np.exp(-fade * (t - when[q]))
                for p, a, v in zip(q, c / len(g), (s[q] * f + K * debut) / (n[q] * f + K)):
                    rows.append((fmt, y, side, F.pids[p], round(float(min(a, 1)), 3), float(v)))
    return pd.DataFrame(rows, columns='fmt year side pid share value'.split())


def main(which):
    OUT.mkdir(parents=True, exist_ok=True)
    called = json.loads((sides.DATA / 'names_T20.json').read_text(encoding='utf-8'))
    for fmt in which:
        F, H, R, D = ratings(fmt)
        R = R[R.year >= FROM[fmt]]
        M = men(fmt, F, H, R)
        got, born = chances(fmt, sorted(R.year.unique()))
        key = list(M.pid) if fmt != 'T20I' else [(called.get(p), s) for p, s in zip(M.pid, M.side)]
        M['age'] = [y + 1 - born.get(k, np.nan) for k, y in zip(key, M.year)]
        for j, h in enumerate(AHEAD):
            M[f'k{h}'] = [got[k, y][j] if (k, y) in got else np.nan for k, y in zip(key, M.year)]
        for k, d in (('sides', R), ('did', D), ('men', M)):
            d.to_parquet(OUT / f'{fmt}_{k}.parquet')
        print(fmt, len(R), len(D), len(M), 'no forecast', round(float(np.average(M.k1.isna(), weights=M.share)), 3), 'no age', round(float(np.average(M.age.isna(), weights=M.share)), 3))
        print(R[R.year == R.year.max()].sort_values('v', ascending=False).to_string())


if __name__ == '__main__':
    main(sys.argv[1:] or list(FROM))
