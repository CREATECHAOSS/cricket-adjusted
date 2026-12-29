"""The Fortress, counted again by a second program. It shares no code with fortress.py and goes about it another way.

fortress.py walks each side's matches one at a time. This one writes them out as a word, one letter a match (W, L, D, T, or - for no result), and lets a pattern find the
runs in it. It reads the results from the raw files itself, and which country a match was in from the frozen scorecards' own column or Greatest Sides' table.
Only the names a ground goes by are taken from fortress.py: which names are one ground is a judgement, not a count.

    python scripts/fortress_check.py      # after fortress.py; writes data/fortress/twice.json and stops if anything differs
"""
import csv
import io
import json
import os
import re
import subprocess
import sys
import zipfile

import pandas as pd

from put_right import put_right                      # data, not method

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
LONG = {'U.A.E.': 'United Arab Emirates', 'P.N.G.': 'Papua New Guinea', 'U.S.A.': 'United States of America'}
ISLES = {'Antigua', 'Barbados', 'Dominica', 'Grenada', 'Guyana', 'Jamaica', 'St Kitts', 'St Lucia', 'St Vincent', 'Trinidad', 'Saint Lucia', 'Trinidad and Tobago'}
TOWNS = {'Windhoek': 'Namibia', 'Harare': 'Zimbabwe', 'Bulawayo': 'Zimbabwe', 'Victoria': 'Australia', 'Metricon Stadium': 'Australia', 'Nisshin': 'Japan', 'Sano': 'Japan', 'Accra': 'Ghana', 'Coolidge': 'West Indies'}              # towns Greatest Sides' table has no country for, or the wrong one: Coolidge is in Antigua
ONE = {'Royal Challengers Bengaluru': 'Royal Challengers Bangalore', 'Kings XI Punjab': 'Punjab Kings', 'Delhi Daredevils': 'Delhi Capitals', 'Rising Pune Supergiants': 'Rising Pune Supergiant',
       'Birmingham Bears': 'Warwickshire', 'Sharjah Warriors': 'Sharjah Warriorz'}
WORDS = {'won': '-*W[W-]*', 'unbeaten': '-*[WDT][WDT-]*'}


def raw():
    here = os.environ.get('CRICKET_RAW')
    return here or os.path.join(os.path.dirname(subprocess.check_output(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], cwd=HERE, text=True).strip()), 'raw')


def files(path):
    """id -> (last day, number, sides, letter for the first side, ground as written, town)"""
    if not os.path.exists(path):
        return
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n[-5:] != '.json':
                continue
            i = put_right(n, json.loads(z.read(n)))['info']
            if i['gender'] != 'male' or i['match_type'] == 'IT20':
                continue
            o, two = i['outcome'], i['teams']
            letter = 'WL'[two.index(o['winner'])] if 'winner' in o else {'tie': 'T', 'draw': 'D'}.get(o.get('result'), '-')
            yield n[:-5], (max(i['dates']), i.get('match_type_number') or 10 ** 6, two, letter, i.get('venue', '').split(',')[0].strip(), i.get('city') or '')


def frozen(kind):
    with zipfile.ZipFile(f'{SITE}/data/baselines/kaggle_{kind}s.zip') as z, z.open(f'{kind}_Matches_Data.csv') as f:
        for r in csv.DictReader(io.TextIOWrapper(f, 'utf-8')):
            end, text = r.get('Match End Date') or r.get('Match Date'), r['Match Result Text']
            if not end:
                continue
            said = [r['Team1 Name'], r['Team2 Name']]
            m = re.match(r'(.+?) (won by|awarded)', text)
            first = m and 'tied' not in text and next(k for k in (0, 1) if m[1] in (said[k], LONG.get(said[k]), {v: s for s, v in LONG.items()}.get(said[k])))
            letter = 'WL'[first] if m and 'tied' not in text else 'T' if 'tied' in text else 'D' if kind == 'test' else '-'
            yield r['Match ID'], (end, int(next(v for k, v in r.items() if k.endswith('Match No'))), [LONG.get(t, t) for t in said], letter, r['Match Venue (Stadium)'].split(',')[0].strip(), r.get('Match Venue (City)') or ''), r['Match Venue (Country)']


def internationals(fmt, ground):
    kind, name = {'TEST': ('test', 'tests'), 'ODI': ('odi', 'odis'), 'T20I': (None, 't20s')}[fmt]
    rows, land = dict(files(f'{raw()}/{name}_json.zip')), {}
    town = {k: r[4:] for k, r in rows.items()}
    for k, r, c in frozen(kind) if kind else ():
        rows[k], land[k] = r[:4] + town.get(k, r[4:]), c
    m = pd.read_parquet(f'{SITE}/.refresh/sides/{"T20" if fmt == "T20I" else fmt}_match.parquet', columns=['mk', 'country'])
    for k, c in zip(m.mk.str[2:], m.country):
        land.setdefault(k, c)
    known = {(r[0], *sorted(r[2])) for r in rows.values()}
    hand = json.load(open(f'{SITE}/data/fortress/places.json', encoding='utf-8'))[fmt]
    for no, end, a, b, won, _ in json.load(open(f'{SITE}/data/belt/added.json', encoding='utf-8'))['matches'][fmt]:
        if (end, *sorted((a, b))) not in known:
            g, c, *tied = hand.get(str(no), ['', ''])
            rows[f'n{no}'], land[f'n{no}'] = (end, no, [a, b], 'W' if won == a else 'L' if won == b else 'T' if tied else 'D' if fmt == 'TEST' else '-', ('=', g), ''), c
            known.add((end, *sorted((a, b))))
    if fmt != 'TEST':
        for k, r in files(f'{SITE}/data/baselines/supplemental/{name}_json.zip'):
            if (r[0], *sorted(r[2])) not in known:
                rows[k] = r
    for k in sorted(rows, key=lambda k: (rows[k][0], rows[k][1], k)):
        r = rows[k]
        if any(t.endswith(' XI') for t in r[2]):
            continue
        c = TOWNS.get(r[5] or (isinstance(r[4], str) and r[4])) or land.get(k) or ''
        c = 'Pakistan' if c == 'Bangladesh' and r[0] < '1971' else 'West Indies' if c in ISLES else {'Wales': 'England', 'Northern Ireland': 'Ireland', 'UAE': 'United Arab Emirates', 'USA': 'United States of America'}.get(c, c)
        yield r[0], r[2], r[3], r[4][1] if isinstance(r[4], tuple) else ground.get((r[4], r[5])) or ground.get((r[4], '')), c, ''


def leagues(ground):
    out = []
    for comp, name in dict(IPL='ipl_json', BBL='', PSL='', CPL='', NTB='', SAT='', ILT='', MLC='', BPL='', LPL='').items():
        path = f'{raw()}/{name}.zip' if name else f'{raw()}/leagues/{comp.lower()}_male_json.zip'
        for k, r in files(path):
            if comp != 'BPL' or r[0] >= '2015-05':
                out.append((r[0], k, [ONE.get(t, t) for t in r[2]], r[3], ground.get((r[4], r[5])) or ground.get((r[4], '')), comp))
    for r in sorted(out, key=lambda r: r[:2]):
        yield r[0], r[2], r[3], r[4], '', r[5] + '|'


def words(rows):
    """{(side, 'all' | 'home' | 'away' | '@ground'): [letters, days, opponents]}"""
    W = {}
    for day, two, letter, g, land, comp in rows:
        for k in (0, 1):
            me, you = two[k], two[1 - k]
            for scope in ('all', 'home' if land == me else 'away' if land == you else None, f'@{g}' if g else None):
                if scope:
                    w = W.setdefault((comp + me, scope), [[], [], []])
                    w[0].append(letter if k == 0 else {'W': 'L', 'L': 'W'}.get(letter, letter))
                    w[1].append(day)
                    w[2].append(comp + you)
    return W


def main():
    names, out, bad = json.load(open(f'{SITE}/.refresh/fortress/matches.json', encoding='utf-8')), {}, []
    ground = {}
    for g, seen in names['names'].items():
        for v, c in seen:
            ground[v, c] = g
    for fmt in ('TEST', 'ODI', 'T20I', 'LEAGUES'):
        d = json.load(open(f'{SITE}/data/fortress/{fmt}.json', encoding='utf-8'))
        ids, W = d['ids'], words(leagues(ground) if fmt == 'LEAGUES' else internationals(fmt, ground))
        T = d['teams']
        mine = {}
        for (t, scope), (letters, days, met) in W.items():
            s = ''.join(letters)
            for kind, pattern in WORDS.items():
                for m in re.finditer(pattern, s):
                    run = m[0].strip('-')
                    a, b = m.start() + len(m[0]) - len(m[0].lstrip('-')), m.start() + len(m[0].rstrip('-')) - 1
                    end = m.end()
                    mine[t, scope, kind, days[a], days[b], len(run.replace('-', '')), run.count('W'), run.count('D'), run.count('T'), run.count('-')] = (met[end], days[end]) if end < len(s) else None
        theirs = {}
        for r in d['runs']:
            scope = r[1] if isinstance(r[1], str) else '@' + ids[r[1]]
            theirs[T[r[0]], scope, 'unbeaten' if r[2] else 'won', r[8], r[9], *r[3:8]] = r[10] and (T[r[10][0]], r[10][1])
        wrong = [(k, v, mine.get(k, 'no such run')) for k, v in theirs.items() if mine.get(k, 0) != v]
        shown = set(T[:d['shown']])
        for scope in ('all', 'home', 'away', '@'):                                            # nothing longer has been left out
            for kind in WORDS:
                pick = lambda D: sorted((k[5] for k in D if k[0] in shown and (k[1][0] == '@' if scope == '@' else k[1] == scope) and k[2] == kind), reverse=True)[:40]
                if pick(mine) != pick(theirs):
                    wrong.append((scope, kind, 'the forty longest differ'))
        tables = 0
        for t, g, n, w, l, dr, ti, no, *_ in d['record']:
            s = ''.join(W[T[t], '@' + ids[g]][0])
            tables += 1
            if [len(s), *(s.count(x) for x in 'WLDT-')] != [n, w, l, dr, ti, no]:
                wrong.append((T[t], ids[g], [n, w, l, dr, ti, no], s))
        out[fmt] = dict(runs=len(theirs), records=tables, wrong=len(wrong))
        print(fmt, out[fmt], *wrong[:6], sep='\n   ')
        bad += wrong
    with open(f'{SITE}/data/fortress/twice.json', 'w', encoding='utf-8', newline='\n') as f:
        f.write(json.dumps(out) + '\n')
    sys.exit(bool(bad))


if __name__ == '__main__':
    main()
