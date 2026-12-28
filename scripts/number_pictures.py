"""The pictures on the home page's numbers cards, drawn from the numbers themselves: data/home/{tests,white-ball,leagues,wins,grounds}.svg.

    python scripts/number_pictures.py        # refresh_all.py runs it after everything else and before build.py

tests       every Test batter with 50 innings or more, by average adjusted for his time: one dot each, stacked
white-ball  every IPL batter with 300 balls or more: balls faced across, Runs Added up
wins        the nine men who won their sides the most matches in Tests, ODIs and T20Is together, with the range on each
grounds     what an ordinary T20 side makes batting first at nine well-known grounds, with the range on each
leagues     the league ladder: how far each T20 league's players are behind the IPL's, in runs a 100 balls
"""
from collections import defaultdict
from html import escape
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT, W, H = ROOT / 'data/home', 960, 540
PEACH, SOFT, WHITE, LINE = '#ffb27a', '#8fa6d8', '#ffffff', '#33446e'
FONT = 'font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"'


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def text(x, y, s, size=26, fill=WHITE, anchor='start', weight=600):
    return f'<text x="{x:.0f}" y="{y:.0f}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(str(s))}</text>'


def dot(x, y, r, fill, opacity=1.0):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}"' + (f' opacity="{opacity}"' if opacity < 1 else '') + '/>'


def svg(parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" {FONT}><defs><linearGradient id="g" x2="0" y2="1">'
            f'<stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="{W}" height="{H}" fill="url(#g)"/>\n'
            + '\n'.join(parts) + '\n</svg>\n')


def tests():
    rows = [r for r in read('data/tests/alltime_batting.json')['rows'] if r['inns'] >= 50]
    base, x = 448, lambda v: 60 + v * 8.6
    parts, stack = [f'<path d="M60 {base + 12}H900" stroke="{LINE}" stroke-width="2"/>'], defaultdict(int)
    best = max(rows, key=lambda r: r['adj_avg'])
    most = max(sum(int(r['adj_avg']) == v for r in rows) for v in range(100))
    step = min(11, 330 / most)
    for r in sorted(rows, key=lambda r: r['adj_avg']):
        v = int(r['adj_avg'])
        top = r is best
        parts.append(dot(x(v + .5), base - stack[v] * step, 9 if top else 4, PEACH if top else SOFT))
        stack[v] += 1
    parts += [text(x(v), base + 48, v, 24, SOFT, 'middle', 400) for v in (0, 20, 40, 60, 80, 100) if x(v) <= 930]
    parts += [text(910, base - 34, best['player'].split()[-1], 34, PEACH, 'end')]
    return svg(parts)


def white_ball():
    d = read('data/white-ball/wb_ml_IPL.json')
    c = {k: i for i, k in enumerate(d['bat_cols'])}
    sums = defaultdict(lambda: [0, 0.0])
    for r in d['bat']:
        sums[r[c['p']]][0] += r[c['balls']]
        sums[r[c['p']]][1] += r[c['v']]
    pts = {p: v for p, v in sums.items() if v[0] >= 300}
    wide, hi, lo = max(v[0] for v in pts.values()), max(v[1] for v in pts.values()), min(v[1] for v in pts.values())
    x, y = lambda b: 60 + 800 * b / wide, lambda v: 60 + 420 * (hi - v) / (hi - lo)
    parts = [f'<path d="M60 {y(0):.0f}H900" stroke="{LINE}" stroke-width="2"/>', text(900, y(0) - 12, 'average', 22, SOFT, 'end', 400)]
    names = sorted(pts, key=lambda p: -pts[p][1])[:3]
    parts += [dot(x(b), y(v), 9 if p in names else 5, PEACH if p in names else SOFT, 1 if p in names else .75) for p, (b, v) in sorted(pts.items(), key=lambda t: t[1][1])]
    far = max(names, key=lambda p: pts[p][0])                       # his name goes on the right, the others' on the left
    for p in names:
        name = d['players'][p]
        parts.append(text(x(pts[p][0]) + (18 if p == far else -18), y(pts[p][1]) + 9, name if isinstance(name, str) else name[0], 28, PEACH, 'start' if p == far else 'end'))
    return svg(parts)


def leagues():
    rows = sorted(read('data/leagues/t20_global.json')['ladder'], key=lambda r: -r['strength'])
    lo = min(r['strength'] - r['strength_moe'] for r in rows)
    x, step = lambda v: 890 - 720 * v / lo, 448 / len(rows)
    parts = [f'<path d="M{x(0):.0f} 36V504" stroke="{LINE}" stroke-width="2"/>']
    for i, r in enumerate(rows):
        y, col = 58 + i * step, PEACH if i == 0 else SOFT
        parts += [f'<path d="M150 {y:.0f}H{x(r["strength"]):.0f}" stroke="{LINE}" stroke-width="2" stroke-dasharray="2 7"/>', text(48, y + 9, r['code'], 26, WHITE if i else PEACH),
                  f'<path d="M{x(r["strength"] - r["strength_moe"]):.0f} {y:.0f}H{x(r["strength"] + r["strength_moe"]):.0f}" stroke="{col}" stroke-width="7" stroke-linecap="round" opacity=".45"/>', dot(x(r['strength']), y, 11, col)]
    return svg(parts)


def wins():
    d = read('data/wins/players.json')
    c = {k: i for i, k in enumerate(d['cols'])}
    rows = sorted(((sum(f[c['bat']] + f[c['bowl']] for f in p[3].values()), sum(f[c['half']] ** 2 for f in p[3].values()) ** .5, p[1]) for p in d['players']), reverse=True)[:9]
    x = lambda v: 330 + 560 * v / max(w + h for w, h, _ in rows)
    parts = [f'<path d="M{x(0):.0f} 36V504" stroke="{LINE}" stroke-width="2"/>']
    for i, (w, h, name) in enumerate(rows):
        y, col = 62 + i * 52, PEACH if i == 0 else SOFT
        parts += [text(x(0) - 22, y + 9, name.split(' ', 1)[-1], 28, WHITE if i else PEACH, 'end'), f'<path d="M{x(0) + 8:.0f} {y}H{x(w):.0f}" stroke="{LINE}" stroke-width="2" stroke-dasharray="2 7"/>',
                  f'<path d="M{x(w - h):.0f} {y}H{x(w + h):.0f}" stroke="{col}" stroke-width="7" stroke-linecap="round" opacity=".45"/>', dot(x(w), y, 11, col)]
    return svg(parts)


def grounds():
    d = read('data/grounds/grounds.json')
    par = lambda v: d['meta']['rates']['T20']['total'] * math.exp(d['meta']['pull'] * v / 1000)
    seen = {g['id']: (g['name'], *g['f']['T20']['v']['runs']['now']) for g in d['grounds'] if 'T20' in g['f']}
    rows = sorted((seen[i] for i in ('chinnaswamy', 'jaipur', 'oval', 'wankhede', 'mcg', 'newlands', 'lords', 'chepauk', 'dubai')), key=lambda r: -r[1])
    lo, hi = min(par(v - h) for _, v, h in rows), max(par(v + h) for _, v, h in rows)
    x = lambda v: 400 + 420 * (v - lo) / (hi - lo)
    parts = [f'<path d="M{x(par(0)):.0f} 36V504" stroke="{LINE}" stroke-width="2"/>']
    for i, (name, v, h) in enumerate(rows):
        y, col = 62 + i * 52, PEACH if i in (0, len(rows) - 1) else SOFT
        parts += [text(330, y + 9, name.replace(' Stadium', '').replace(' International', ''), 26, PEACH if col == PEACH else WHITE, 'end'), f'<path d="M{x(par(v - h)):.0f} {y}H{x(par(v + h)):.0f}" stroke="{col}" stroke-width="7" stroke-linecap="round" opacity=".45"/>',
                  dot(x(par(v)), y, 11, col), text(850, y + 9, f'{par(v):.0f}', 26, col)]
    return svg(parts)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in (('tests', tests), ('white-ball', white_ball), ('leagues', leagues), ('wins', wins), ('grounds', grounds)):
        (OUT / f'{name}.svg').write_text(draw(), encoding='utf-8', newline='\n')
        print(name, f'{(OUT / f"{name}.svg").stat().st_size / 1024:.0f} KB')


if __name__ == '__main__':
    main()
