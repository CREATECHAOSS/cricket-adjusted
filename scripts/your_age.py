"""At Your Age: what cricketers had done when they were exactly as old as the reader. After wins.py; weekly.

    python scripts/heavy.py --need 1 scripts/your_age.py       # .refresh/wins and the birth dates -> data/your-age/men.json, greats.json

THE RULES, written on 29 December 2026 before the page was made. It counts; nothing is forecast.
Matches    men's Tests, ODIs and T20Is between full members, from Match Winners' tables. An age is the number of days from a man's birth to the day the match began.
Birth dates    data/baselines/selectors_people.zip (Cricinfo's, from the two archives), then data/scout/ages.csv. The full date or nothing: a man without one is left out and counted.
Started, finished    his first and last match in any of the three. Finished: his last was over three years ago. A man still playing who is younger than the reader hasn't got there yet.
Best score, best bowling    his highest innings and best innings figures in any of the three, the first time he did it. From 50 runs or four wickets up. "That week of his life": within three
           days of the reader's age; if nobody, the nearest.
Greatest day    for the 300 men worth most wins to their sides (data/wins), the match in which he gave most by those same figures.
Great things    the youngest and oldest to do each, and every age it was done at.
Greats     the 50 men worth most wins, match by match, so the page can say what each had done by any day.
NOT NAMED  among those who had finished: men who died while still playing (QUIET). A child may be reading. They count in the totals.
DOUBTED    birth dates that have been publicly questioned are marked on the page, not changed.
THIN       our T20I files have only 23 of Afghanistan's 117 or so matches, and lack most of its Tests and some ODIs since 2024 (Cricsheet withholds them). Its men are marked, never named as finished, and
           no T20I feat is listed as anybody's youngest or oldest. (Added after the first pictures: the page had named the wrong man as youngest to make a T20I hundred.)
The reader's birthday is worked with on the page alone: it isn't saved, sent or put in the address. Nor is it in the text to share, which gives only a rounded share, because an exact count
would give the birthday away. your_age_check.py counts it all again and tries the page's sums on made-up readers.
"""
import csv
import datetime
import io
import json
from pathlib import Path
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import packed  # noqa: E402
import wins  # noqa: E402
from number_pictures import PEACH, SOFT, svg, text  # noqa: E402
from wins_data import linked, names  # noqa: E402

ROOT = HERE.parent
OUT, DATA = ROOT / 'data' / 'your-age', ROOT / '.refresh' / 'wins'
FMTS = {'TEST': 'TEST', 'ODI': 'ODI', 'T20': 'T20I'}
ZERO, DAYS, GREATS = datetime.date(1820, 1, 1).toordinal(), 300, 50
QUIET = ['Phillip Hughes', 'Ben Hollioake', 'Manjural Islam Rana', 'Manjurul Islam Rana', 'Collie Smith', 'Archie Jackson', 'Ken Wadsworth', 'Hedley Verity', 'Ken Farnes']
THIN, DOUBTED = 'Afghanistan', ['Hasan Raza', 'Shahid Afridi']
day = lambda s: datetime.date.fromisoformat(s).toordinal() - ZERO


def births(link):
    """{man: date}, only where the whole date is on file."""
    out = {link.get(r['pid'], r['pid']): r['born'] for r in csv.DictReader(open(ROOT / 'data/scout/ages.csv', encoding='utf-8'))}
    with zipfile.ZipFile(ROOT / 'data/baselines/selectors_people.zip') as z:
        out.update({'k:' + r['player_id']: r['dob'] for r in csv.DictReader(io.TextIOWrapper(z.open('players.csv'), encoding='utf-8')) if len(r['dob']) == 10})
    return out


def tables(link):
    """A row a man a match, a row an innings, a row a spell; and what each match of his was worth."""
    X, B, W = [], [], []
    for k, (fmt, f) in enumerate(FMTS.items()):
        m = pd.read_parquet(DATA / f'{fmt}_match.parquet')
        m = m[m.comp == f].set_index('mk')
        x, b, w = (pd.read_parquet(DATA / f'{fmt}_{t}.parquet') for t in ('xi', 'bat', 'bowl'))
        for d, to in ((x, X), (b, B), (w, W)):
            d = d[d.mk.isin(m.index)].copy()
            d['who'], d['f'], d['date'] = d.pid.map(lambda p: link.get(p, p)), k, d.mk.map(m.date)
            d['foe'] = np.where(d.side == 0, d.mk.map(m.t1), d.mk.map(m.t0))
            d['team'] = np.where(d.side == 0, d.mk.map(m.t0), d.mk.map(m.t1))
            to.append(d)
        T = wins.Table(fmt)
        v = wins.per_match(T, wins.value(T))
        v['mk'] = T.m.mk.to_numpy()[v.m]
        X[-1] = X[-1].merge(v[['mk', 'pid', 'wins']], on=['mk', 'pid'], how='left')
    x, b, w = (pd.concat(q, ignore_index=True) for q in (X, B, W))
    x = x.drop_duplicates(['mk', 'who'])
    x = x.join(b.groupby(['mk', 'who']).runs.sum(), on=['mk', 'who']).join(w.groupby(['mk', 'who'])[['wkts', 'conc']].sum(), on=['mk', 'who'])
    return x, b, w


def build():
    link, called = linked(), names()
    born = births(link)
    x, b, w = tables(link)
    through = str(x.date.max())
    everybody, undated = x.who.nunique(), x[~x.who.isin(born)].groupby('who').date.min()
    x, b, w = (d[d.who.isin(born)].copy() for d in (x, b, w))
    for d in (x, b, w):
        d['day'] = d.date.map(day)
        d['age'] = d.day - d.who.map(lambda p: day(born[p]))
    g = x.groupby('who').agg(n=('mk', 'size'), first=('age', 'min'), last=('age', 'max'), team=('team', lambda t: t.mode()[0]))
    g = g.sort_values(['n'], ascending=False, kind='stable')
    I = {p: i for i, p in enumerate(g.index)}
    teams = sorted(set(x.team) | set(x.foe))
    T = {t: i for i, t in enumerate(teams)}
    name = [called.get(p, p) for p in g.index]
    num = lambda v: None if pd.isna(v) else int(v)
    top = b[b.runs >= 50].sort_values(['runs', 'day'], ascending=[False, True]).drop_duplicates('who')
    fig = w[w.wkts >= 4].sort_values(['wkts', 'conc', 'day'], ascending=[False, True, True]).drop_duplicates('who')
    worth = {}
    for p, _, _, f in packed.load(ROOT / 'data/wins/players.json')['players']:
        worth[p] = sum(v[5] + v[6] for v in f.values())
    best = [p for p in sorted(worth, key=lambda p: -worth[p]) if p in I]
    great = x[x.who.isin(best[:DAYS])].sort_values(['wins', 'day'], ascending=[False, True]).drop_duplicates('who')
    ten = w[w.f == 0].groupby(['mk', 'who']).agg(wkts=('wkts', 'sum'), age=('age', 'first')).reset_index()
    did = [('played a Test', x[x.f == 0]), ('made a Test hundred', b[(b.f == 0) & (b.runs >= 100)]), ('made a Test double hundred', b[(b.f == 0) & (b.runs >= 200)]),
           ('took five in a Test innings', w[(w.f == 0) & (w.wkts >= 5)]), ('took ten in a Test', ten[ten.wkts >= 10]), ('made an ODI hundred', b[(b.f == 1) & (b.runs >= 100)]),
           ('took five in an ODI', w[(w.f == 1) & (w.wkts >= 5)]), ]
    things = []
    for what, d in did:
        d = d.sort_values('age', kind='stable')
        ages = [int(a) for a in d.age]
        things.append([what, [I[d.who.iloc[0]], ages[0]], [I[d.who.iloc[-1]], ages[-1]], None if what == 'played a Test' else [a - c for a, c in zip(ages, [0] + ages)]])
    out = dict(through=through, left=[len(undated), int((undated >= '2020').sum())], teams=teams, names=name, team=[T[t] for t in g.team], born=[day(born[p]) for p in g.index], first=[int(v) for v in g['first']],
               last=[int(v) for v in g['last']], n=[int(v) for v in g.n],
               bat=[[I[r.who], int(r.age), int(r.runs), int(r.outs == 0), int(r.f), T[r.foe]] for r in top.sort_values('age', kind='stable').itertuples()],
               bowl=[[I[r.who], int(r.age), int(r.wkts), int(r.conc), int(r.f), T[r.foe]] for r in fig.sort_values('age', kind='stable').itertuples()],
               day=[[I[r.who], int(r.age), int(r.f), T[r.foe], num(r.runs), num(r.wkts), num(r.conc), round(100 * r.wins)] for r in great.sort_values('age', kind='stable').itertuples()],
               things=things, thin=[i for i, t in enumerate(g.team) if t == THIN], quiet=[i for i, (n, t) in enumerate(zip(name, g.team)) if n in QUIET or t == THIN], doubted=[i for i, n in enumerate(name) if n in DOUBTED])
    lives = []
    for p in best[:GREATS]:
        d, was, s = x[x.who == p].sort_values(['age', 'f']), 0, []
        for r in d.itertuples():
            s.append(f'{r.age - was},{num(r.runs) or ""},{num(r.wkts) or ""}'.rstrip(','))
            was = r.age
        lives.append([I[p], ';'.join(s)])
    OUT.mkdir(parents=True, exist_ok=True)
    for k, v in (('men', out), ('greats', lives)):
        (OUT / f'{k}.json').write_text(json.dumps(v, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
        print(k, (OUT / f'{k}.json').stat().st_size // 1024, 'KB')
    print(len(name), 'men of', everybody, '| no date:', out['left'], '| through', through, '| not named', [name[i] for i in out['quiet'] if i not in out['thin']], '+', len(out['thin']), THIN, '| marked', [name[i] for i in out['doubted']])
    for what, a, z, ages in things:
        print('  ', what, name[a[0]], round(a[1] / 365.25, 2), name[z[0]], round(z[1] / 365.25, 2), ages and len(ages))

    return out


def picture(D):
    """The home page's picture: of all the men, how many had started and how many had stopped by each age."""
    a, z = np.sort(D['first']), np.sort(D['last'])
    X, Y = lambda y: 60 + 840 * (y - 14) / 39, lambda k: 460 - 380 * k / len(a)
    ages = np.arange(14, 53.01, .25)
    up, down = ([(X(y), Y(np.searchsorted(v, y * 365.25))) for y in ages] for v in (a, z))
    path = lambda P: 'L'.join(f'{x:.0f} {y:.0f}' for x, y in P)
    parts = [f'<path d="M{path(up)}L{path(down[::-1])}Z" fill="{PEACH}"/>', f'<path d="M{path(down)}L{X(53):.0f} 460L60 460Z" fill="{SOFT}" opacity=".45"/>']
    parts += [text(X(y), 505, y, 25, anchor='middle') for y in (15, 25, 35, 45)]
    parts += [text(90, 150, 'yet to start', 28), text(X(28.2), Y(.52 * len(a)), 'playing', 28, '#0a1024', 'middle'), text(X(42), Y(.4 * len(a)), 'finished', 28, anchor='middle')]
    return svg(parts)


if __name__ == '__main__':
    (ROOT / 'data' / 'home' / 'your-age.svg').write_text(picture(build()), encoding='utf-8', newline='\n')
