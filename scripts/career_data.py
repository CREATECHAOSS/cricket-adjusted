"""Careers by calendar year, for the careers forecast (scripts/careers.py): Tests and ODIs from the first match, T20Is from 2005.

    from career_data import load
    c = load('test')        # or 'odi', 't20i'

c.born[p]      birth date in decimal years (nan where nobody has it); c.style[p] how he bowls
c.y[k][p, i]   what man p did in year c.y0 + i, for k in m (matches he batted or bowled in), runs, outs, h (hundreds), w (wickets), f (five-fors)
c.n[t, i]      matches his team t played that year; c.team[p, i] is the team he last played for by then (-1 before his debut)
c.show[p] his name for a page (T20Is: his full name where he has played Tests or ODIs), c.lastday[p] the date of his last match

Reads data/tests/hist_tests_box.json, data/white-ball/hist_odi_box.json and data/white-ball/wb_ml_T20I.json (T20Is between full members
and World Cup matches only, so totals there are a little under the official ones). Birth dates: the players_info.csv of the two archives in
raw/historical/, which are not published; `births()` falls back to data/baselines/test_people.csv.
"""
import csv
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import packed

ROOT = Path(__file__).resolve().parent.parent
RAW = next((p / 'raw' for p in (ROOT, ROOT.parent.parent.parent) if (p / 'raw' / 'historical').exists()), ROOT / 'raw')
FULL = ('Australia', 'England', 'India', 'South Africa', 'New Zealand', 'Pakistan', 'Sri Lanka', 'West Indies', 'Bangladesh', 'Zimbabwe', 'Ireland', 'Afghanistan')
KEYS = ('m', 'runs', 'outs', 'h', 'w', 'f')


def read(path):
    return packed.loads((ROOT / 'data' / path).read_text(encoding='utf-8'))


def decimal(d):
    return int(d[:4]) + (int(d[5:7]) - 1) / 12 + (int(d[8:10]) - 1) / 365


def births():
    """{'k:<id>': (birth date in decimal years, bowling style)}, {full name: [the same, with his country's number]}"""
    out, names = {}, {}
    with open(ROOT / 'data' / 'baselines' / 'test_people.csv', encoding='utf-8', newline='') as f:
        for r in csv.DictReader(f):
            if r['born']:
                out[r['id']] = (decimal(r['born']), r['bowls'] or '')
    for z in ('archive (2).zip', 'archive (3).zip'):
        if (RAW / 'historical' / z).exists():
            with zipfile.ZipFile(RAW / 'historical' / z) as a, a.open('players_info.csv') as f:
                for r in csv.DictReader(io.TextIOWrapper(f, 'utf-8')):
                    if r['dob'] and r['gender'] == 'M':
                        k = f'k:{int(float(r["player_id"]))}'
                        out[k] = (decimal(r['dob']), r['bowling_style'] or '')
                        names.setdefault(r['player_name'], {})[k] = (*out[k], r['country_id'])
    return out, names


def load(fmt):
    if fmt == 't20i':
        d = read('white-ball/wb_ml_T20I.json')
        year = [r[d['match_cols'].index('year')] for r in d['matches']]
        sides = [(r[d['match_cols'].index('t1')], r[d['match_cols'].index('t2')]) for r in d['matches']]
        names, teams, ids = d['players'], d['teams'], None
        assert d['bat_cols'][4:7] == ['runs', 'balls', 'outs'] and d['bowl_cols'][6] == 'wkts'
        bat = [(r[0], r[1], r[2], r[4], r[6], int(r[4] >= 100)) for r in d['bat']]
        bowl = [(r[0], r[1], r[2], r[6], int(r[6] >= 5)) for r in d['bowl']]
    else:
        d = read('tests/hist_tests_box.json' if fmt == 'test' else 'white-ball/hist_odi_box.json')
        mc, year = d['match_cols'], [r[1] for r in d['matches']]
        sides = [(r[2], r[3]) for r in d['matches']]
        names, teams, ids = d['players'], d['teams'], d['player_ids']
        b, w = ({k: i for i, k in enumerate(d[f'{x}_cols'])} for x in ('bat', 'bowl'))
        assert mc[:4] == ['date', 'year', 't1', 't2']
        if fmt == 'test':
            bat = [(r[0], r[1], r[2], r[b['runs']], r[b['outs']], sum(int(x) >= 100 for x in re.findall(r'\d+', str(r[b['sc']])))) for r in d['bat']]
            bowl = [(r[0], r[1], r[2], r[w['wkts']], sum(int(x.split('/')[0]) >= 5 for x in str(r[w['fig']]).split(' & '))) for r in d['bowl']]
        else:
            bat = [(r[0], r[1], r[2], r[b['runs']], r[b['outs']], int(r[b['runs']] >= 100)) for r in d['bat']]
            bowl = [(r[0], r[1], r[2], r[w['wkts']], int(r[w['wkts']] >= 5)) for r in d['bowl']]
    y0, y1 = min(year), max(year)
    P, Y = len(names), y1 - y0 + 1
    y = {k: np.zeros((P, Y)) for k in KEYS}
    n = np.zeros((len(teams), Y))
    for t, i in zip(sides, year):
        for s in t:
            n[s, i - y0] += 1
    day = [str(r[1 if fmt == 't20i' else 0])[:10] for r in d['matches']]
    seen, last, lastday = set(), {}, [''] * P
    for rows, keys in ((bat, ('runs', 'outs', 'h')), (bowl, ('w', 'f'))):
        for p, m, t, *v in rows:
            i = year[m] - y0
            if (p, m) not in seen:
                seen.add((p, m))
                y['m'][p, i] += 1
                lastday[p] = max(lastday[p], day[m])
            if teams[t] in FULL:
                last[p, i] = t
            for k, x in zip(keys, v):
                y[k][p, i] += x
    team = -np.ones((P, Y), int)
    for (p, i), t in last.items():
        team[p, i] = t
    for i in range(1, Y):
        team[:, i] = np.where(team[:, i] < 0, team[:, i - 1], team[:, i])
    born, style = np.full(P, np.nan), [''] * P
    if ids:
        b, named = births()
        for p, k in enumerate(ids):
            if k in b:
                born[p], style[p] = b[k]
        home = {}                                  # each team's number in the archive: the commonest among its men
        for p, k in enumerate(ids):
            for q, x in named.get(names[p], {}).items():
                if q == k:
                    home.setdefault(team[p, -1], Counter())[x[2]] += 1
        for p, k in enumerate(ids):                # men who came after the archive ends: a full name only one man of that country has
            hit = [x for x in named.get(names[p], {}).values() if home.get(team[p, -1]) and x[2] == home[team[p, -1]].most_common(1)[0][0]]
            debut = y0 + np.argmax(y['m'][p] > 0) + .5
            if k not in b and ' ' in names[p] and len(hit) == 1 and 16 <= debut - hit[0][0] <= 40:
                born[p], style[p] = hit[0][:2]
    c = SimpleNamespace(fmt=fmt, names=names, ids=ids, teams=teams, full=np.array([t in FULL for t in teams]), born=born, style=style,
                        lastday=lastday, show=list(names),
                        y=y, n=n, team=team, y0=y0, y1=y1, last_date=max(day))
    if fmt == 't20i':
        lend_births(c)
    return c


def lend_births(c):
    """T20Is go by Cricsheet name: take the birth date of the one Test or ODI man with that name and team."""
    got = {}
    for f in ('test', 'odi'):
        o = load(f)
        cs = read('tests/hist_tests_careers.json' if f == 'test' else 'white-ball/hist_odi_careers.json')
        rows = cs['rows'] if f == 'odi' else [dict(zip(cs['rows']['all']['cols'], r)) for r in cs['rows']['all']['data']]
        by_id = {r['id']: r.get('cs') or r['name'] for r in rows}
        for p, k in enumerate(o.ids):
            t = o.team[p, -1]
            if t >= 0 and by_id.get(k) and o.y['m'][p, 2000 - o.y0:].sum():
                got.setdefault((by_id[k], o.teams[t]), set()).add((o.born[p], o.style[p], o.names[p]))
    for p, name in enumerate(c.names):
        t = c.team[p, -1]
        hit = got.get((name, c.teams[t]), ()) if t >= 0 else ()
        full = {x[2] for x in hit}
        if len(full) == 1:
            c.show[p] = full.pop()
        hit = {x[:2] for x in hit if x[0] == x[0]}
        if len(hit) == 1:
            c.born[p], c.style[p] = hit.pop()


if __name__ == '__main__':
    for fmt in ('test', 'odi', 't20i'):
        c = load(fmt)
        f = c.team[:, -1] >= 0
        act = f & (c.y['m'][:, -2:].sum(1) > 0)
        print(fmt, c.y0, c.y1, c.last_date, 'men', f.sum(), 'with births', np.isfinite(c.born[f]).sum(), '| last two years', act.sum(), np.isfinite(c.born[act]).sum())
        for k in ('runs', 'h', 'w', 'f', 'm'):
            t = c.y[k].sum(1)
            print('  ', k, [(c.names[i], int(t[i])) for i in np.argsort(-t)[:5]])
        print('   ages at debut', np.nanpercentile([c.y0 + np.argmax(c.y['m'][p] > 0) + .5 - c.born[p] for p in np.where(f)[0]], [0, 5, 50, 95, 100]).round(1))
