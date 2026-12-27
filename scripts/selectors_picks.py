"""The Selectors: every eleven beside the men who could have played instead.

    python scripts/heavy.py scripts/selectors_picks.py build     # the pool for every match since 1990: .refresh/selectors/pool.parquet
    python scripts/heavy.py scripts/selectors_picks.py look      # years up to 2014
"""
import argparse
from collections import defaultdict

import numpy as np
import pandas as pd

from cricsheet_io import FULL_MEMBERS
from selectors_model import CRAFTS, FMTS, HELD, MEMORY, RIDGE, START, WORK, design, everything, features, fit, lessons

HOME = dict(SMA='India', NTB='England', BBL='Australia', BPL='Bangladesh', CPL='West Indies', LPL='Sri Lanka', PSL='Pakistan', SAT='South Africa', IPL='India')
PLAIN = ('bowl',)                                              # the model did not clearly beat the simple rule for bowling in any format after 2015, so bowling uses the simple rule
SPELL = dict(TEST=5, ODI=10, T20I=10)                          # matches missed in a row that count as being left out


def homes(apps, associate=()):
    """Country of every man: the one he has played for, or for the uncapped the home of the domestic league he has played most in,
    unless he has played for an associate country."""
    cap = apps[(apps.fmt != 'LEAGUE') & apps.team.isin(FULL_MEMBERS)].drop_duplicates('pid', keep='last').set_index('pid').team
    lg = apps[apps.comp.isin(HOME)]
    n = lg.groupby(['pid', 'comp']).size().rename('n').reset_index()
    n['n'] += n.comp.eq('SMA') * 1000 - n.comp.eq('IPL') * .5     # only Indians play the Syed Mushtaq Ali Trophy
    guess = n.sort_values('n').drop_duplicates('pid', keep='last').set_index('pid').comp.map(HOME)
    return cap, guess.drop(guess.index.intersection(list(associate)))


def pool(apps, last, associate=()):
    """Each side since 1990, and the men left out: capped in that format in the last three years, in any in the last two, or 20 league matches in two years."""
    apps = apps.sort_values('date', kind='stable')
    cap, guess = homes(apps, associate)
    when = lambda d: {p: np.sort(g) for p, g in d.assign(d=pd.to_datetime(d.date).to_numpy().astype('datetime64[D]').astype(int)).groupby('pid').d.agg(list).items()}
    days, lgd = when(apps), when(apps[apps.fmt == 'LEAGUE'])
    club = defaultdict(list)
    for p in lgd:
        club[cap.get(p) or guess.get(p)].append(p)
    out = []
    for team, g in apps[(apps.fmt != 'LEAGUE') & apps.team.isin(FULL_MEMBERS)].groupby('team'):
        seen, any_ = defaultdict(dict), {}
        for (date, fmt, opp), xi in g.groupby(['date', 'fmt', 'opp'], sort=True):
            D, xi = int(np.datetime64(date).astype(int)), set(xi.pid)
            if date >= '1990' and date <= last:
                men = {p for p, d in seen[fmt].items() if D - d <= 1096} | {p for p, d in any_.items() if D - d <= 731}
                if fmt == 'T20I':
                    men |= {p for p in club[team] if np.searchsorted(lgd[p], D) - np.searchsorted(lgd[p], D - 731) >= 20}
                for p in men | xi:
                    a = days[p]
                    i, j = np.searchsorted(a, D), np.searchsorted(a, D, 'right')
                    out.append((fmt, team, date, opp, p, p in xi, D - a[i - 1] if i else 9999, a[j] - D if j < len(a) else 9999, p in seen[fmt], p in any_))
            for p in xi:
                seen[fmt][p] = any_[p] = D
    return pd.DataFrame(out, columns=['fmt', 'team', 'date', 'opp', 'pid', 'picked', 'since', 'until', 'capped', 'capped_any'])


def project(P, fmt, perf, st, people, usage, first, last, simple=()):
    """What each man in P (rows of one format) was likely to be worth if picked, with every year fitted on the years before it."""
    y0 = P.date.str[:4].astype(int).to_numpy()
    for craft in CRAFTS:
        x, f = lessons(perf, fmt, craft, st[craft], people, usage)
        X = design(f, fmt)[0 if craft in simple else 1]
        Q = design(features(P, st[craft], people, usage), fmt)[0 if craft in simple else 1]
        y, year, out = x[craft].to_numpy(float), x.date.str[:4].astype(int).to_numpy(), np.full(len(P), np.nan)
        top = np.quantile(np.abs(y[year < HELD]), .995)
        for Y in range(first, last + 1):
            old, now = year < Y, y0 == Y
            if now.any() and old.sum() > 300:
                out[now] = fit(X[old], np.clip(y[old], -top, top), .5 ** ((Y - year[old]) / MEMORY), 1 if craft in simple else RIDGE)(Q[now])
        P[craft] = out
    return P


def roles(P, usage, people, keepers):
    P['day'], P['row'] = pd.to_datetime(P.date), np.arange(len(P))
    P = pd.merge_asof(P.sort_values('day', kind='stable'), usage[['pid', 'day', 'bowls', 'bats']], on='day', by='pid', allow_exact_matches=False)
    k = keepers.assign(day=pd.to_datetime(keepers.date), kept=pd.to_datetime(keepers.date))[['pid', 'day', 'kept']].sort_values('day')
    P = pd.merge_asof(P, k, on='day', by='pid', allow_exact_matches=False).sort_values('row').reset_index(drop=True)
    P[['bowls', 'bats']] = P[['bowls', 'bats']].fillna(0)
    who = people.set_index('pid')
    text = P.pid.map(who.bowls).fillna('').str.lower()
    spin = P.pid.map(who['style']).eq('Spin') | (P.pid.map(who['style']).isna() & text.str.contains('break|spin|orthodox|googly|chinaman|slow'))
    P['role'] = np.select([(P.day - P.kept).dt.days <= 1461, P.bowls < .4, P.bat >= 0], ['keeper', 'batter', 'all-rounder'], np.where(spin, 'spinner', 'fast bowler'))
    P['worth'] = P.bat * P.bats + np.where(P.role.isin(['keeper', 'batter']), 0, P.bowl)
    return P.drop(columns=['row', 'kept'])


def against(P):
    """Like for like in each match: the worst-projected man picked in a role beside the best-projected man left out of it, then the next two."""
    k = ['fmt', 'team', 'date', 'opp', 'role']
    fit_ = P[P.picked | (P.since <= 60) & (P.until <= 60)].copy()      # left out, but on a field somewhere within two months before and after
    fit_['place'] = fit_.assign(v=np.where(fit_.picked, fit_.worth, -fit_.worth)).groupby(k + ['picked'], sort=False).v.rank(method='first').astype(int)
    a, b = fit_[fit_.picked], fit_[~fit_.picked]
    m = a.merge(b[k + ['place', 'pid', 'worth', 'capped']], on=k + ['place'], suffixes=('', '_out'))
    m['margin'] = m.worth_out - m.worth
    return m


def spells(P):
    """Every time a man who had just played was left out for five Tests (ten one-dayers or T20s) or more, or for good: what was expected of him on the day, and what came next."""
    games = P[['fmt', 'team', 'date', 'opp']].drop_duplicates().sort_values(['fmt', 'team', 'date'])
    games['no'] = games.groupby(['fmt', 'team']).cumcount()
    games['of'] = games.groupby(['fmt', 'team']).no.transform('max')
    x = P[P.picked].merge(games, on=['fmt', 'team', 'date', 'opp']).sort_values(['fmt', 'team', 'pid', 'no'])
    k = ['fmt', 'team', 'pid']
    x['next'] = x.groupby(k).no.shift(-1)
    x['missed'] = x.next.fillna(x.of + 1) - x.no - 1
    x['played'] = x.groupby(k).cumcount() + 1
    out = x[x.missed >= x.fmt.map(SPELL)][k + ['no', 'next', 'missed', 'played']].rename(columns=dict(no='last'))
    out['no'] = out['last'] + 1
    left = P[~P.picked].merge(games, on=['fmt', 'team', 'date', 'opp'])
    out = out.merge(left[k + ['no', 'date', 'role', 'worth', 'since', 'until']], on=k + ['no'])
    side = P[P.picked].merge(games, on=['fmt', 'team', 'date', 'opp'])
    low = side.sort_values('worth', kind='stable').groupby(['fmt', 'team', 'no', 'role']).agg(instead=('pid', 'first'), instead_worth=('worth', 'first'), had=('pid', 'size')).reset_index()
    out = out.merge(low, how='left', on=['fmt', 'team', 'no', 'role'])
    out['margin'] = out.worth - out.instead_worth
    did = {q: (g.no.to_numpy(), g.did.to_numpy()) for q, g in x.groupby(k)}

    def after(r, who, start, n=10):
        a = did.get((r.fmt, r.team, who))
        if a is None or start != start:
            return np.nan, 0
        i = np.searchsorted(a[0], start)
        return (a[1][i:i + n].mean(), len(a[1][i:i + n])) if i < len(a[0]) else (np.nan, 0)
    out[['back', 'back_n']] = [after(r, r.pid, r.next) for r in out.itertuples()]
    out[['stead', 'stead_n']] = [after(r, r.instead, r.no) for r in out.itertuples()]
    return out


def main():
    a = argparse.ArgumentParser()
    a.add_argument('do', choices=['build', 'look'])
    o = a.parse_args()
    if o.do == 'build':
        perf, people, usage, st = everything()
        apps = pd.read_parquet(WORK / 'apps.parquet')
        P = pool(apps, '2026-12-31', people.pid[people.associate.notna()])
        keepers = pd.read_parquet(WORK / 'stumpings.parquet')
        done = [roles(project(P[P.fmt == f].reset_index(drop=True), f, perf, st, people, usage, max(1990, START[f]), 2026, PLAIN), usage, people, keepers) for f in FMTS]
        P = pd.concat(done, ignore_index=True)
        real = perf[perf.fmt.isin(FMTS)].groupby(['fmt', 'pid', 'date'])[['bat', 'bowl']].sum(min_count=1).rename(columns=dict(bat='did_bat', bowl='did_bowl')).reset_index()
        P = P.merge(real, how='left', on=['fmt', 'pid', 'date'])
        P.loc[~P.picked, ['did_bat', 'did_bowl']] = np.nan
        P['did'] = P.did_bat.fillna(0) + np.where(P.role.isin(['keeper', 'batter']), 0, P.did_bowl.fillna(0))
        P.to_parquet(WORK / 'pool.parquet')
        print(len(P), 'rows;', P.groupby('fmt').picked.agg(['size', 'sum']).to_string())
        return
    P = pd.read_parquet(WORK / 'pool.parquet')
    P = P[P.date < str(HELD)]                                    # the rest stays shut
    P = P[P.worth.notna()]
    names = pd.read_parquet(WORK / 'people.parquet').set_index('pid').name
    for f in FMTS:
        p = P[P.fmt == f]
        q = p[p.picked]
        print(f, 'picked', len(q), 'slope of what they did on what was expected', round(np.polyfit(q.worth, q.did, 1)[0], 2), 'mean gap', round((q.did - q.worth).mean(), 2))
        print(q.groupby('role').agg(n=('worth', 'size'), expected=('worth', 'mean'), did=('did', 'mean')).round(1).to_string())
        m = against(p)
        m['gap'] = pd.cut(m.margin, [-999, -10, -5, 0, 5, 10, 999] if f == 'TEST' else [-999, -4, -2, 0, 2, 4, 999] if f == 'ODI' else [-999, -2, -1, 0, 1, 2, 999])
        print(m.groupby('gap', observed=True).agg(n=('margin', 'size'), margin=('margin', 'mean'), kept=('worth', 'mean'), did=('did', 'mean')).round(2).to_string())
    s = spells(P)
    s['numbers'] = np.where(s.margin > 0, 'better than the man kept', np.where(s.margin <= 0, 'worse', 'no like in the side'))
    for f in FMTS:
        q = s[s.fmt == f]
        print(f, 'left out', len(q), 'came back', round(q.next.notna().mean(), 2), '; both have later matches', (q.back.notna() & q.stead.notna()).sum())
        g = q[q.back.notna()]
        print(g.groupby('numbers').agg(n=('worth', 'size'), expected=('worth', 'mean'), back=('back', 'mean'), instead=('instead_worth', 'mean'), instead_did=('stead', 'mean')).round(2).to_string())
        print(q.groupby('numbers').next.agg(lambda v: v.notna().mean()).round(2).to_dict(), 'share recalled')


if __name__ == '__main__':
    main()
