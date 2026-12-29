"""The pictures on the home page's numbers cards, drawn from the numbers themselves: data/home/{tests,white-ball,leagues,wins,grounds,world-cup,sides,long-game,records}.svg.

    python scripts/number_pictures.py        # refresh_all.py runs it after everything else and before build.py

tests       every Test batter with 50 innings or more, by average adjusted for his time: one dot each, stacked
white-ball  every IPL batter with 300 balls or more: balls faced across, Runs Added up
wins        the nine men who won their sides the most matches in Tests, ODIs and T20Is together, with the range on each
grounds     what an ordinary T20 side makes batting first at nine well-known grounds, with the range on each
world-cup   each side's chance of winning in 2027, with the range on each
sides       how far three ODI sides stood above or below their rivals, 1975 to now
arms-race       sixes in the middle overs, season by season (made by arms_page.py)
selection       what each man adds over the next man, side by side (made by sel_page.py)
captains-call   every third-innings declaration by overs left and lead (made by captain_page.py)
long-game   the odds of a win, a draw and a defeat through Headingley 2019
leagues     the league ladder: how far each T20 league's players are behind the IPL's, in runs a 100 balls
"""
from collections import defaultdict
from html import escape
import json
import math
from pathlib import Path
import packed

ROOT = Path(__file__).resolve().parent.parent
OUT, W, H = ROOT / 'data/home', 960, 540
PEACH, SOFT, WHITE, LINE = '#ffb27a', '#8fa6d8', '#ffffff', '#33446e'
FONT = 'font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"'


def read(path):
    return packed.loads((ROOT / path).read_text(encoding='utf-8'))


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


def scout():
    d = read('data/scout/scout.json')
    rows = sorted(((r[3], r[7] >= 30, m[0]) for m in d['men'].values() for r in m[2] if r[0] == 2015 and r[1] < 24), reverse=True)
    x = lambda v: 60 + 8.4 * v
    parts = [f'<path d="M{x(0):.0f} 470H{x(100):.0f}" stroke="{LINE}" stroke-width="2"/>', *(text(x(v), 510, f'{v}%', 24, SOFT, 'middle', 400) for v in (0, 50, 100))]
    held = {}
    for p, lasted, name in rows:                                     # stacked where the chances are close
        k = round(p / 4)
        held[k] = held.get(k, 0) + 1
        y = 470 - 26 * held[k]
        parts.append(f'<circle cx="{x(4 * k):.0f}" cy="{y}" r="11" fill="{PEACH if lasted else "none"}" stroke="{PEACH if lasted else SOFT}" stroke-width="3"/>')
    return svg(parts)


def twins():
    d = read('data/twins/test-bat.json')
    i = next(i for i, m in enumerate(d['men']) if m[1] == 'Rahul Dravid')
    a, b = d['men'][i], d['men'][d['twins']['card'][i][0][0]]
    rows = [k for k, t in enumerate(d['traits']) if not t[0].startswith('ball ')]
    x, y = lambda v: 480 + 130 * max(-3, min(3, v / 100)), lambda n: 120 + 46 * n
    parts = [f'<path d="M480 92V{y(len(rows) - 1) + 24}" stroke="{LINE}" stroke-width="2"/>', text(440, 60, a[1], 30, PEACH, 'end'), text(520, 60, b[1], 30, WHITE)]
    for m, col in ((b, WHITE), (a, PEACH)):
        parts += ['<path d="M' + 'L'.join(f'{x(m[9][k]):.0f} {y(n)}' for n, k in enumerate(rows)) + f'" fill="none" stroke="{col}" stroke-width="5" stroke-linejoin="round" opacity=".6"/>', *(dot(x(m[9][k]), y(n), 11, col) for n, k in enumerate(rows))]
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


def world_cup():
    d = read('data/world-cup/cup.json')
    rows = sorted(((v[5], *d['ranges'][t][2], t) for t, v in d['odds'].items()), reverse=True)[:9]
    x = lambda v: 330 + 480 * v / max(r[2] for r in rows)
    parts = [f'<path d="M{x(0):.0f} 36V504" stroke="{LINE}" stroke-width="2"/>']
    for i, (v, lo, hi, t) in enumerate(rows):
        y, col = 62 + i * 52, SOFT if i else PEACH
        parts += [text(300, y + 9, t, 26, WHITE if i else PEACH, 'end'), f'<path d="M{x(lo):.0f} {y}H{x(hi):.0f}" stroke="{col}" stroke-width="7" stroke-linecap="round" opacity=".45"/>', dot(x(v), y, 11, col),
                  text(840, y + 9, f'{100 * v:.0f}%', 26, col)]
    return svg(parts)


def sides():
    d = read('data/sides/odi.json')
    n = max(q for l in d['line'].values() for q, _, _ in l)
    x, y = lambda q: 60 + 670 * q / n, lambda v: 270 - 640 * v
    parts = [f'<path d="M60 {y(0):.0f}H900" stroke="{LINE}" stroke-width="2"/>']
    for t, col, wide in (('India', SOFT, 4), ('Australia', WHITE, 4), ('West Indies', PEACH, 7)):
        line, pen, last = d['line'][t], '', -9
        for q, v, _ in line:
            pen += f'{"L" if q == last + 1 else "M"}{x(q):.0f} {y(v):.0f}'
            last = q
        parts += [f'<path d="{pen}" fill="none" stroke="{col}" stroke-width="{wide}" stroke-linejoin="round"/>', text(x(last) + 16, y(line[-1][1]) + 9, t, 28, col)]
    parts += [text(x(q), 512, d['from_'] + q // 4, 24, SOFT, 'middle', 400) for q in range(20, n, 60)]
    return svg(parts)


def long_game():
    import base64
    index = read('data/long-game/index.json')
    t = next(t for t in index['tests'] if t[1] == '2019-08-22' and t[4] == 'Headingley')
    b = base64.b64decode(read(f'data/long-game/{t[1][:4]}.json')[t[0]]['odds'])
    a, d = [b[i] / 250 for i in range(0, len(b), 4)] + [float(t[6] == 0)], [b[i] / 250 for i in range(1, len(b), 4)] + [float(t[6] == 1)]
    x, y = lambda i: 40 + 880 * i / (len(a) - 1), lambda v: 40 + 460 * v
    line = lambda f: [f'{x(i):.0f} {y(f(i)):.0f}' for i in range(len(a))]
    top, low = line(lambda i: 1 - a[i] - d[i]), line(lambda i: 1 - a[i])
    band = lambda p, q, fill: f'<path d="M{"L".join(p)}L{"L".join(reversed(q))}Z" fill="{fill}"/>'
    return svg([band([f'{x(0):.0f} {y(0):.0f}', f'{x(len(a) - 1):.0f} {y(0):.0f}'], top, SOFT), band(top, low, LINE), band(low, [f'{x(0):.0f} {y(1):.0f}', f'{x(len(a) - 1):.0f} {y(1):.0f}'], PEACH),
                text(62, 84, t[3], 30, '#0a1024'), text(62, 480, t[2], 30, '#0a1024')])


def arms_race():
    """Sixes in the middle overs, every competition's seasons, climbing."""
    d = read('data/arms-race/seasons.json')
    rows = [r for r in d['rows'] if r[0] == 'six_mid' and r[2] >= 2008]
    last, top = max(r[2] for r in rows), max(r[3] for r in rows)
    x, y = lambda v: 50 + 860 * (v - 2008) / (last - 2008), lambda v: 490 - 430 * v / top
    out = []
    for c in dict.fromkeys(r[1] for r in rows):
        p = sorted((r[2], r[3]) for r in rows if r[1] == c)
        out.append(f'<polyline points="{" ".join(f"{x(a):.0f},{y(b):.0f}" for a, b in p)}" fill="none" stroke="{PEACH if c == "IPL" else SOFT}" stroke-width="{9 if c == "IPL" else 4}" stroke-linejoin="round" opacity="{1 if c == "IPL" else .6}"/>')
    return svg(sorted(out, key=lambda t: PEACH in t))


def selection():
    """The ten IPL sides, a column each: what each man of the best twelve adds over the next man."""
    clubs = read('data/selection/men.json')['comps']['IPL']['clubs']
    top = max(g for c in clubs.values() for g, _ in c['gaps'])
    x, y = lambda i: 70 + 830 * i / (len(clubs) - 1), lambda v: 480 - 420 * v / top
    return svg([f'<path d="M40 480H930" stroke="{SOFT}" stroke-width="3" opacity=".6"/>']
               + [f'<circle cx="{x(i):.0f}" cy="{y(g):.0f}" r="{10 if t else 13}" fill="{SOFT if t else PEACH}" opacity="{.7 if t else 1}"/>' for i, c in enumerate(clubs.values()) for g, t in c['gaps']])


def captains_call():
    d = read('data/captains-call/calls.json')
    i, j, e, l, low, n = (d['keys'].index(k) for k in ('left', 'lead', 'early', 'late', 'low', 'like'))
    x, y = lambda v: 60 + 850 * v / 240, lambda v: 490 - 430 * v / 720
    rows = sorted((r for r in d['rows'] if r[n] >= d['least']), key=lambda r: r[e] + r[l])
    costly = lambda r: r[e] + r[l] >= 2 and r[low] > 0
    return svg([f'<circle cx="{x(r[i]):.0f}" cy="{y(r[j]):.0f}" r="{11 if costly(r) else 8}" fill="{PEACH if costly(r) else SOFT}" opacity="{1 if costly(r) else .75}"/>' for r in rows])


def records():
    steps = next(r for r in read('data/records/records.json')['formats']['test']['records'] if r['key'] == 'score')['steps']
    x, y = lambda t: 40 + 880 * (t - 1877) / 149, lambda v: 470 - 380 * v / 400
    path, last = f'M{x(steps[0][0]):.0f} {y(steps[0][1]):.0f}', None
    for t, v, _ in steps[1:]:
        path += f'H{x(t):.0f}V{y(v):.0f}'
    names = {334: 'Bradman 334', 365: 'Sobers 365', 400: 'Lara 400'}
    return svg([f'<path d="{path}H920V470H{x(steps[0][0]):.0f}Z" fill="{SOFT}" opacity=".35"/>', f'<path d="{path}H920" fill="none" stroke="{PEACH}" stroke-width="5"/>']
               + [text(x(t) - 12, y(v) - 14, names[v], 26, '#ffffff', 'end') for t, v, _ in steps if v in names])


def unfinished():
    """Every drawn Test as a dot, by decade: as good as won at the foot, level at the top."""
    rows, parts = read('data/unfinished/page.json')['rows'], []
    by = {}
    for r in rows:
        by.setdefault(int(r[0][:3]) * 10, []).append(max(r[10], 100 - r[10]))
    for i, (d, v) in enumerate(sorted(by.items())):
        x = 62 + i * 58
        for lo, hi, fill, o in ((90, 101, PEACH, 1), (60, 90, SOFT, .8), (0, 60, SOFT, .35)):
            at = ''.join(f'M{x + (k % 4) * 12} {470 - (k // 4) * 13}h0' for k, t in enumerate(sorted(v, reverse=True)) if lo <= t < hi)
            parts.append(f'<path d="{at}" stroke="{fill}" stroke-width="9.6" stroke-linecap="round" opacity="{o}"/>')
        if d % 40 == 0:
            parts.append(text(x + 18, 512, f'{d}s', 24, anchor='middle'))
    return svg(parts)


def today():
    """Every date of the year as a square, brighter the more stories it has: a row a month."""
    parts = []
    for m in range(12):
        d = read(f'data/today/{m + 1:02d}.json')
        parts.append(text(40, 60 + m * 39, 'JFMAMJJASOND'[m], 22, SOFT))
        for k in sorted(d['n']):
            n = len(d['days'].get(k, []))
            parts.append(f'<rect x="{80 + (int(k) - 1) * 27}" y="{40 + m * 39}" width="22" height="26" rx="4" fill="{PEACH if n else LINE}" opacity="{(1, .3, .45, .6, .8, 1)[n]}"/>')
    return svg(parts)


def watch():
    """South Africa's chase in the 2024 World Cup final: runs ahead of an even match, ball by ball, as The Second Screen draws it."""
    from watch_replay import ahead, rule
    m, p = read('data/watch/replays.json')[0], rule()
    pts = [(n, ahead(p, 120 - n, w, t - r, t)) for _, inn, _, r, w, n, t in m['steps'] if inn and 30 <= n < 120 and w < 10]
    x, y = lambda n: 60 + 850 * (n - 30) / 90, lambda v: 300 - 8.5 * v
    top = max(pts, key=lambda q: q[1])
    return svg([f'<path d="M60 {y(0):.0f}H910" stroke="{SOFT}" stroke-width="3" stroke-dasharray="10 10"/>',
                f'<path d="M{" L".join(f"{x(a):.0f} {y(b):.0f}" for a, b in pts)}" fill="none" stroke="{PEACH}" stroke-width="7" stroke-linejoin="round" stroke-linecap="round"/>',
                f'<circle cx="{x(pts[-1][0]):.0f}" cy="{y(pts[-1][1]):.0f}" r="12" fill="{PEACH}"/>',
                text(x(top[0]), y(top[1]) - 24, f'{top[1]:.0f} runs ahead', 27, '#ffffff', 'middle'), text(60, y(0) + 36, 'Even', 24, SOFT), text(60, 520, 'Over 5', 22), text(910, 520, 'Over 20', 22, anchor='end')])


def one_fifty():
    """Of every 100 wickets, how many were bowled: a year a speck, a decade a point."""
    p = read('data/one-fifty/page.json')
    m = p['measures']['bowled']
    x, y = lambda t: 50 + 850 * (t - 1877) / 149, lambda v: 480 - 8.6 * v
    n = dict(p['years'])
    parts = [f'<circle cx="{x(t):.0f}" cy="{y(v):.0f}" r="{2 + n[t] ** .5 / 1.6:.1f}" fill="{SOFT}" opacity=".4"/>' for t, v in m['years'] if v < 54]
    at = [(x(c['d'] + (3 if c['d'] == 1880 else 4.5 if c['d'] < 2020 else 3)), y(v)) for c, v in zip(p['chapters'], m['decades'])]
    parts.append(f'<path d="M{" L".join(f"{a:.0f} {b:.0f}" for a, b in at)}" fill="none" stroke="{PEACH}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round"/>')
    parts += [text(at[0][0] + 20, at[0][1] - 26, f'{m["decades"][0]:.0f} in 100 bowled', 27, '#ffffff'), text(at[-1][0], at[-1][1] - 34, f'{m["decades"][-1]:.0f}', 27, '#ffffff', 'middle')]
    return svg(parts + [text(x(t), 520, t, 22, anchor='middle') for t in (1900, 1950, 2000)])


def against_all_odds():
    """A thousand days, and the one that shouldn't have been."""
    at = [(70 + 21 * i, 25 + 21 * j) for j in range(24) for i in range(42)][:1000]
    lit = at[16 * 42 + 27]
    dull = ''.join(f'M{x} {y}h0' for x, y in at if (x, y) != lit)
    return svg([f'<path d="{dull}" stroke="{SOFT}" stroke-width="7" stroke-linecap="round" opacity=".45"/>', dot(*lit, 17, PEACH)])


def away():
    """What a Test batter should make in each country against an ordinary tour, hardest first."""
    now = sorted(read('data/away/page.json')['kinds']['TEST_bat']['now'].items(), key=lambda x: x[1])
    most = max(abs(v) for _, v in now)
    parts = [f'<path d="M500 30V530" stroke="{SOFT}" stroke-width="2" opacity=".6"/>']
    for i, (c, v) in enumerate(now):
        w, y = 330 * abs(v) / most, 32 + 50 * i
        parts.append(f'<rect x="{500 - w if v < 0 else 500:.0f}" y="{y}" width="{max(w, 3):.0f}" height="32" rx="5" fill="{PEACH if i < 2 else SOFT}"/>')
        parts.append(text(516 if v < 0 else 484, y + 26, c, 27, '#ffffff' if i < 2 else WHITE, 'start' if v < 0 else 'end'))
    return svg(parts)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in (('tests', tests), ('white-ball', white_ball), ('leagues', leagues), ('wins', wins), ('grounds', grounds), ('world-cup', world_cup), ('twins', twins), ('scout', scout), ('sides', sides), ('long-game', long_game), ('records', records), ('watch', watch), ('unfinished', unfinished), ('150', one_fifty), ('today', today), ('against-all-odds', against_all_odds), ('away', away)):
        (OUT / f'{name}.svg').write_text(draw(), encoding='utf-8', newline='\n')
        print(name, f'{(OUT / f"{name}.svg").stat().st_size / 1024:.0f} KB')


if __name__ == '__main__':
    main()
