"""Higher or Lower: two true facts, which is higher? Every question comes from here, out of the site's own published files.

    python scripts/higher.py                 # draws the questions again: data/higher/pool-*.json, days.json and log.json. Weekly, after everything it quotes
    python scripts/higher.py --read 200      # prints some to read, and writes nothing

FACTS. A measure is one question that can be asked of many subjects ("Who has the higher Test average?"), always with figures from one source, counted one way.
A FAIR QUESTION. (1) A counted figure (runs, wickets, an average) has no doubt, but the two must differ by 6% or more, so nobody loses on a decimal. A measured figure
(wins added, a ground's speed, how often a score wins) has a 90% range, and the two ranges mustn't touch. (2) Both sides come from one measure. (3) Men are known by the
matches they played for their countries and in the IPL; anyone who finished before 1970 must be in the ten best under some mix of The Greatest, Your Way.
HOW OFTEN A SENSIBLE GUESS IS WRONG. People go by what they know: runs, wickets, averages, how much he played, how the score looks. For each such cue we work out how
strongly it points to the wrong man (1 / (1 + e^-1.6z), z the gap in standard deviations over everybody in that measure) and take the average. It is our own estimate, from
0 (every cue is right) to 1 (every cue is wrong); no reader was asked.
DULL QUESTIONS go by rule: anything a sensible guess gets wrong less than 1 time in 8; one figure more than two and a half times the other, unless the guess is usually wrong;
two men who never played in the same fifteen years, unless both are among the fifty best known; two little-known men, or two little-known grounds; a wicket or a chance that is
lower than usual on both sides; more than twelve questions about one man in one measure (six about a ground, a season, a side or a record). A record whose holder can still add to it is left out: it would "fall" to himself.

THE DAILY TEN is the same for everyone and drawn ahead for 35 days. A day that has begun anywhere (today's and tomorrow's, by our clock) is never drawn again. Ten different
measures, nobody twice, at least three questions that aren't about men, easier subjects first, four or five questions where the sensible guess is usually wrong. Two subjects
don't meet again for 60 days, and one man isn't asked about in the same measure for 10. If no refresh comes for 35 days, the page draws from the endless questions by the date.
The files are packed (deflate, then base64), so the answers can't be read at a glance.
"""
import argparse
import base64
import datetime
import json
import math
import random
import subprocess
import sys
import zlib
from collections import Counter, defaultdict
from pathlib import Path

import player_links
from player_links import read

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'data' / 'higher'
FIRST = datetime.date(2026, 12, 29)          # day 1
AHEAD, APART, REST, EACH, FILES = 35, 60, 10, 600, 5
Z = 1.645
num = lambda v: f'{round(v):,}'
two = lambda v: f'{v:.2f}'
one = lambda v: f'{v:.1f}'
pct = lambda v: f'{100 * v:.0f}%'


# ---- the men -----------------------------------------------------------------------------------------------------------

def men():
    """{ID: everything we ask about him}, for men known well enough."""
    who, _ = player_links.people()
    out = {k: dict(id=k, name=m['full'], slug=m['file'], sides=sorted(m['sides']), short=m.get('formats', {})) for k, m in who.items() if m.get('full')}
    span = defaultdict(list)
    t = read('tests/hist_tests_careers')['rows']['all']
    for r in t['data']:
        m, x = dict(zip(t['cols'], r)), out.get(r[0])
        if x:
            x.update(tn=m['tests'], tr=m['runs'] or 0, tav=m['avg'] or 0, t100=m['c100'] or 0, ths=m['hs'] or 0, tw=m['wkts'] or 0, tbav=m['bowl_avg'] or 0, t5=m['w5'] or 0, tb=m['balls_bowled'] or 0)
            span[r[0]] += [m['first'], m['last']]
    for m in read('white-ball/hist_odi_careers')['rows']:
        x = out.get(m['id'])
        if x:
            x.update(on=m['matches'], or_=m.get('runs') or 0, oav=m.get('avg') or 0, osr=m.get('sr') or 0, ow=m.get('wkts') or 0, obav=m.get('bowl_avg') or 0, oec=m.get('econ') or 0, ob=m.get('balls_bowled') or 0)
            span[m['id']] += [m['first'], m['last']]
    for fmt, p in (('T20I', 'i'), ('IPL', 'l')):
        d = read(f'white-ball/wb_ml_{fmt}')
        at = {m['short'][fmt]: x for x, m in out.items() if fmt in m['short']}
        got = defaultdict(lambda: defaultdict(float))
        played, years = defaultdict(set), defaultdict(set)
        day = d['match_cols'].index('year')
        for job, cols in (('bat', ('runs', 'balls', 'outs', 'f6')), ('bowl', ('balls', 'conc', 'wkts'))):
            c = {k: d[f'{job}_cols'].index(k) for k in ('p', 'm', *cols)}
            for r in d[job]:
                k = at.get(d['players'][r[c['p']]])
                if k:
                    played[k].add(r[c['m']]), years[k].add(d['matches'][r[c['m']]][day])
                    for q in cols:
                        got[k][job + q] += r[c[q]] or 0
        for k, g in got.items():
            out[k].update({p + 'n': len(played[k]), p + 'r': g['batruns'], p + 'sr': 100 * g['batruns'] / max(g['batballs'], 1), p + '6': g['batf6'], p + 'w': g['bowlwkts'],
                           p + 'ec': 6 * g['bowlconc'] / max(g['bowlballs'], 1), p + 'bb': g['batballs'], p + 'b': g['bowlballs']})
            span[k] += [min(years[k]), max(years[k])]
    w = read('wins/players')
    c = w['cols'].index
    for p in w['players']:
        x = out.get(p[0])
        if x:
            for fmt, f in p[3].items():
                q = fmt[0].lower() if fmt != 'T20I' else 'i'
                x.update({q + 'win': f[c('bat')] + f[c('bowl')], q + 'half': f[c('half')], q + 'won': f[c('won')] / f[c('n')], q + 'wn': f[c('n')]})
    for x in out.values():                                 # below, his internationals leave the questions and the clues
        x['lack'] = 'Afghanistan' in x['sides']
    top = {m[0]: q[0][2] for m, q in zip(read('greatest/men')['men'], read('greatest/page')['men']) if q}
    known = []
    for k, x in out.items():
        if not span[k]:
            continue
        x['first'], x['last'] = min(span[k]), max(span[k])
        x['caps'] = x.get('tn', 0) + max(x.get('on', 0), x.get('own', 0))            # either list of ODIs can miss some: no line prints this number
        x['fame'] = 1.6 * x.get('tn', 0) + max(x.get('on', 0), x.get('own', 0)) + x.get('in', 0) + .7 * x.get('ln', 0) + 150 * min(1, 8 * top.get(k, 0)) - 4 * max(0, 1990 - x['last'])
        if x['last'] >= 1970 and len(x['sides']) or top.get(k, 0) > .005:
            known.append(x)
    for x in known:                                        # our files lack 15 of Afghanistan's ODIs and seven of its Tests since 2024, and most of its T20Is: its men are asked about in the IPL only
        if x['lack']:
            for c in [c for c in x if c[0] in 'toi' and c[1:] in ABROAD]:
                del x[c]
    for x in known:                                        # an average, a speed or a haul from a handful of matches is no clue to anybody
        for c, (n, least) in LEAST.items():
            if x.get(n, 0) < least:
                x[c + '?'] = x.pop(c, None)
    known.sort(key=lambda x: (-x['fame'], x['id']))
    for i, x in enumerate(known[:320]):
        x['rank'], x['level'] = i, 1 if i < 90 else 2 if i < 190 else 3
    return {x['id']: x for x in known[:320]}


ABROAD = {'n', 'r', 'r_', 'av', 'sr', 'w', 'bav', 'ec', 'b', 'bb', '6', '5', '100', 'hs', 'win', 'half', 'won', 'wn'}
LEAST = {'tav': ('tr', 1000), 'tbav': ('tw', 40), 'oav': ('or_', 1000), 'osr': ('or_', 1000), 'obav': ('ow', 40), 'oec': ('ow', 40), 'isr': ('ibb', 400), 'iec': ('ib', 400), 'lsr': ('lbb', 400), 'lec': ('lb', 400)}
# what a reader may know of a man: how it is said, how it is written, and -1 where less is better
CUES = {'tr': ('made more Test runs', num, 1), 'tav': ('averaged more with the bat in Tests', two, 1), 't100': ('made more Test hundreds', num, 1), 'tw': ('took more Test wickets', num, 1),
        'tbav': ('paid fewer runs for each Test wicket', two, -1), 't5': ('took five in an innings more often in Tests', num, 1), 
        'or_': ('made more ODI runs', num, 1), 'oav': ('averaged more in ODIs', two, 1), 'osr': ('scored faster in ODIs, in runs per 100 balls', one, 1), 'ow': ('took more ODI wickets', num, 1),
        'obav': ('paid fewer runs for each ODI wicket', two, -1), 'oec': ('went for fewer runs an over in ODIs', two, -1),
        'isr': ('scored faster in T20 internationals between the leading sides, in runs per 100 balls', one, 1), 'iec': ('went for fewer runs an over in T20 internationals between the leading sides', two, -1),
        'lr': ('made more IPL runs', num, 1), 'lsr': ('scored faster in the IPL, in runs per 100 balls', one, 1), 'l6': ('hit more IPL sixes', num, 1), 'lw': ('took more IPL wickets', num, 1), 'lec': ('went for fewer runs an over in the IPL', two, -1),
        'caps': ('played far more Tests and ODIs', None, 1), 'twin': ('added more wins to his side in Tests', one, 1)}
PLAYER, LAB, WINS = 'player', 'white-ball', 'wins'
# measure: (question, figure, less is better, as written, who counts, cues, page, half-width)
MEN = {
    'tr': ('Who made more Test runs?', 'tr', 0, '{} runs', lambda x: x.get('tr', 0) >= 3000, ('tav', 'or_', 'caps'), PLAYER, None),
    'tav': ('Who has the higher Test batting average?', 'tav', 0, None, lambda x: x.get('tr', 0) >= 2500, ('tr', 't100', 'oav'), PLAYER, None),
    't100': ('Who made more Test hundreds?', 't100', 0, '{} hundreds', lambda x: x.get('t100', 0) >= 8, ('tav', 'or_', 'caps'), PLAYER, None),
    'ths': ('Whose highest Test score is bigger?', 'ths', 0, None, lambda x: x.get('tr', 0) >= 3500, ('tr', 'tav', 't100'), PLAYER, None),
    'tw': ('Who took more Test wickets?', 'tw', 0, '{} wickets', lambda x: x.get('tw', 0) >= 100, ('tbav', 'ow', 'caps'), PLAYER, None),
    'tbav': ('Who has the better (lower) Test bowling average?', 'tbav', 1, None, lambda x: x.get('tw', 0) >= 120, ('tw', 'obav', 'caps'), PLAYER, None),
    't5': ('Who took five wickets in a Test innings more often?', 't5', 0, '{} times', lambda x: x.get('t5', 0) >= 6, ('tbav', 'ow', 'caps'), PLAYER, None),
    'or': ('Who made more ODI runs?', 'or_', 0, '{} runs', lambda x: x.get('or_', 0) >= 3000, ('oav', 'tr', 'osr'), PLAYER, None),
    'oav': ('Who has the higher ODI batting average?', 'oav', 0, None, lambda x: x.get('or_', 0) >= 2500, ('or_', 'tav', 'osr'), PLAYER, None),
    'osr': ('Who scored faster in ODIs?', 'osr', 0, '{} runs per 100 balls', lambda x: x.get('or_', 0) >= 2500, ('or_', 'oav', 'l6'), PLAYER, None),
    'ow': ('Who took more ODI wickets?', 'ow', 0, '{} wickets', lambda x: x.get('ow', 0) >= 100, ('obav', 'tw', 'oec'), PLAYER, None),
    'obav': ('Who has the better (lower) ODI bowling average?', 'obav', 1, None, lambda x: x.get('ow', 0) >= 100, ('ow', 'tbav', 'caps'), PLAYER, None),
    'oec': ('Who went for fewer runs an over in ODIs?', 'oec', 1, '{} an over', lambda x: x.get('ow', 0) >= 100, ('ow', 'obav', 'tbav'), PLAYER, None),
    'isr': ('Who scored faster in T20 internationals between the leading sides?', 'isr', 0, '{} runs per 100 balls', lambda x: x.get('ibb', 0) >= 700 and 'Afghanistan' not in x['sides'], ('lr', 'l6', 'osr'), LAB, None),
    'iec': ('Who went for fewer runs an over in T20 internationals between the leading sides?', 'iec', 1, '{} an over', lambda x: x.get('ib', 0) >= 700 and 'Afghanistan' not in x['sides'], ('lw', 'oec', 'tw'), LAB, None),
    'lr': ('Who made more IPL runs?', 'lr', 0, '{} runs', lambda x: x.get('lr', 0) >= 1500, ('lsr', 'or_', 'caps'), LAB, None),
    'lsr': ('Who scored faster in the IPL?', 'lsr', 0, '{} runs per 100 balls', lambda x: x.get('lbb', 0) >= 900, ('lr', 'isr', 'caps'), LAB, None),
    'l6': ('Who hit more sixes in the IPL?', 'l6', 0, '{} sixes', lambda x: x.get('l6', 0) >= 50, ('lr', 'osr', 'caps'), LAB, None),
    'lw': ('Who took more IPL wickets?', 'lw', 0, '{} wickets', lambda x: x.get('lw', 0) >= 50, ('lec', 'tw', 'ow'), LAB, None),
    'lec': ('Who went for fewer runs an over in the IPL?', 'lec', 1, '{} an over', lambda x: x.get('lb', 0) >= 1000, ('lw', 'iec', 'tbav'), LAB, None),
    'twin': ('Who was worth more extra wins to his side in Tests?', 'twin', 0, '{} extra wins', lambda x: x.get('twn', 0) >= 40, ('tr', 'tw', 'caps'), WINS, 'thalf'),
    'owin': ('Who was worth more extra wins to his side in ODIs?', 'owin', 0, '{} extra wins', lambda x: x.get('own', 0) >= 80, ('or_', 'ow', 'caps'), WINS, 'ohalf'),
    'iwin': ('Who was worth more extra wins to his side in T20 internationals?', 'iwin', 0, '{} extra wins', lambda x: x.get('iwn', 0) >= 40, ('or_', 'ow', 'lr'), WINS, 'ihalf'),
    'twon': ('Whose side won more of the Tests he played in?', 'twon', 0, None, lambda x: x.get('twn', 0) >= 50, ('twin', 'tav', 'caps'), WINS, None),
    'owon': ('Whose side won more of the ODIs he played in?', 'owon', 0, None, lambda x: x.get('own', 0) >= 100, ('or_', 'ow', 'caps'), WINS, None),
}
WRITE = {'osr': one, 'isr': one, 'lsr': one, 'tav': two, 'tbav': two, 'oav': two, 'obav': two, 'oec': two, 'iec': two, 'lec': two, 'twin': one, 'owin': one, 'iwin': one, 'twon': pct, 'owon': pct}


def about_men(people):
    """{measure: (question, category, facts, why)}"""
    out = {}
    for key, (ask, f, less, shape, ok, cues, page, half) in MEN.items():
        facts = []
        for x in people.values():
            if not ok(x) or f not in x:
                continue
            v, sign, h = x[f], -1 if less else 1, x[half] if half else 0
            show = WRITE.get(f, num)(v)
            if half and v < 0:
                show, shape = one(-v), '{} fewer wins, give or take ' + one(h)
            elif half:
                shape = '{} extra wins, give or take ' + one(h)
            job = 'bowl' if f in ('iw', 'iec', 'lw', 'lec') else 'bat'
            fmt = {'i': 'T20I', 'l': 'IPL'}.get(f[0])
            facts.append(dict(gap=1.1 if fmt == 'T20I' or f[0] == 'o' and x['last'] >= 2024 else 1.06, k=x['id'], n=x['name'], s=f"{x['sides'][0] if len(x['sides']) == 1 else ' and '.join(s for s in x['sides'][:2])}, {x['first']}–{x['last'] if x['last'] < 2026 else ''}", v=sign * v, half=h, size=v,
                              show=shape.format(show) if shape else show, level=x['level'], rank=x['rank'], years=(x['first'], x['last']), man=x,
                              cue=[CUES[c][2] * x[c] if x.get(c) else None for c in cues],
                              to=[page, x['slug']] if page != LAB else [page, f"?player={x['short'][fmt].replace(' ', '%20')}&role={job}&format={fmt}#player"]))
        out[key] = (ask, 'men', facts, lambda w, l, wrong, right, cues=cues: tell(w, l, cues, wrong, right))
    return out


def tell(w, l, cues, wrong, right):
    """The line under the answer: what would have led you wrong, or what gave it away."""
    i, ahead = (wrong, l) if wrong is not None else (right, w)
    if i is None:
        return ''
    say, write, _ = CUES[cues[i]]
    behind = w if ahead is l else l
    if cues[i] == 'caps':
        return f"{'Yet ' if ahead is l else ''}{ahead['n']} {'' if ahead is l else 'also '}{say}." if ahead['man']['caps'] > 1.25 * behind['man']['caps'] else ''
    a, b = write(ahead['man'][cues[i]]), write(behind['man'][cues[i]])
    x, y = sorted((abs(ahead['man'][cues[i]]), abs(behind['man'][cues[i]])))
    if y < 1.05 * x or y < {'l6': 40, 'tw': 40, 'ow': 40, 'lw': 20, 'lr': 500, 't100': 4, 't5': 3, 'tr': 1000, 'or_': 1000}.get(cues[i], 0):          # too close, or too few, to have fooled anybody
        return ''
    return f"{'Yet ' if ahead is l else ''}{ahead['n']} {'' if ahead is l else 'also '}{say}: {a} to {b}."


# ---- the rest ----------------------------------------------------------------------------------------------------------

def wilson(k, n):
    p, z = k / n, Z
    mid, half = (p + z * z / 2 / n) / (1 + z * z / n), z / (1 + z * z / n) * math.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return mid - half, mid + half


def chances():
    """How often a side in this position won: Echoes' 50 matches most like it."""
    todo = []
    par = {'ODI': (5.4, 7.6), 'T20': (8.3, 7.4)}            # runs an over, and wickets, in an ordinary innings
    end = lambda fmt, left: par[fmt][0] * (1.3 if left <= (10 if fmt == 'ODI' else 5) else 1)          # everybody knows sides hit out at the end
    spare = lambda d, left: min(10 - d, left + 2) / min(5, left + 2) - 1                              # and that eight wickets are no use in one over
    odi, t20 = 'in an ODI', 'in a T20 international'
    for over, runs, downs in ((10, (30, 40, 50, 60, 75), (0, 1, 2, 3, 4)), (25, (90, 110, 130, 160), (1, 2, 3, 4, 5)), (40, (160, 190, 220, 250), (3, 5, 7))):
        for r in runs:
            for d in downs:
                todo.append((f'{r}/{d} after {over} ODI', f'{r}/{d} after {over} overs', f'batting first {odi}', r / over / par['ODI'][0] - 1, -(d / over * 50 / par['ODI'][1] - 1)))
    for over, runs, downs in ((6, (30, 40, 50, 60, 70), (0, 1, 2, 3, 4)), (10, (55, 70, 85, 100), (1, 2, 3, 4, 5)), (15, (90, 110, 130, 150), (2, 4, 6))):
        for r in runs:
            for d in downs:
                todo.append((f'{r}/{d} after {over} T20', f'{r}/{d} after {over} overs', f'batting first {t20}', r / over / par['T20'][0] - 1, -(d / over * 20 / par['T20'][1] - 1)))
    for target, over, need, downs in ((180, 19, (6, 9, 12, 15, 18), (4, 6, 8)), (180, 18, (16, 20, 24, 30), (3, 5, 7)), (180, 15, (40, 50, 60, 70), (2, 4, 6)), (180, 10, (80, 95, 110), (1, 3, 5))):
        for r in need:
            for d in downs:
                left = 20 - over
                todo.append((f'{target - r}/{d} after {over} chasing {target} T20', f"{r} needed from the last {'over' if left == 1 else f'{left} overs'}", f"{10 - d} wickets left, chasing {target} {t20}", end('T20', left) / (r / left) - 1, spare(d, left)))
    for target, over, need, downs in ((260, 40, (50, 65, 80, 95), (3, 5, 7)), (260, 30, (100, 120, 140), (2, 4, 6)), (300, 25, (150, 170, 190), (1, 3, 5)), (260, 45, (25, 35, 45), (4, 6, 8))):
        for r in need:
            for d in downs:
                left = 50 - over
                todo.append((f'{target - r}/{d} after {over} chasing {target} ODI', f'{r} needed from the last {left} overs', f'{10 - d} wickets left, chasing {target} {odi}', end('ODI', left) / (r / left) - 1, spare(d, left)))
    r = subprocess.run(['node', str(ROOT / 'scripts/higher_echoes.js')], input=json.dumps([t[0] for t in todo]), capture_output=True, text=True, encoding='utf-8', check=True)
    facts = []
    for (text, n, s, rate, hand), (won, of, off, far) in zip(todo, json.loads(r.stdout)):
        if of < 50 or off > 0 or far > 1:                    # too few like it: Echoes says so too
            continue
        lo, hi = wilson(won, of)
        facts.append(dict(k=text, n=n, s=s[0].upper() + s[1:], v=won / of, lo=lo, hi=hi, size=won / of, show=f'{won} of {of} won', level=1 if 'last' in n or '10' in text else 2, cue=[rate, hand], left=10 - int(text.split('/')[1].split()[0]), to=['echoes', '?q=' + text.replace(' ', '%20').replace('/', '%2F')]))

    def why(w, l, wrong, right):
        both = 'We counted the 50 matches most like each.'
        if wrong == 0:
            return f"The other side looks better off for runs. {both}"
        if wrong == 1 and l['left'] > w['left']:
            return f"The other side has more wickets in hand. {both}"
        return both
    return {'chance': ('Which side wins more often?', 'chances', facts, why)}


def grounds():
    out, d = {}, read('grounds/grounds')
    for key, ask, fmt, f, least, up, down, cue in (
            ('gt20', 'Where do T20 runs come faster, whoever is playing?', 'T20', 'runs', 40, 'more', 'fewer', 'raw'),
            ('godi', 'Where do ODI runs come faster, whoever is playing?', 'ODI', 'runs', 15, 'more', 'fewer', 'raw'),
            ('gtest', 'Where do Test runs come faster, whoever is playing?', 'TEST', 'runs', 10, 'more', 'fewer', 'raw'),
            ('g6', 'Where are there more fours and sixes in T20s, whoever is playing?', 'T20', 'fours', 40, 'more', 'fewer', None),
            ('gspin', 'Where does spin get more of the wickets in Tests, for the bowlers used?', 'TEST', 'spinw', 10, 'more', 'fewer', None)):
        facts = []
        what = {'runs': 'runs a ball than usual', 'fours': 'boundaries a ball than usual', 'spinw': 'than usual'}[f]
        for g in d['grounds']:
            x = g['f'].get(fmt)
            if not x or x['n'] < least or f not in x['v']:
                continue
            v, h = x['v'][f]['now']
            facts.append(dict(k=g['id'], n=g['name'], s=f"{g['town']}, {g['country']}" if g['town'] not in g['name'] else g['country'], v=v, half=h, size=None, show=f"{abs(v) / 10:.0f}% {up if v > 0 else down} {what}" if abs(v) >= 5 else 'About usual',
                              level=2 if x['n'] >= 2 * least else 3, cue=[x['raw'] if cue else d['countries'].get(g['country'], {}).get(fmt, [0])[0]], raw=x['raw'], to=['grounds', f"#{g['id']}+{fmt}"]))

        def why(w, l, wrong, right, cue=cue):
            if cue and wrong is not None:
                return f"Plain scoring rates say the other way round. We take out who was batting and bowling."
            return 'That is after taking out who was batting and bowling.'
        out[key] = (ask, 'grounds', facts, why)
    return out


def seasons():
    d, out = read('arms-race/seasons'), {}
    names = {**d['names'], 'IPL': 'The IPL', 'BBL': 'The Big Bash', 'PSL': 'The Pakistan Super League', 'NTB': 'England’s T20 Blast', 'T20I': 'T20 internationals', 'CPL': 'The Caribbean Premier League', 'SAT': 'SA20'}
    facts = []
    for f, comp, season, v, n in d['rows']:
        if f == 'rr' and comp in ('IPL', 'BBL', 'PSL', 'NTB', 'T20I', 'CPL', 'SAT') and n >= 25:
            h = Z * 1.25 / math.sqrt(n)                       # a T20 match's runs an over vary by about 1.25 from the season's
            facts.append(dict(k=f'{comp}-{season}', n=f'{names[comp]} in {season}', s=f'{n} matches', v=v, half=h, size=None, show=f'{v:.2f} an over', level=2, comp=comp, season=season, cue=[season], to=['arms-race', '']))

    def why(w, l, wrong, right):
        return f"T20 scoring has risen almost everywhere, but not in step: this was {l['season'] - w['season']} year{'s' if l['season'] - w['season'] > 1 else ''} earlier." if wrong is not None else 'T20 scoring has risen almost everywhere.' if w['season'] > l['season'] else ''
    return {'season': ('Where did runs come faster?', 'seasons', facts, why)}


RECORD = {'runs': 'most {} runs', 'hundreds': 'most {} hundreds', 'caps': 'most {} matches', 'wickets': 'most {} wickets', 'fifers': 'most {} five-wicket hauls', 'ducks': 'most {} ducks', 'doubles': 'most {} double hundreds', 'nohundred': 'most {} runs without a hundred',
          'yruns': 'most {} runs in a year', 'yhundreds': 'most {} hundreds in a year', 'ywickets': 'most {} wickets in a year', 'score': 'highest {} score', 'mruns': 'most runs in one {}', 'mwickets': 'most wickets in one {}'}


def records():
    d, facts = read('records/records'), []
    for f, word in (('test', 'Test'), ('odi', 'ODI'), ('t20i', 'T20 international'), ('ipl', 'IPL')):
        for r in d['formats'][f]['records']:
            if r['key'] not in RECORD or not r.get('next'):
                continue
            p = r['next'][1]['p']
            if r['steps'][-1][0] >= 2025 or any(m[0] == r['who'] and m[1] > .004 for m in r['next'][1]['men']):
                continue
            facts.append(dict(k=f"{f}-{r['key']}", n=f"{r['who']}’s {num(r['value'])}", s=RECORD[r['key']].format(word)[0].upper() + RECORD[r['key']].format(word)[1:], v=p, half=.13, size=None, show=f"{pct(p) if .01 <= p <= .99 else 'Under 1%' if p < .01 else 'Over 99%'} to fall by {d['end'][1]}", level=1 if f in ('test', 'odi') else 2,
                              since=r['steps'][-1][0], cue=[-r['steps'][-1][0]], to=['records', '']))

    def why(w, l, wrong, right):
        return f"It is the older record too: it has stood since {w['since']}, the other since {l['since']}." if w['since'] < l['since'] else f"{l['n'].split('’')[0]}’s has stood since {l['since']}, {w['n'].split('’')[0]}’s since {w['since']}." if l['since'] < w['since'] else ''
    return {'record': (f"Which record is likelier to fall by {d['end'][1]}?", 'records', facts, why)}


# sayings put as things that happen, for the trials of Myth Lab that share one yardstick
WICKET = {'second-new-ball': ('The second new ball, just taken', 1), 'bat-last': ('Batting last', 1), 'six-then-out': ('The next ball after he hits a six', 1), 'first-ball': ('A batter’s very first ball', 1), 'nineties': ('A batter in his nineties', 1), 'get-him-early': ('A batter not yet in', 1),
          'opening': ('Opening the batting', 1), 'one-brings-two': ('Just after another wicket', 1), 'new-ball': ('The new ball', 1), 'change': ('Just after a bowling change', 1), 'hat-trick': ('The hat-trick ball', 1), 'after-fifty': ('Just after a batter’s fifty', 0),
          'stuck-on-nought': ('A batter stuck on nought', 1), 'after-hundred': ('Just after a batter’s hundred', 1), 'partner-follows': ('A batter who has just lost his partner', 1)}
CHANCE = {'home': ('Playing at home', 1), 'toss': ('Winning the toss', 1), 'bowl-first': ('Winning the toss and choosing to chase, not bat', 0)}


def collapses():
    facts = []
    for side, decade, inns, real, due, *_ in read('collapse/page')['sides']:
        if inns >= 60:
            lo, hi = wilson(real, inns)
            facts.append(dict(k=f'{side}-{decade}', n=f'{side} in the {decade}s', s=f'{inns} Test innings', v=real / inns, lo=lo, hi=hi, size=real / inns, show=f'{real} collapses, {pct(real / inns)} of innings', level=2, due=due / inns, cue=[due / inns], to=['collapse', '']))

    def why(w, l, wrong, right):
        return 'A collapse is five wickets for 30 runs or fewer.' + (f' Going by how good the batters were, we’d have expected more from {l["n"]}.' if w['due'] < l['due'] else '')
    return {'collapse': ('Which side collapsed more often in Tests?', 'collapses', facts, why)}


def myths():
    claims, out = {c['id']: c for c in read('myths/results')['claims']}, {}
    where = {'TEST': 'in Tests', 'ODI': 'in ODIs', 'T20': 'in T20s'}
    for key, ask, words, unit, more, less in (('wicket', 'When does a wicket come more often than the two men’s records suggest?', WICKET, 'wkt', '{:.0f}% likelier than expected', '{:.0f}% less likely than expected'),
                                              ('edge', 'Which lifts a side’s chance of winning more?', CHANCE, 'win', '{:.1f} points better', '{:.1f} points worse')):
        facts = []
        for i, (name, said) in words.items():
            for t in claims[i]['trials']:
                assert t['unit'] == unit, i
                v = t['est']
                if t['range'][1] - t['range'][0] > 45:
                    continue
                facts.append(dict(k=f"{i}-{t['fmt']}", n=name, s=where[t['fmt']][0].upper() + where[t['fmt']][1:], v=v, lo=t['range'][0], hi=t['range'][1], size=None, show=(more if v > 0 else less).format(abs(v)) if abs(v) >= .5 else 'No different', level=1 if key == 'edge' else 2, claim=i, say=claims[i]['say'],
                                  cue=[said + (0 if v > 0 else 0)], to=['myths', f'#say-{i}']))

        def why(w, l, wrong, right):
            return f"The old saying “{l['say']}” {'didn’t hold there' if l['v'] < 0 else 'holds, but by less'}." if l['claim'] != w['claim'] else f"The old saying “{w['say']}” isn’t equally true everywhere."
        out[key] = (ask, 'myths', facts, why)
    return out


def met():
    """Who got him out more often, in Tests: only batters whose whole Test careers are in our ball-by-ball files."""
    d, m, out = read('rivalry/TEST'), read('rivalry/met-TEST'), {}
    known = {x['slug']: x for x in PEOPLE.values()}
    t, balls = read('tests/tests_matchlevel'), Counter()
    p, c = t['bat_cols'].index('p'), t['bat_cols'].index('runs')
    for r in t['bat']:
        balls[t['players'][r[p]]] += r[c]
    whole = {x['slug'] for x in PEOPLE.values() if x.get('tr') and balls[x['short'].get('TEST')] >= .995 * x['tr']}          # every Test run he made is in the balls
    for i, rows in m.items():
        bat = d['men'][int(i)]
        if bat[1] not in known or bat[1] not in whole:
            continue
        facts = []
        for r in rows:
            b = d['men'][r[0]]
            if b[1] in known and r[1] >= 100:
                x = known[b[1]]
                facts.append(dict(k=x['id'], n=x['name'], s=f"{b[2]}, {r[1]} balls to him", v=r[3], half=1, size=r[3] or .5, show=f"{ {0: 'Never', 1: 'Once', 2: 'Twice'}.get(r[3], f'{r[3]} times')}, for {r[2]} runs", level=max(x['level'], known[bat[1]]['level']), man=x, balls=r[1],
                                  cue=[x['tw'], -x['tbav'] if x.get('tbav') else None], to=['rivalry', f'#test+{bat[1]}+{b[1]}']))
        if len(facts) > 1:
            out[f'met:{bat[1]}'] = (f"Who got {bat[0]} out more often in Tests?", 'met', facts, lambda w, l, wrong, right: tell(w, l, ('tw', 'tbav'), wrong, right))
    return out


# ---- questions ---------------------------------------------------------------------------------------------------------

PEOPLE = {}


def measures():
    PEOPLE.clear(), PEOPLE.update(men())
    return {**about_men(PEOPLE), **chances(), **grounds(), **seasons(), **records(), **collapses(), **myths(), **met()}


def ends(f):
    return (f['lo'], f['hi']) if 'lo' in f else (f['v'] - f['half'], f['v'] + f['half'])


def fair(w, l):
    """w is ahead of l by more than the doubt in both."""
    if not w['v'] > l['v'] or w['show'] == l['show']:
        return False
    if 'lo' in w or w['half']:
        return ends(w)[0] > ends(l)[1]
    a, b = sorted((abs(w['size']), abs(l['size'])))
    return b >= max(w.get('gap', 1.06), l.get('gap', 1.06)) * a and b - a >= (.03 if b < 1 else 0)


def wrong(w, l, spread):
    """How often a sensible guess is wrong, and the cue that misleads most and the one that helps most."""
    z = [(1.6 * (b - a) / s if a is not None and b is not None and s else None) for a, b, s in zip(w['cue'], l['cue'], spread)]
    p = [None if v is None else 1 / (1 + math.exp(-max(-30, min(30, v)))) for v in z]
    got = [(v, i) for i, v in enumerate(p) if v is not None]
    if not got:
        return .5, None, None
    hi, lo = max(got), min(got)
    return sum(v for v, _ in got) / len(got), hi[1] if hi[0] > .55 else None, lo[1] if lo[0] < .45 else None


def questions(M):
    """Every fair question that isn't dull, both ways round left to the draw."""
    out = []
    for key, (ask, cat, facts, why) in M.items():
        cues = list(zip(*(f['cue'] for f in facts)))
        spread = []
        for c in cues:
            v = [x for x in c if x is not None]
            mid = sum(v) / len(v) if v else 0
            spread.append(math.sqrt(sum((x - mid) ** 2 for x in v) / len(v)) if v else 0)
        rows = []
        for i, w in enumerate(facts):
            for l in facts:
                if not fair(w, l):
                    continue
                if w['level'] == l['level'] == 3 or cat == 'myths' and w['v'] <= 0:
                    continue
                s, bad, good = wrong(w, l, spread)
                if s < .125 and cat != 'myths':
                    continue
                if w.get('size') and s < .5 and max(abs(w['size']), abs(l['size'])) > 2.5 * min(abs(w['size']), abs(l['size'])):
                    continue
                if cat == 'men' and max(w['rank'], l['rank']) >= 50 and min(w['years'][1], l['years'][1]) + 15 < max(w['years'][0], l['years'][0]) + 15:
                    continue
                rows.append(dict(m=key, cat=cat, ask=ask, w=w, l=l, s=round(s, 2), level=max(w['level'], l['level']), why=why(w, l, bad, good) or ('What most people know of them points the same way.' if s < .45 else 'There was little to go on.')))
        out.append(rows)
    return out


def draw_pool(groups, rng, most):
    """A spread of them: every measure has a share, no man too often, and more of the surprising ones."""
    share = {'men': 1, 'chances': 7, 'grounds': 1, 'seasons': 2, 'records': 2.5, 'collapses': 2, 'myths': 1.2, 'met': .1}
    want = {id(g): share[g[0]['cat']] for g in groups if g}
    unit, out = most / sum(want.values()), []
    for g in groups:
        if not g:
            continue
        rows, used, got, tilt = sorted(g, key=lambda q: (rng.random() ** (1 / (.35 + q['s'])), q['w']['k'], q['l']['k']), reverse=True), Counter(), 0, Counter()
        for q in rows:
            if got >= unit * want[id(g)]:
                break
            if max(used[q['w']['k']], used[q['l']['k']]) >= (12 if q['cat'] in ('men', 'chances', 'met') else 6):
                continue
            if q['cat'] == 'chances':                        # a chase against a first innings: each must be the answer about as often, or the kind of match would give it away
                a, b = ('chasing' in q[x]['k'] for x in 'wl')
                if a != b and tilt[a] > tilt[b] + 3:
                    continue
                if a != b:
                    tilt[a] += 1
            used[q['w']['k']] += 1; used[q['l']['k']] += 1; got += 1
            out.append(q)
    rng.shuffle(out)
    return out


def pack_question(q, rng):
    """[question, category, how often the guess is wrong, level, link, why, first name, its line, its figure, second name, its line, its figure, which is higher]"""
    a, b, right = (q['w'], q['l'], 0) if rng.random() < .5 else (q['l'], q['w'], 1)
    page, rest = q['w']['to']
    if q['cat'] == 'men' and page != LAB:
        rest = f"#{a['to'][1]}+{b['to'][1]}"
    return [q['ask'], q['cat'], q['s'], q['level'], f'{page}/{rest}', q['why'], a['n'], a['s'], a['show'], b['n'], b['s'], b['show'], right]


def pack(o):
    z = zlib.compressobj(9, zlib.DEFLATED, -15)
    return base64.b64encode(z.compress(json.dumps(o, ensure_ascii=False, separators=(',', ':')).encode('utf-8')) + z.flush()).decode()


def unpack(s):
    return json.loads(zlib.decompress(base64.b64decode(s), -15).decode('utf-8'))


pair = lambda q: '|'.join(sorted((q['w']['k'], q['l']['k'])))


def draw_day(pool, day, log):
    """Ten for one date. log: {date: [[measure, one, other], ...]} of the days before it."""
    rng = random.Random(f'higher or lower {day}')
    met_, asked = set(), set()
    for d, rows in log.items():
        gone = (day - datetime.date.fromisoformat(d)).days
        for m, a, b in rows:
            if 0 < gone <= APART:
                met_.add('|'.join(sorted((a, b))))
            if 0 < gone <= REST:
                asked |= {(m, a), (m, b)}
    base = lambda m: m.split(':')[0]
    kinds = ['men'] * 6 + rng.sample(['chances', 'chances', 'grounds', 'seasons', 'records', 'collapses', 'myths', 'met'], 4)
    rng.shuffle(kinds)
    hard = [0, 0, *rng.sample([0, 0, 1, 1, 1], 5), *rng.sample([0, 1, 1], 3)]              # 1: the sensible guess is usually wrong
    levels = [1, 1, 1, 2, 2, 2, 2, 3, 3, 3]
    out, used, ms = [], set(), set()
    for i in range(10):
        for loose in range(4):                              # give way on the level first, then the surprise, then the kind
            rows = [q for q in pool if (q['level'] <= levels[i] if loose < 1 else q['level'] <= levels[i] + 1) and (loose > 2 or q['cat'] == kinds[i]) and (loose > 1 or (q['s'] >= .55 if hard[i] else q['s'] <= .42))
                    and base(q['m']) not in (ms if q['cat'] != 'chances' else ()) and not used & {q['w']['k'], q['l']['k']} and pair(q) not in met_ and not {(q['m'], q['w']['k']), (q['m'], q['l']['k'])} & asked]
            if rows:
                break
        by = defaultdict(list)                              # a measure first, then a question, so big measures don't crowd out small ones
        for q in rows:
            by[base(q['m'])].append(q)
        q = rng.choice(by[rng.choice(sorted(by))])
        out.append(q); used |= {q['w']['k'], q['l']['k']}; ms.add(base(q['m']))
    return [pack_question(q, rng) for q in out], [[q['m'], *sorted((q['w']['k'], q['l']['k']))] for q in out]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--read', type=int, default=0)
    ap.add_argument('--today', type=datetime.date.fromisoformat, default=None)
    a = ap.parse_args()
    groups = questions(measures())
    print(sum(map(len, groups)), 'fair questions;', {g[0]['m']: len(g) for g in groups if g and g[0]['cat'] != 'met'}, 'met:', sum(len(g) for g in groups if g and g[0]['cat'] == 'met'))
    today = a.today or max(FIRST, datetime.datetime.now(datetime.timezone.utc).date())
    rng = random.Random(f'pool {today}')
    pool = draw_pool(groups, rng, EACH * FILES)
    if a.read:
        for q in rng.sample(pool, a.read):
            print(f"[{q['m'][:12]} L{q['level']} {q['s']:.2f}] {q['ask']} {q['w']['n']} ({q['w']['s']}) {q['w']['show']} > {q['l']['n']} ({q['l']['s']}) {q['l']['show']} | {q['why']}")
        return
    OUT.mkdir(exist_ok=True)
    old = {f: json.loads((OUT / f'{f}.json').read_text(encoding='utf-8')) if (OUT / f'{f}.json').exists() else {} for f in ('days', 'log')}
    keep = lambda d: datetime.date.fromisoformat(d) <= today + datetime.timedelta(1)
    log = {d: r for d, r in old['log'].items() if keep(d) and (today - datetime.date.fromisoformat(d)).days <= APART + 5}
    days = {d: r for d, r in old['days'].get('days', {}).items() if keep(d) and (today - datetime.date.fromisoformat(d)).days <= 2}
    for i in range(AHEAD + 1):
        day = max(today, FIRST) + datetime.timedelta(i)
        if str(day) not in log:
            rows, log[str(day)] = draw_day(pool, day, log)
            days[str(day)] = pack(rows)
    write = lambda f, d: (OUT / f'{f}.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    write('days', dict(first=str(FIRST), drawn=str(today), through=max(f['last'] for f in read('refresh')['facts'].values() if 'last' in f), days=days))
    write('log', log)
    packed = [pack_question(q, rng) for q in pool]
    n = -(-len(packed) // FILES)
    for i in range(FILES):
        write(f'pool-{i}', dict(n=len(packed), q=pack(packed[i * n:(i + 1) * n])))
    print(len(packed), 'to play;', len(days), 'days;', {f.name: f.stat().st_size // 1024 for f in OUT.glob('*.json')}, 'KB')


if __name__ == '__main__':
    main()
