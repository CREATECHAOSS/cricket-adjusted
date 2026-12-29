"""The Belt: a boxing title for cricket. Who holds it in Tests, ODIs and T20Is, and every hand it has passed through.

THE RULE, written on 29 December 2026 before anything was counted for the page.
1. Whoever won the first match of a format took its belt: 15 March 1877 (Tests), 5 January 1971 (ODIs), 17 February 2005 (T20Is).
2. When the holder loses, the winner takes the belt. Nothing else moves it. A draw, a tie or no result keeps it.
   A tie stays a tie when a Super Over, a bowl-out or a count of boundaries picked who went through, because that is how the record books have it.
   A match awarded to one side (The Oval, 2006) is a win for that side. Wins by a rain rule are wins.
3. A match counts from the day it ends. Matches that end on the same day are taken in the order of their official numbers.
   Two matches at once (England did it in 1930): the holder is whoever holds it when each ends.
4. Men's official matches, any country. World XIs, Asia XI and Africa XI are out: their matches don't count for either side.
5. Every official match has a number, so what is missing from our files is known exactly. A missing match that can be found elsewhere, by its number,
   goes in data/belt/added.json with where it was read. One that can't is reported beside the reigns it could change.
"Smallest side": fewest wins in the format before the day it took the belt. "Biggest surprise": the winner that had met the holder most often in that
format without ever beating it. Both are counts, not ratings.
belt_check.py is a second program, written apart from this one, that has to agree on every reign.

    python scripts/belt.py            # data/belt/page.json; a few seconds, weekly
"""
import datetime
import json
from pathlib import Path
import re
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from every_ball import root  # noqa: E402
from number_pictures import PEACH, SOFT, svg, text  # noqa: E402
from put_right import put_right  # noqa: E402

ROOT = HERE.parent
OUT, BASE = ROOT / 'data' / 'belt', ROOT / 'data' / 'baselines'
FILES = {'TEST': ('tests_json.zip', 'test'), 'ODI': ('odis_json.zip', 'odi'), 'T20I': ('t20s_json.zip', None)}
SAME = {'U.A.E.': 'United Arab Emirates', 'P.N.G.': 'Papua New Guinea', 'U.S.A.': 'United States of America'}
MIXED = re.compile(r'\bXI\b')
# Finals: whoever won these was world champion until the next one was won. (2002's Champions Trophy and the like aren't world titles.)
CHAMPIONS = {'TEST': {'2021-06-23': 'New Zealand', '2023-06-11': 'Australia', '2025-06-14': 'South Africa'},
             'ODI': {'1975-06-21': 'West Indies', '1979-06-23': 'West Indies', '1983-06-25': 'India', '1987-11-08': 'Australia', '1992-03-25': 'Pakistan', '1996-03-17': 'Sri Lanka', '1999-06-20': 'Australia', '2003-03-23': 'Australia', '2007-04-28': 'Australia', '2011-04-02': 'India', '2015-03-29': 'Australia', '2019-07-14': 'England', '2023-11-19': 'Australia'},
             'T20I': {'2007-09-24': 'India', '2009-06-21': 'Pakistan', '2010-05-16': 'England', '2012-10-07': 'West Indies', '2014-04-06': 'Sri Lanka', '2016-04-03': 'West Indies', '2021-11-14': 'Australia', '2022-11-13': 'England', '2024-06-29': 'India', '2026-03-08': 'India'}}
WON_ON_A_TIE = {('ODI', '2019-07-14'): 'England'}
day = lambda s: datetime.date.fromisoformat(s)


def scorecards(name):
    """The frozen scorecard set: every Test to No. 2537 and every ODI to No. 4745, with the result in words."""
    d = pd.read_csv(zipfile.ZipFile(BASE / f'kaggle_{name}s.zip').open(f'{name}_Matches_Data.csv'), low_memory=False)
    pick = lambda *w: next(c for c in d if all(x in c for x in w))
    out = []
    for no, i, a, z, s, t, r, at in zip(d[pick('Match No')], d['Match ID'], d[pick('Date')], d['Match End Date'] if name == 'test' else d['Match Date'], d['Team1 Name'], d['Team2 Name'], d['Match Result Text'],
                                       'at ' + d['Match Venue (City)'] if name == 'test' else 'in ' + d['Match Venue (Country)'].str.replace(r'^(?=Neth|United)', 'the ', regex=True)):
        if not isinstance(z, str):
            continue                                                                      # one row is blank: ODI 3522, which Cricsheet has
        s, t, w = SAME.get(s, s), SAME.get(t, t), None
        for x in (s, t):
            short = next((k for k, v in SAME.items() if v == x and str(r).startswith(k)), x)
            m = re.match(re.escape(short) + r' (?:won by ([^(]*)|awarded)', str(r))
            if m:
                w, by = x, (m[1] or 'awarded').strip()
        t1 = re.search(r'tied \((.+?) won ', str(r))
        out.append(dict(no=int(no), id=str(i), start=a, end=z, sides=(s, t), won=w, by=by if w else '', through=t1 and SAME.get(t1[1], t1[1]), at=at if isinstance(at, str) else ''))
    return out


def by_words(o):
    b = o.get('by', {})
    if not b:
        return 'awarded' if o.get('method') == 'Awarded' else ''
    k = next(x for x in ('wickets', 'runs') if x in b)
    return ('an innings and ' if 'innings' in b else '') + f"{b[k]} {k if b[k] != 1 else k[:-1]}"


def cricsheet(path):
    out = []
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if not n.endswith('.json'):
                continue
            i = put_right(n, json.loads(z.read(n)))['info']
            if i['gender'] != 'male' or i['match_type'] not in ('Test', 'ODI', 'T20') or i.get('team_type', 'international') != 'international':
                continue
            o = i['outcome']
            out.append(dict(no=i.get('match_type_number'), id=n[:-5], start=i['dates'][0], end=i['dates'][-1], sides=tuple(i['teams']), won=o.get('winner'), by=by_words(o), through=o.get('eliminator') or o.get('bowl_out'),
                            at='at ' + (i.get('city') or i.get('venue', '').split(',')[-1].strip())))
    return out


def matches(fmt):
    """Every official match of the format we know, in the order they ended, and the numbers nobody has."""
    zipped, card = FILES[fmt]
    M = scorecards(card) if card else []
    known, top = {m['id'] for m in M}, max((m['no'] for m in M), default=0)
    M += [m for m in cricsheet(root() / zipped) if m['id'] not in known]
    book = json.loads((OUT / 'added.json').read_text(encoding='utf-8'))['matches'][fmt]
    key = lambda m: (m['end'], frozenset(m['sides']))
    seen = {key(m) for m in M}
    M += [dict(no=no, id=f'added-{no}', start=end, end=end, sides=(a, b), won=won or None, by=by, through=None, at='', added=True)
          for no, end, a, b, won, by in book if (end, frozenset((a, b))) not in seen]                     # once Cricsheet has one, its file is used
    if fmt != 'TEST':                                                                     # the Afghanistan matches Cricsheet withholds, unless the season lists had them
        seen = {key(m) for m in M}
        M += [m for m in cricsheet(BASE / 'supplemental' / zipped) if key(m) not in seen]
    M.sort(key=lambda m: (m['end'], m['no'] or 10 ** 6, m['id']))
    have = {m['no'] for m in M} | {r[0] for r in book}
    last = max(m['no'] for m in M if m['no'] and m['no'] < len(M) + 1500 and not (fmt == 'T20I' and m['no'] == 4931))      # 4931 is a slip in the file for a match of 2026
    return M, [n for n in range(1, last + 1) if n not in have]


def follow(M, ties=False):
    """The belt through the matches: [holder, the match that brought it, matches held since]."""
    R = []
    for m in M:
        if MIXED.search(' '.join(m['sides'])):
            continue
        won = m['won'] or (m['through'] if ties else None)
        if not R:
            if won:
                R.append([won, m, 0])
        elif R[-1][0] in m['sides']:
            if won and won != R[-1][0]:
                R.append([won, m, 0])
            else:
                R[-1][2] += 1
    return R


def gaps(M, missing, R):
    """Each missing number, the days it must lie between, and who held the belt then."""
    out, no = [], sorted((m['no'], m['start']) for m in M if m['no'])
    ns, ds = np.array([n for n, _ in no]), [d for _, d in no]
    for n in missing:
        i = int(np.searchsorted(ns, n))
        near = lambda x: sorted(x)[len(x) // 2] if x else ''                              # one number out of place mustn't move the window
        a, b = near(ds[max(0, i - 5):i]), near(ds[i:i + 5]) or M[-1]['end']
        held = [r[0] for r, s in zip(R, [*R[1:], None]) if r[1]['end'] <= b and (s is None or s[1]['end'] >= a)]
        out.append(dict(no=n, a=a, b=b, held=held))
    return out


def reigns(M):
    """Every reign with what the page shows of it."""
    R, last = follow(M), M[-1]['end']
    met, won, took = {}, {}, {id(r[1]): r for r in R}
    for m in M:                                                                           # what had happened between the two sides, and to each, before the match ended
        if MIXED.search(' '.join(m['sides'])):
            continue
        a, b = sorted(m['sides'])
        if id(m) in took:
            r = took[id(m)]
            other = a if r[0] == b else b
            r += [other, won.get(r[0], 0), met.get((a, b), 0), met.get((a, b, r[0]), 0)]
        met[a, b] = met.get((a, b), 0) + 1
        if m['won']:
            won[m['won']] = won.get(m['won'], 0) + 1
            met[a, b, m['won']] = met.get((a, b, m['won']), 0) + 1
    out = []
    for r, s in zip(R, [*R[1:], None]):
        end = s[1]['end'] if s else last
        out.append(dict(side=r[0], date=r[1]['end'], days=(day(end) - day(r[1]['end'])).days, held=r[2], by=r[1]['by'], at=r[1]['at'], beat=r[3], wins=r[4], met=r[5], ever=r[6], now=s is None))
    return out


def facts(fmt, M, Q):
    sides, played, won = {}, {}, {}
    for r in Q:
        s = sides.setdefault(r['side'], [0, 0, 0])
        s[0] += 1
        s[1] += r['days']
        s[2] += r['held']
    for m in M:
        if not MIXED.search(' '.join(m['sides'])):
            for s in m['sides']:
                played[s] = played.get(s, 0) + 1
                won[s] = won.get(s, 0) + (m['won'] == s)
    champions, F = [], CHAMPIONS[fmt]
    for a, b in zip(F, [*list(F)[1:], '9999']):
        w = WON_ON_A_TIE.get((fmt, a)) or CHAMPIONS[fmt][a]
        assert any(m['end'] == a and w in m['sides'] and m['won'] == (None if (fmt, a) in WON_ON_A_TIE else w) for m in M), (fmt, a, w)
        mine = [r for r, s in zip(Q, [*Q[1:], None]) if r['side'] == w and r['date'] < b and (s is None or s['date'] > a)]
        champions.append([a, w, len(mine), next(r['side'] for r in reversed(Q) if r['date'] <= a)])
    return dict(sides=sorted(([s, *v] for s, v in sides.items()), key=lambda x: -x[2]), champions=champions,
                never=sorted(([s, n, won[s]] for s, n in played.items() if s not in sides and n >= 10), key=lambda x: (-x[2], -x[1]))[:5])


def upcoming(side, last):
    """The holder's next Test on the World Test Championship's list, which the site keeps for another page."""
    w = json.loads((ROOT / 'data' / 'wtc' / 'cycles.json').read_text(encoding='utf-8'))
    n = sorted((t['date'], t['home'], t['away'], t['venue']) for c in w['cycles'].values() for t in c['tests'] if side in (t['home'], t['away']) and t['date'] > last and not t.get('off'))
    return n[0] if n else None


def build():
    out, book = dict(formats={}), json.loads((OUT / 'added.json').read_text(encoding='utf-8'))
    checked, out['read'] = book['checked'], book['read']
    for fmt in FILES:
        M, missing = matches(fmt)
        Q, R = reigns(M), follow(M)
        G = gaps(M, missing, R)
        now = Q[-1]
        teams = sorted({r['side'] for r in Q} | {r['beat'] for r in Q})
        T = {t: i for i, t in enumerate(teams)}
        ties = follow(M, True)
        out['formats'][fmt] = dict(
            last=M[-1]['end'], matches=len(M), added=sum(bool(m.get('added')) for m in M), teams=teams,
            reigns=[[T[r['side']], r['date'], r['held'], T[r['beat']], r['by'], r['at'], r['wins'], r['met'], r['ever']] for r in Q],
            next=upcoming(now['side'], M[-1]['end']) if fmt == 'TEST' else None,
            ties=[ties[-1][0], ties[-1][1]['end'], len(ties), next((b[1]['end'] for a, b in zip(R, ties) if (a[0], a[1]['end']) != (b[0], b[1]['end'])), None)],
            gaps=dict(n=len(G), now=[g['no'] for g in G if g['no'] > checked[fmt] and now['side'] in g['held'] and g['b'] >= now['date']]),
            **facts(fmt, M, Q))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'page.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    return out


def picture(P):
    """The home page's picture: a strip for each format, a cut at every change, and South Africa's 25 years lit."""
    parts = []
    for i, (fmt, name) in enumerate((('TEST', 'Tests'), ('ODI', 'ODIs'), ('T20I', 'T20Is'))):
        f = P['formats'][fmt]
        r, y = f['reigns'], 92 + i * 142
        a, b = day(r[0][1]).toordinal(), day(f['last']).toordinal()
        x = lambda d: 50 + 860 * (day(d).toordinal() - a) / (b - a)
        cuts = [x(q[1]) for q in r] + [910]
        long = max(range(len(r)), key=lambda k: cuts[k + 1] - cuts[k])
        parts.append(f'<path d="M50 {y + 34}H910" stroke="{SOFT}" stroke-width="68" opacity=".45"/>')
        parts.append('<path d="' + ''.join(f'M{c:.1f} {y}v68' for c in cuts[1:-1]) + '" stroke="#0a1024" stroke-width="1.4"/>')
        parts.append(f'<path d="M{cuts[long]:.1f} {y + 34}H{cuts[long + 1]:.1f}" stroke="{PEACH}" stroke-width="68"/>')
        parts.append(text(50, y - 14, name, 26))
        if fmt == 'TEST':
            parts.append(text((cuts[long] + cuts[long + 1]) / 2, y - 14, 'South Africa, 25 years', 26, PEACH, 'middle'))
    return svg(parts)


if __name__ == '__main__':
    P = build()
    (ROOT / 'data' / 'home' / 'belt.svg').write_text(picture(P), encoding='utf-8', newline='\n')
    for k, f in P['formats'].items():
        print(k, f['teams'][f['reigns'][-1][0]], 'since', f['reigns'][-1][1], '|', len(f['reigns']), 'reigns,', f['matches'], 'matches,', f['gaps']['n'], 'numbers missing,', len(f['gaps']['now']), 'of them in this reign')
