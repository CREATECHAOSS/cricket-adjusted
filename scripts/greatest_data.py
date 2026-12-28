"""Every man's wins split by year, home or away, opponent and occasion, for The Greatest, Your Way. After wins.py; weekly.

    python scripts/heavy.py --need 1.5 scripts/greatest_data.py      # .refresh/greatest/cells.json, data/greatest/check.json, then runs greatest_mixes.js; about two minutes

No new rating. Each match is worth what Match Winners (scripts/wins.py) says it was: how much more likely his side was to win because it had him
and not a stand-in, for his batting and his bowling, against the men of his own time. Here the matches are only sorted:

  home     in his own country (and the Emirates for Pakistan from March 2009 to 2019, when they were its home)
  strong   the other side was, that morning, at least as good as the average of the other sides then playing (Greatest Sides' Elo, from results before the match)
  big      a World Cup, Champions Trophy or T20 World Cup match, a Test Championship final, or the last Test of a series of three or more that was still to be won
  sides    how many sides cricket had, that year and the years beside it: the sides counted by how much they played (1 / the sum of squared shares), against today

CHECK. Matches are split into odd and even ones. Does what a man did in one half say what he did in the other? For his whole career, away from home, against strong
sides and in big matches; and does being BETTER there than elsewhere come back? And how much of his best five years is luck: how far the best five years of the odd
matches fall back in the even matches of the same years. Rises and falls that are real show up in both halves; how big they are, beside the scatter of single
matches, sets PULL: how many matches of his usual level are added to his best five years, and how many of the average man's to his whole career.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import packed  # noqa: E402

ROOT = HERE.parent
OUT, DATA = ROOT / '.refresh' / 'greatest', ROOT / 'data' / 'greatest'
FMTS = {'TEST': 'TEST', 'ODI': 'ODI', 'T20': 'T20I'}
SPAN, LEAST = 5, 10
CUPS = [('1975-06-07', '1975-06-21'), ('1979-06-09', '1979-06-23'), ('1983-06-09', '1983-06-25'), ('1987-10-08', '1987-11-08'), ('1992-02-22', '1992-03-25'), ('1996-02-14', '1996-03-17'),
        ('1998-10-24', '1998-11-01'), ('1999-05-14', '1999-06-20'), ('2000-10-03', '2000-10-15'), ('2002-09-12', '2002-09-30'), ('2003-02-09', '2003-03-23'), ('2004-09-10', '2004-09-25'),
        ('2006-10-07', '2006-11-05'), ('2007-03-13', '2007-04-28'), ('2009-09-22', '2009-10-05'), ('2011-02-19', '2011-04-02'), ('2013-06-06', '2013-06-23'), ('2015-02-14', '2015-03-29'),
        ('2017-06-01', '2017-06-18'), ('2019-05-30', '2019-07-14'), ('2023-10-05', '2023-11-19'), ('2025-02-19', '2025-03-09')]
CUPS20 = [('2007-09-11', '2007-09-24'), ('2009-06-05', '2009-06-21'), ('2010-04-30', '2010-05-16'), ('2012-09-18', '2012-10-07'), ('2014-03-16', '2014-04-06'), ('2016-03-08', '2016-04-03'),
          ('2021-10-17', '2021-11-14'), ('2022-10-16', '2022-11-13'), ('2024-06-01', '2024-06-29'), ('2026-02-07', '2026-03-08')]
FINALS = {'2021-06-18', '2023-06-07', '2025-06-11'}
HOSTS = {'1975': 'England', '1979': 'England', '1983': 'England', '1998': 'Bangladesh', '2000': 'Kenya', '2002': 'Sri Lanka', '2004': 'England', '2006': 'India', '2009': 'South Africa', '2013': 'England', '2017': 'England', '2019': 'England', '2023': 'India'}


def occasions(m, fmt):
    """Which matches are big, and what each was."""
    big = np.zeros(len(m), bool)
    if fmt != 'TEST':
        for a, b in CUPS if fmt == 'ODI' else CUPS20:
            on = m.date.between(a, b).to_numpy().copy()
            if fmt == 'ODI' and a[:4] in HOSTS:
                on &= (m.country == HOSTS[a[:4]]).to_numpy()
            big |= on
        return big
    pair = [' '.join(sorted(t)) + '|' + c for *t, c in zip(m.t0, m.t1, m.country)]
    day = pd.to_datetime(m.date)
    for _, i in m.groupby(pair, sort=False).indices.items():
        i = i[np.argsort(day.to_numpy()[i], kind='stable')]
        cut = np.flatnonzero(np.diff(day.to_numpy()[i]).astype('timedelta64[D]').astype(int) > 60) + 1
        for s in np.split(i, cut):
            if len(s) < 3:
                continue
            lead = sum((m.res.iloc[k] - .5) * 2 * (1 if m.t0.iloc[k] < m.t1.iloc[k] else -1) for k in s[:-1])
            big[s[-1]] = abs(lead) <= 1
    return big | m.date.isin(FINALS).to_numpy() & (m.country == 'England').to_numpy()


def strength(m, fmt):
    """For both sides of each match: is the other one at least the average of all the sides it could have met?"""
    from sides import ELO
    s, r, last = ELO[FMTS[fmt]], {}, {}
    out, day = np.zeros((len(m), 2), bool), pd.to_datetime(m.date).to_numpy().astype('datetime64[D]').astype(int)
    for i in np.lexsort((m.mk, m.date)):
        a, b, land = m.t0.iloc[i], m.t1.iloc[i], m.country.iloc[i]
        for t in (a, b):
            r.setdefault(t, s['new'] if len(r) > 1 else 0.)
            last[t] = day[i]
        for k, (me, he) in enumerate(((a, b), (b, a))):
            out[i, k] = r[he] >= np.mean([v for t, v in r.items() if t != me and last[t] > day[i] - 4 * 365]) - 1e-9
        e = 1 / (1 + 10 ** (-(r[a] - r[b] + s['home'] * ((land == a) * 1 - (land == b) * 1)) / 400))
        r[a] += s['K'] * (m.res.iloc[i] - e)
        r[b] -= s['K'] * (m.res.iloc[i] - e)
    return out


def sides_then(m):
    """Sides counted by how much they played, in the year and the two beside it, against 2024-26."""
    t = pd.concat([pd.DataFrame(dict(y=m.year, t=m[k])) for k in ('t0', 't1')])
    out = {}
    for y in sorted(set(m.year)):
        p = t[(t.y - y).abs() <= 1].t.value_counts(normalize=True)
        out[y] = 1 / (p ** 2).sum()
    now = np.mean([out[y] for y in sorted(out)[-3:]])
    return {int(y): round(min(1., v / now), 3) for y, v in out.items()}, round(float(now), 1)


def rows():
    from wins import Table, per_match, value
    from wins_data import linked, names
    link, called, all_, depth, info = linked(), names(), [], {}, {}
    for fmt, show in FMTS.items():
        T = Table(fmt)
        x = per_match(T, value(T))
        m = T.m.copy()
        on = (m.comp == show).to_numpy()
        i = np.flatnonzero(on)
        big, strong = np.zeros(len(m), bool), np.zeros((len(m), 2), bool)
        s = m.iloc[i].reset_index(drop=True)
        big[i], strong[i] = occasions(s, fmt), strength(s, fmt)
        x = x[on[x.m]]
        k, side = x.m.to_numpy(), x.side.to_numpy()
        land, date = m.country.to_numpy()[k], m.date.to_numpy()[k]
        home = (land == x.team.to_numpy()) | ((x.team == 'Pakistan').to_numpy() & np.isin(land, ['UAE', 'United Arab Emirates']) & (date >= '2009-03') & (date < '2020'))
        res = m.res.to_numpy()[k]
        all_.append(pd.DataFrame(dict(pid=[link.get(p, p) for p in x.pid], f=show, m=k, date=date, year=x.year.to_numpy(), team=x.team.to_numpy(), b=x.b.to_numpy(), w=x.w.to_numpy(),
                                      home=home, strong=strong[k, side], big=big[k], res=np.where(side == 0, res, 1 - res))))
        depth[show], now = sides_then(s)
        info[show] = dict(matches=len(s), big=int(big.sum()), strong=round(float(strong[i].mean()), 3), sides_now=now, last=str(s.date.max()))
        print(show, info[show], 'big by year', s[big[i]].groupby(s.date.str[:4]).size().to_dict(), flush=True)
    return pd.concat(all_, ignore_index=True), called, depth, info


def best(g, at):
    """The best run of SPAN years: start of it. g: rows of one man (year, v)."""
    y = np.arange(g.year.min(), max(g.year.max() - SPAN + 1, g.year.min()) + 1)
    r = [(g.v[(g.year >= a) & (g.year < a + SPAN)].sum()) / (((g.year >= a) & (g.year < a + SPAN)).sum() + at) for a in y]
    return int(y[int(np.argmax(r))])


def halves(x):
    out = {}
    for f, d in x.groupby('f'):
        d = d.sort_values(['pid', 'date', 'm']).copy()
        d['v'], d['half'] = d.b + d.w, d.groupby('pid').cumcount() % 2
        need = 20
        n = d.groupby('pid').v.transform('size')
        d = d[n >= 40]
        r = {}
        for name, on in (('everything', np.ones(len(d), bool)), ('away', ~d.home), ('strong', d.strong), ('big', d.big)):
            q = d[on].groupby(['pid', 'half']).v.agg(['mean', 'size']).unstack()
            q = q[(q['size'].min(axis=1) >= (need if name != 'big' else 5))]
            r[name] = [len(q), round(float(np.corrcoef(q['mean'][0], q['mean'][1])[0, 1]), 2)]
            if name != 'everything':
                o = d[~np.asarray(on)].groupby(['pid', 'half']).v.mean().unstack().reindex(q.index)
                gap = (q['mean'] - o).dropna()
                c = float(np.corrcoef(gap[0], gap[1])[0, 1])
                r[name] += [round(c, 2), round(1.645 / len(gap) ** .5, 2)]
        # the best five years, found in one half and read in the other
        a, b = [], []
        for _, g in d.groupby('pid'):
            for h in (0, 1):
                one, two = g[g.half == h], g[g.half != h]
                s = best(one, 10)
                i, j = one[(one.year >= s) & (one.year < s + SPAN)], two[(two.year >= s) & (two.year < s + SPAN)]
                if len(i) >= 5 and len(j) >= 5 and len(i) < len(one):
                    a.append((i.v.mean() - g.v.mean(), len(i))), b.append(j.v.mean() - g.v.mean())
        a, b = np.array(a), np.array(b)
        # rises and falls that are real: each five years of his career against his usual, in odd matches and in even ones
        e = d[d.groupby('pid').v.transform('size') >= 60].copy()
        e['block'] = (e.year - e.groupby('pid').year.transform('min')) // SPAN
        e['off'] = e.v - e.groupby(['pid', 'half']).v.transform('mean')
        q = e.groupby(['pid', 'block', 'half']).off.agg(['mean', 'size']).unstack()
        q = q[q['size'].min(axis=1) >= 10].dropna()
        w, u, v = q['size'].min(axis=1), q['mean'][0], q['mean'][1]
        real = float((u * v * w).sum() / w.sum())
        r['peak'] = dict(men=len(a) // 2, stood_out=round(float(a[:, 0].mean()), 4), held=round(float(b.mean()), 4), blocks=len(q), repeats=round(float(np.corrcoef(u, v)[0, 1]), 3),
                         by_luck=round(1.645 / len(q) ** .5, 3), pull=int(round(float(e.off.var()) / real)))
        ks = np.arange(0, 400, 5)
        # and his rate over everything, against the average man on this list
        q = d.groupby(['pid', 'half']).v.agg(['mean', 'size']).unstack()
        mid = float(d.v.mean())
        miss = [((q['mean'][1] - mid - (q['mean'][0] - mid) * q['size'][0] / (q['size'][0] + k)) ** 2).mean() for k in ks]
        r['rate'] = dict(men=len(q), pull=int(ks[int(np.argmin(miss))]))
        out[f] = r
        print(f, r, flush=True)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True), DATA.mkdir(parents=True, exist_ok=True)
    x, called, depth, info = rows()
    x.to_parquet(OUT / 'rows.parquet')
    check = halves(x)
    (DATA / 'check.json').write_text(json.dumps(dict(info=info, halves=check, sides=depth), indent=1), encoding='utf-8', newline='\n')
    men = {}
    x['c'] = x.home * 1 + ~x.strong * 2 + ~x.big * 4                                   # 0: away, strong and big; 7: home, weak and ordinary
    for (p, f), d in x.groupby(['pid', 'f'], sort=False):
        if len(d) < LEAST:
            continue
        g = d.groupby(['year', 'c']).agg(n=('b', 'size'), b=('b', 'sum'), w=('w', 'sum')).reset_index()
        v = np.cov(d.b, d.w)
        q = men.setdefault(p, dict(name=called.get(p, p), teams=[], f={}))
        q['teams'] += [t for t in d.team.value_counts().index if t not in q['teams']]
        q['f'][f] = dict(cells=[[int(y), int(c), int(n), round(float(b), 5), round(float(w), 5)] for y, c, n, b, w in g.itertuples(index=False)], var=[float(v[0, 0]), float(v[1, 1]), float(v[0, 1])])
    mean = {f: [round(float(d.b.mean()), 5), round(float(d.w.mean()), 5)] for f, d in x[x.groupby(['pid', 'f']).b.transform('size') >= 40].groupby('f')}
    pub = {p[0]: p[3] for p in packed.load(ROOT / 'data/wins/players.json')['players']}
    wide = [pub[p][f][7] / (1.645 * np.sqrt(sum(c[2] for c in v['cells']) * (v['var'][0] + v['var'][1] + 2 * v['var'][2]))) for p, q in men.items() if p in pub for f, v in q['f'].items() if f in pub[p] and pub[p][f][0] >= 30]
    print('Match Winners’ own ranges against match-to-match scatter alone:', np.quantile(wide, [.1, .5, .9]).round(2))
    off = max(abs(sum(c[3] + c[4] for c in v['cells']) - pub[p][f][5] - pub[p][f][6]) for p, q in men.items() if p in pub for f, v in q['f'].items() if f in pub[p])
    print('furthest from Match Winners’ totals:', round(off, 3), 'wins')
    (OUT / 'cells.json').write_text(json.dumps(dict(men=men, sides=depth, info=info, mean=mean, wide=round(float(np.median(wide)), 3), pull={f: [v['rate']['pull'], v['peak']['pull']] for f, v in check.items()}), ensure_ascii=False), encoding='utf-8')
    print(len(men), 'men;', (OUT / 'cells.json').stat().st_size // 1024, 'KB', flush=True)
    subprocess.run(['node', str(HERE / 'greatest_mixes.js')], check=True)


if __name__ == '__main__':
    main()
