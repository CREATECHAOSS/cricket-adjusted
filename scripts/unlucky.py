"""The Unluckiest Cricketers: right man, wrong team. Who gave most and won least, and who won most for the least? After wins.py; weekly.

THE RULE, written on 29 December 2026 before any name was looked at.
Nothing here is a new rating. What a man GAVE in a match is Match Winners' figure (scripts/wins.py): how much more likely his side was to win with what he did than
with what a stand-in usually does, batting and bowling together. His WORTH is that per match. His WINNING SHARE is wins plus half his draws and ties, over his
matches with a result or a draw. Men's Tests, ODIs and T20Is between full members, each format apart.
1. WHAT MEN LIKE HIM WIN. A straight line, one a format, of winning share on worth, over everyone with enough matches (40 Tests, 80 ODIs, 40 T20Is), each man counting by
   his matches. GAP: his share less the line's share for his worth. The range on it is the middle 90% when his own matches are dealt again 2,000 times, worth and share together.
2. UNLUCKIEST. The top quarter by worth of the men with enough matches, ranked by the end of the range nearest to no gap: the shortfall we can be surest of. LUCKIEST. The bottom
   quarter by worth, ranked the same way on the other side.
3. HOW MANY CHANCE WOULD MAKE. Keep each man's matches and draws, and let every other match be won by a coin weighted so that the share expected is the line's. How many of
   that quarter would then fall at least as far short as .10 and .15? Set beside how many did. If far more did, it isn't match luck: it's the side a man was born to.
4. BEST IN DEFEAT. The single matches a side lost in which one man gave most, by format.
5. NEVER A WORLD CHAMPION. Over all three formats together, the men who gave most and (a) played in an ODI or T20 World Cup, (b) were never in the eleven for a match of a
   World Cup, T20 World Cup or Test Championship final that their side went on to win, and (c) never played in that format for a side while it held that title.
6. WEAK SIDES. The men who gave most over a whole career in a format, with enough matches, whose winning share was under .40.
WORDS. We never say what would have happened without him or for another side: scripts/without.py tried, and failed. "Unlucky" means only that he won less often than men who
gave as much. A side is made of its men, so a poor side may be why his figures stand out; that is said on the page.
unlucky_check.py works every figure and sentence on the page out again by its own road.

    python scripts/heavy.py --need 1 scripts/unlucky.py      # .refresh/wins -> data/unlucky/page.json, men.json
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import packed  # noqa: E402
import wins  # noqa: E402
from number_pictures import PEACH, SOFT, svg, text  # noqa: E402
from wins_data import linked, names  # noqa: E402

ROOT = HERE.parent
OUT = ROOT / 'data' / 'unlucky'
FMTS = {'TEST': 'TEST', 'ODI': 'ODI', 'T20': 'T20I'}
ENOUGH, LISTED, WEAK, FAR = dict(TEST=40, ODI=80, T20I=40), 20, .40, (.10, .15)
# Titles: format, first day, last day (the final), champions
TITLES = [('ODI', *x.split(None, 2)) for x in '''1975-06-07 1975-06-21 West Indies|1979-06-09 1979-06-23 West Indies|1983-06-09 1983-06-25 India|1987-10-08 1987-11-08 Australia|1992-02-22 1992-03-25 Pakistan
1996-02-14 1996-03-17 Sri Lanka|1999-05-14 1999-06-20 Australia|2003-02-09 2003-03-23 Australia|2007-03-13 2007-04-28 Australia|2011-02-19 2011-04-02 India|2015-02-14 2015-03-29 Australia
2019-05-30 2019-07-14 England|2023-10-05 2023-11-19 Australia'''.replace('\n', '|').split('|')]
TITLES += [('T20I', *x.split(None, 2)) for x in '''2007-09-11 2007-09-24 India|2009-06-05 2009-06-21 Pakistan|2010-04-30 2010-05-16 England|2012-09-18 2012-10-07 West Indies|2014-03-16 2014-04-06 Sri Lanka
2016-03-08 2016-04-03 West Indies|2021-10-17 2021-11-14 Australia|2022-10-16 2022-11-13 England|2024-06-01 2024-06-29 India|2026-02-07 2026-03-08 India'''.replace('\n', '|').split('|')]
TITLES += [('TEST', *x.split(None, 2)) for x in '2021-06-18 2021-06-23 New Zealand|2023-06-07 2023-06-11 Australia|2025-06-11 2025-06-14 South Africa'.split('|')]


def rows(fmt):
    """A row a man a match: what he gave, and how it ended for his side."""
    T = wins.Table(fmt)
    x = wins.per_match(T, wins.value(T))
    x = x[(T.m.comp == FMTS[fmt]).to_numpy()[x.m]]
    res = T.m.res.to_numpy()[x.m]
    x['res'] = np.where(x.side == 0, res, 1 - res)
    for k in ('date', 'venue', 'mk', 't0', 't1'):
        x[k] = T.m[k].to_numpy()[x.m]
    x['foe'] = np.where(x.side == 0, x.t1, x.t0)
    figs = lambda d, cols: d.groupby(['m', 'p'])[cols].sum()
    x = x.join(figs(T.b, ['runs', 'outs']), on=['m', 'p']).join(figs(T.w, ['wkts', 'conc']), on=['m', 'p'])
    x['f'] = FMTS[fmt]
    return x[['f', 'm', 'mk', 'date', 'pid', 'team', 'foe', 'venue', 'res', 'wins', 'keeper', 'runs', 'outs', 'wkts', 'conc']].reset_index(drop=True)


def careers(x):
    g = x.groupby('who')
    c = g.agg(n=('res', 'size'), won=('res', lambda r: int((r == 1).sum())), drew=('res', lambda r: int((r == .5).sum())), gave=('wins', 'sum'), first=('date', 'min'), last=('date', 'max'),
              team=('team', lambda t: t.mode()[0]), keep=('keeper', 'mean'))
    c['worth'], c['share'] = c.gave / c.n, (c.won + c.drew / 2) / c.n
    return c


def line(c, enough):
    d = c[c.n >= enough]
    b, a = np.polyfit(d.worth, d.share, 1, w=np.sqrt(d.n))
    return float(a), float(b)


def spans(x, who, a, b, deals=2000, seed=11):
    """The middle 90% of each man's gap when his matches are dealt again."""
    rng, out = np.random.default_rng(seed), {}
    for p, d in x[x.who.isin(who)].groupby('who', sort=True):
        w = rng.multinomial(len(d), np.full(len(d), 1 / len(d)), deals) / len(d)
        out[p] = np.quantile(w @ d.res.to_numpy() - a - b * (w @ d.wins.to_numpy()), (.05, .95))
    return pd.DataFrame(out, index=['lo', 'hi']).T


def by_chance(d, far, sign, deals=20000, seed=5):
    """How many of these men would be this far from the line if results fell as weighted coins."""
    rng, hit = np.random.default_rng(seed), np.zeros(deals)
    for r in d.itertuples():
        dec = r.n - r.drew
        q = np.clip((r.usual * r.n - r.drew / 2) / dec, .001, .999)
        gap = (rng.binomial(dec, q, deals) + r.drew / 2) / r.n - r.usual
        hit += sign * gap >= far - 1e-9
    return [round(float(hit.mean()), 1), int(np.quantile(hit, .95))]


def champions(x):
    """Who was in a side that won a title, or that held one while he played."""
    out = set()
    for i, (f, first, last, side) in enumerate(TITLES):
        nxt = next((t[2] for t in TITLES[i + 1:] if t[0] == f), '9999')
        d = x[(x.f == f) & (x.team == side)]
        out |= set(d.who[(d.date >= first) & (d.date <= nxt)])
    return out


def build():
    link, called, X, out, people = linked(), names(), [], dict(formats={}), {}
    for fmt, f in FMTS.items():
        x = rows(fmt)
        x['who'] = x.pid.map(lambda p: link.get(p, p))
        X.append(x)
    x = pd.concat(X, ignore_index=True)
    teams = sorted(set(x.team))
    T = {t: i for i, t in enumerate(teams)}
    name = lambda p: called.get(p, p)
    r3 = lambda v: round(float(v), 3) + 0.
    for f in FMTS.values():
        d, enough = x[x.f == f], ENOUGH[f]
        c = careers(d)
        a, b = line(c, enough)
        c['usual'] = a + b * c.worth
        c['gap'] = c.share - c.usual
        c = c[c.n >= LISTED].join(spans(d, c.index[c.n >= LISTED], a, b))
        for p, r in c.iterrows():
            people.setdefault(p, {})[f] = [int(r.n), int(r.won), int(r.drew), r3(r.gave), round(100 * r.lo), round(100 * r.hi), int(r['first'][:4]), int(r['last'][:4]), T[r.team]]
        e = c[c.n >= enough]
        for p, r in e.iterrows():                                                                   # out of 100 men with enough matches, how many gave less a match; and is he a keeper
            people[p][f] += [int(100 * (e.worth < r.worth).mean()), int(r.keep >= .5)]
        low, high = e.worth.quantile([.25, .75])
        top, foot = e[e.worth >= high], e[e.worth <= low]
        lost = d[d.res == 0].sort_values(['wins', 'who'], ascending=[False, True]).head(10)
        out['formats'][f] = dict(
            last=d.date.max(), matches=int(d.mk.nunique()), enough=enough, men=len(e), a=round(a, 5), b=round(b, 5), quarter=len(top),
            unlucky=list(top[top.hi < -.005].sort_values('hi').index[:10]), lucky=list(foot[foot.lo > .005].sort_values('lo', ascending=False).index[:10]),
            chance=dict(unlucky=[[int((-top.gap >= t - 1e-9).sum()), *by_chance(top, t, -1)] for t in FAR], lucky=[[int((foot.gap >= t - 1e-9).sum()), *by_chance(foot, t, 1)] for t in FAR]),
            dots=[[round(1000 * w), round(1000 * s)] for w, s in sorted(zip(e.worth, e.share))],
            weak=list(e[e.share < WEAK].sort_values('gave', ascending=False).index[:10]),
            defeat=[[r.who, name(r.who), T[r.team], T[r.foe], r.date, round(100 * r.wins), *(None if pd.isna(v) else int(v) for v in (r.runs, r.wkts, r.conc))] for r in lost.itertuples()])
    ch, cup = champions(x), {}
    for i, (f, first, last, _) in enumerate(TITLES):
        if f != 'TEST':
            for p in set(x.who[(x.f == f) & (x.date >= first) & (x.date <= last)]):
                cup[p] = cup.get(p, 0) + 1
    g = x.groupby('who').agg(gave=('wins', 'sum'), n=('res', 'size'), won=('res', lambda r: int((r == 1).sum())), team=('team', lambda t: t.mode()[0]), first=('date', 'min'), last=('date', 'max'))
    g = g[[p in cup and p not in ch for p in g.index]].sort_values('gave', ascending=False).head(15)
    out['never'] = [[p, name(p), T[r.team], r3(r.gave), int(r.n), int(r.won), cup[p], int(r['first'][:4]), int(r['last'][:4])] for p, r in g.iterrows()]
    out['last'], out['teams'] = str(x.date.max()), teams
    out['people'] = {p: [name(p), {f: people[p][f] for f in FMTS.values() if f in people[p]}] for p in sorted({p for v in out['formats'].values() for k in ('unlucky', 'lucky', 'weak') for p in v[k]})}
    out['cups'] = max(t[2] for t in TITLES if t[0] != 'TEST')
    OUT.mkdir(parents=True, exist_ok=True)
    order = sorted(people, key=lambda p: -sum(v[3] for v in people[p].values()))
    men = dict(teams=teams, men=[[p, name(p), people[p]] for p in order])
    for k, v in (('page', out), ('men', men)):
        (OUT / f'{k}.json').write_text(json.dumps(v, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
        print(k, (OUT / f'{k}.json').stat().st_size // 1024, 'KB')
    return out


def picture(P):
    """The home page's picture: every Test regular by what he gave and how often he won, with the line, and the unluckiest three named."""
    F, parts = P['formats']['TEST'], []
    X, Y = lambda w: 90 + 820 * (w + 45) / 150, lambda s: 480 - 430 * (s - 200) / 600
    parts.append('<path d="' + ''.join(f'M{X(w):.0f} {Y(s):.0f}h0' for w, s in F['dots'] if -45 <= w <= 105 and 200 <= s <= 800) + f'" stroke="{SOFT}" stroke-width="10" stroke-linecap="round" opacity=".55"/>')
    parts.append(f'<path d="M{X(-40):.0f} {Y(1000 * (F["a"] - .04 * F["b"])):.0f}L{X(95):.0f} {Y(1000 * (F["a"] + .095 * F["b"])):.0f}" stroke="#fff" stroke-width="3" stroke-dasharray="9 8"/>')
    for p in F['unlucky'][:3]:
        name, v = P['people'][p][0], P['people'][p][1]['TEST']
        w, s = 1000 * v[3] / v[0], 1000 * (v[1] + v[2] / 2) / v[0]
        parts.append(f'<circle cx="{X(w):.0f}" cy="{Y(s):.0f}" r="11" fill="{PEACH}"/>' + text(X(w) + 20, Y(s) + 9, name.split()[-1], 26, PEACH))
    parts += [text(90, 522, 'gave less', 24), text(910, 522, 'gave more', 24, anchor='end'), text(90, 48, 'won more', 24)]
    return svg(parts)


if __name__ == '__main__':
    (ROOT / 'data' / 'home' / 'unlucky.svg').write_text(picture(build()), encoding='utf-8', newline='\n')
