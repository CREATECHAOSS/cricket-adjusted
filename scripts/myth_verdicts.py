"""Myth Lab: turn what the trials found into verdicts, by the rule in scripts/myth_claims.py, and write data/myths/results.json.

    python scripts/myths.py verdicts
"""
import json
import math
from pathlib import Path

from myth_claims import CHANGES, CLAIMS, SECTIONS, UNTESTABLE
from myth_data import OUT
from myth_words import GAPS, INNINGS, MEASURES, NO_DRAWING, OVERS, PAIR, READING, REPEAT, VALUE, WORDS

FMTS = ('TEST', 'ODI', 'T20')
DEST = Path(__file__).resolve().parent.parent / 'data' / 'myths' / 'results.json'
LAST = '2026-12-21'                          # the newest match behind the tables; change it when they are built again (by hand)
RATE, POWER = .05, 2.8                       # Benjamini-Hochberg; 2.8 standard errors is what an 80% chance of a clear answer needs


def chance(z):
    return math.erfc(abs(z) / math.sqrt(2))


def cutoff(ps, rate=RATE):
    """The largest p that is still clear when all of them are judged together."""
    ps = sorted(ps)
    return max((p for i, p in enumerate(ps, 1) if p <= rate * i / len(ps)), default=0)


def root(v):
    return math.copysign(math.sqrt(abs(v)), v)


def judge(est, se, tiny, cut, look=None, equal=False):
    """The rule. est: above zero is the belief's way. look: the same number on the look part, or None where there isn't one."""
    lo, hi = est - 1.96 * se, est + 1.96 * se
    clear = chance(est / se) <= cut and (look is None or look * est > 0)
    if equal:                                 # the belief is that two things are the same
        return 'true' if max(abs(lo), abs(hi)) < tiny else 'false' if clear and abs(est) >= tiny else "can't tell"
    if clear and est >= tiny:
        return 'true'
    if clear and est > 0:
        return 'true but tiny'
    if clear and -est >= tiny:
        return 'backwards'
    return 'false' if hi < tiny else "can't tell"


def num(x):
    x = abs(x)
    return f'{x:.0f}' if x >= 9.95 else f'{x:.1f}'


def sentence(claim, est):
    yes, no = REPEAT if claim['unit'] == 'repeat' else WORDS[claim['id']]
    return (yes if est >= 0 else no).replace('{x}', num(est))


UNIT = {'wkt': '% likelier', 'r100': 'runs per 100 balls', 'win': 'points of win chance', 'pts': 'points', 'avg': '%', 'repeat': '% comes back', 'runs': 'runs', 'pair': '%'}


def build(load=lambda part, f: json.load(open(OUT / f'{part}_{f}.json', encoding='utf-8'))):
    look, confirm = ({f: load(p, f) | load(f'pairs_{p}', f) for f in FMTS} for p in ('look', 'confirm'))
    trials = []
    for n, c in enumerate(CLAIMS):
        for f in FMTS:
            if f not in c['par']:
                continue
            r, l = confirm[f].get(c['id']), look[f].get(c['id'])
            tiny = c['tiny'][f] if isinstance(c['tiny'], dict) else c['tiny']
            used = c['seen'].get(f) == ''                       # looked at before, and no fresh matches to settle it
            t = dict(claim=c['id'], fmt=f, unit=c['unit'], tiny=tiny, **r, look=None if l is None else [l['est'], l['se']])
            t['used'] = used
            swing = confirm[f]['_']['swing']
            if t['win'] is None and t['runs'] is not None:
                t['win'] = t['runs'] * swing
            elif t['runs'] is None and t['win'] is not None:
                t['runs'] = t['win'] / swing
            trials.append((c, t))
    cut = cutoff([chance(t['est'] / t['se']) for c, t in trials if not t['used']])
    for c, t in trials:
        t['p'] = chance(t['est'] / t['se'])
        spread = t['unit'] == 'pair'                         # how widely pairs differ is judged as a variance, and shown as its square root
        t['verdict'] = "can't tell" if t['used'] else judge(t['est'], t['se'], t['tiny'] ** 2 if spread else t['tiny'], cut, t['look'] and t['look'][0], t.get('equal', False))
        t['range'] = [t['est'] - 1.96 * t['se'], t['est'] + 1.96 * t['se']]
        t['missed'] = POWER * t['se']
        if spread:
            t['square'] = [t['est'], t['se']]
            t['est'], t['missed'], t['range'], t['look'] = root(t['est']), root(t['missed']), [root(x) for x in t['range']], [root(t['look'][0]), None]
        t['says'] = sentence(c, float(f"{t['est']:.4g}"))              # the number as it is published
    claims = []
    for c in CLAIMS:
        mine = [t for k, t in trials if k is c]
        kinds = {t['verdict'] for t in mine}
        claims.append(dict(id=c['id'], section=c['section'], say=c['say'], how=c['how'], unit=c['unit'], act=c['act'], seen=c['seen'], reading=READING.get(c['id'], ''),
                           verdict=kinds.pop() if len(kinds) == 1 else 'depends', trials=[tidy(t) for t in mine]))
    count = {}
    for _c, t in trials:
        count[t['verdict']] = count.get(t['verdict'], 0) + 1
    return dict(claims=claims, sections=SECTIONS, untestable=[dict(say=a, why=b) for a, b in UNTESTABLE], changes=CHANGES, counts=count, cut=cut,
                formats={f: {k: confirm[f]['_'][k] for k in ('cost', 'swing', 'matches', 'balls', 'ball_matches')} | {'look_matches': look[f]['_']['matches'], 'look_balls': look[f]['_']['balls']} for f in FMTS},
                costly=costly(claims), last=LAST)


def tidy(t):
    out = {}
    for k, v in drawing(t).items():
        out[k] = float(f'{v:.4g}') if isinstance(v, float) else [float(f'{x:.4g}') if isinstance(x, float) else x for x in v] if isinstance(v, list) and k != 'bars' else v
    out['bars'] = [[b[0], *(float(f'{x:.4g}') for x in b[1:])] for b in out['bars']]
    return out


def drawing(t):
    """The slices behind a trial, named the way a reader would: `measure` says what the numbers are, `by` what the slices are."""
    t, i = dict(t), t['claim']
    axis, bars = t.pop('axis', ''), [b for b in t['bars'] if all(x == x for x in b[1:])]
    if i in PAIR:
        bars = [[n, *b[1:]] for n, b in zip(PAIR[i], bars)]
    if axis in OVERS:
        bars = [['–'.join(str(int(x) + 1) for x in b[0].split('–')), *b[1:]] for b in bars]
    if axis == 'innings':
        bars = [[INNINGS[int(b[0])], *b[1:]] for b in bars]
    if i in NO_DRAWING or [b[0] for b in bars] == ['compared with', 'on trial']:           # nothing in it that the result itself doesn't show
        bars = []
    return dict(t, bars=bars, by='' if axis in MEASURES else axis, measure=MEASURES.get(axis) or VALUE.get(i) or VALUE[t['unit']], gap=i in GAPS)


def costly(claims):
    """Beliefs that came out backwards and that sides act on, by the win chance given away a match."""
    out = [(c['id'], t['fmt'], abs(t['win'])) for c in claims if c['act'] for t in c['trials'] if t['verdict'] == 'backwards' and t['win'] is not None]
    return [list(x[:2]) for x in sorted(out, key=lambda x: -x[2])]


def picture(r):
    """The home page's card: a tile for every trial. Same night-blue ground as the other pictures there (scripts/number_pictures.py)."""
    look = {'true': '#62B49B', 'true but tiny': '#D3AE57', 'false': '#E6ECFA', 'backwards': '#FF9C7D', "can't tell": None}
    got = [t['verdict'] for v in look for c in r['claims'] for t in c['trials'] if t['verdict'] == v]
    wide, step = 20, 43
    tiles = []
    for i, v in enumerate(got):
        x, y, fill = 52 + i % wide * step, 14 + i // wide * step, look[v]
        tiles.append(f'<rect x="{x}" y="{y}" width="34" height="34" rx="6" ' + (f'fill="{fill}"/>' if fill else 'fill="none" stroke="#33446e" stroke-width="2.5"/>'))
    head = ('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/>'
            '<stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>')
    return head + '\n' + '\n'.join(tiles) + '</svg>\n'


def main():
    r = build()
    DEST.parent.mkdir(parents=True, exist_ok=True)
    DEST.write_text(json.dumps(r, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    (DEST.parent.parent / 'home' / 'myths.svg').write_text(picture(r), encoding='utf-8', newline='\n')
    print(r['counts'], 'cut', round(r['cut'], 4), len(DEST.read_bytes()) // 1024, 'KB')
    for c in r['claims']:
        for t in c['trials']:
            print(f"{c['id']:20s}{t['fmt']:5s}{t['verdict']:14s}{t['est']:8.1f} [{t['range'][0]:.1f}, {t['range'][1]:.1f}] tiny {t['tiny']}  win {t['win'] if t['win'] is None else round(t['win'], 2)}  look {t['look'] and round(t['look'][0], 1)}")
    print('costly', r['costly'])


if __name__ == '__main__':
    main()
