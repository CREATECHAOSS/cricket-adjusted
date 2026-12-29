"""Past matches to play through The Second Screen, and what each step should say, worked out here from the source files and formulas.

    python scripts/heavy.py --need 1 scripts/watch_replay.py            # .refresh/watch/replays.json (many) and data/watch/replays.json (a few, kept)
    node scripts/test_watch.js .refresh/watch/replays.json              # plays them all through assets/watch-core.js

Needs .refresh/great (great_model.py states) and .refresh/long (long_model.py). It shares no code with the page: the score comes from the
ball files, T20 figures from rain_rule.py with the published numbers, and Test chances from the published table read again here.
Each step kept: [balls played, innings, side batting, runs, wickets, balls gone or a Test's balls left, target or lead]. Those are facts, so the
kept file never changes; expect() adds the figures from today's published numbers: a T20's total or lead and chance, or a Test's three chances.
"""
import base64
import json
from pathlib import Path

import numpy as np
import pandas as pd

from great_model import read
from rain_rule import chance, z_score

ROOT = Path(__file__).resolve().parent.parent
RAIN = json.loads((ROOT / 'data/rain/rain.json').read_text(encoding='utf8'))
TABLE = json.loads((ROOT / 'data/long-game/table.json').read_text(encoding='utf8'))
CHECK = json.loads((ROOT / 'data/watch/check.json').read_text(encoding='utf8'))
ODDS = np.frombuffer(base64.b64decode(TABLE['odds']), 'u1').reshape(4, len(TABLE['lead']), len(TABLE['wkts']), len(TABLE['left']), 2) / 250
FINAL = '2024-06-29'                              # the page's example
HEADINGLEY, MOHALI = ('2019-08-22', 'England'), ('2022-03-04', 'India')      # a chase to the last wicket, and a follow-on


def rule():
    r = RAIN['rule']
    return dict(Z=r['Z'], b=r['b'], F=np.array(r['F']), a=r['a'], c0=r['c0'], c1=r['c1'], shift=np.array(r['d']), flat=r['n'])


def heading(left, down, score):
    f = RAIN['first']
    run = lambda u, w: 0 if w >= 10 else f['Z'] * f['F'][w] * (1 - np.exp(-f['b'] * u / 6 / f['F'][w]))
    m = run(left, down)
    return score + ((score + f['K']) / (max(run(120, 0) - m, 1) + f['K'])) ** f['power'] * m


def ahead(p, left, down, need, target):
    """Runs to spare over an even match: where the formula's z is nought."""
    z = lambda n: z_score(p, left / 6, np.array(down), n, target, 160., 20)
    return float(z(0.) / (z(0.) - z(1.)) - need)


def table(inn, lead, wkts, left):
    if inn == 3 and lead > 0:
        return [1., 0., 0.]
    if left <= 0:
        return [0., 1., 0.]
    L, T = np.array(TABLE['lead'], float), np.array(TABLE['left'], float)
    o = ODDS[inn, :, wkts]
    v = [np.interp(np.clip(lead, L[0], L[-1]), L, [np.interp(min(left, T[-1]), T, row) for row in o[:, :, c]]) for c in (0, 1)]
    return [v[0], v[1], max(0, 1 - v[0] - v[1])]


def letter(tot, wkt, fair, state):
    if fair and wkt and not tot:
        return 'W'
    if fair and not wkt and 0 <= tot <= 7:
        return str(tot)
    return 'x' if not fair and tot == 1 and not wkt else '[%s]' % '.'.join('' if v is None else str(v) for v in state)


def white(g, x, m, every):
    """One T20 or ODI. x: its balls in order."""
    full, log, steps, i = 120 if g == 'T20' else 300, [], [], 0
    for inn in (0, 1):
        r = w = n = 0
        target = int(m.s) + 1
        for q in x[x.inn == inn].itertuples():
            r, w, n = r + q.tot, w + q.wkt, n + q.fair
            log.append(letter(q.tot, q.wkt, q.fair, (inn, inn, r, w, n, target if inn else None, None, None)))
            i += 1
            left, live = full - n, w < 10 and n < full and not (inn and r >= target)
            if i % every and live:
                continue
            steps.append([i, inn, inn, int(r), int(w), int(n), target if inn else 0])
        if not inn:
            log.append('N')
            i += 1
    y = {0.: 0, 1.: 1, .5: None}[float(m.won2)]
    return dict(f=g, c=m.comp if g == 'T20' else 'ODI', id=str(m.mid), date=m.date, names=[m.bat, m.bat2], start='0.0.0.0.0...', log=''.join(log), steps=steps, won=y)


def test(x, t, every):
    """One Test. The clock counts legal balls: 2,700 on paper."""
    log, steps, i, left, last, made = [], [], 0, 2700, None, [0, 0]
    for inn, b in x.groupby('inn', sort=True):
        side = int(b.side.iloc[0])
        if last is not None:
            log.append('F' if side == last else 'N')
            i += 1
        last, r, w = side, 0, 0
        for q in b.itertuples():
            fair = int(q.extras) - int(q.byes) <= 0
            tot, wkt = int(q.runs) + int(q.extras), int(bool(q.kind) and q.kind not in ('retired hurt', 'retired not out'))
            r, w, made[side] = r + tot, w + wkt, made[side] + tot
            left -= fair
            if left <= 0:
                return None
            lead = made[side] - made[1 - side]
            log.append(letter(tot, wkt, fair, (inn, side, r, w, 0, None, lead, left)))
            i += 1
            over = w >= 10 or (inn == 3 and lead > 0)
            if (i % every and not over) or (w >= 10 and inn < 3):
                continue
            steps.append([i, int(inn), side, r, w, left, lead])
    return dict(f='TEST', c='TEST', id=str(t.mid), date=t.date, names=[t.first, t.second], start='0.0.0.0.0..0.2700', log=''.join(log), steps=steps, won={0: 0, 2: 1}.get(int(x.end.iloc[0])), drawn=int(x.end.iloc[0]) == 1)


def expect(matches):
    """What the page should say at each step, from the published numbers."""
    shown, p = [tuple(map(int, k.split('-'))) for k, v in CHECK['parts'].items() if v['shown'] and '-' in k], rule()
    for m in matches:
        m['want'] = []
        for _, inn, _, r, w, n, x in m['steps']:
            want, left = [], 120 - n
            if m['f'] == 'TEST' and w < 10 and not (inn == 3 and x > 0) and n > 0:
                want = [round(float(v), 7) for v in table(inn, x, w, n / 6)]
            elif m['f'] == 'T20' and 30 <= n < 120 and w < 10 and not (inn and r >= x):
                if not inn:
                    want = [round(float(heading(left, w, r)), 5)]
                else:
                    want = [round(ahead(p, left, w, x - r, x), 5)]
                    if left > CHECK['quiet'] and any(a <= left <= b for a, b in shown):
                        want.append(round(float(chance(p, left / 6, np.array(w), x - r, x, 'T20')), 7))
            m['want'].append(want)
    return matches


def main():
    many, few, r = [], [], np.random.default_rng(3)
    for g, n, keep in (('T20', 1200, 5), ('ODI', 200, 2)):
        d, m = read(g)
        m = m.set_index('m', drop=False)
        ids = list(r.choice(m.index[(m.year >= 2008)], n, replace=False))
        star = m.index[(m.date == FINAL) & (m.comp == 'T20I')].tolist() if g == 'T20' else []
        for j, k in enumerate(star + ids):
            x = d[d.m == k]
            many.append(white(g, x, m.loc[k], 1))
            if j < keep:
                few.append(white(g, x, m.loc[k], 7 if g == 'T20' else 15))
    index = json.loads((ROOT / 'data/long-game/index.json').read_text(encoding='utf8'))['tests']
    rows = [pd.Series(dict(mid=str(t[0]), date=t[1], first=t[2], second=t[3])) for t in index]
    stars = [t for t in rows if any(t.date == a and b in (t['first'], t['second']) for a, b in (HEADINGLEY, MOHALI))]
    pick = [rows[i] for i in r.choice(len(rows), 150, replace=False)]
    files, got = {}, 0
    for j, t in enumerate(stars + pick):
        y = t.date[:4]
        if y not in files:
            files.clear()
            files[y] = pd.read_parquet(ROOT / f'.refresh/long/balls_{y}.parquet', columns=['mid', 'inn', 'side', 'runs', 'extras', 'byes', 'kind', 'end'])
        x = files[y][files[y].mid.astype(str) == t.mid]
        a = test(x, t, 1) if len(x) else None
        if a:
            many.append(a)
            got += 1
            if j < len(stars):
                few.append(test(x, t, 60))
    print(len(many), 'matches,', got, 'Tests,', sum(len(a['steps']) for a in many), 'steps; kept', [(a['f'], a['date'], *a['names']) for a in few])
    for path, v in ((ROOT / '.refresh/watch/replays.json', expect(many)), (ROOT / 'data/watch/replays.json', few)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(v, separators=(',', ':'), ensure_ascii=False), encoding='utf8', newline='\n')
        print(path.name, path.stat().st_size)


if __name__ == '__main__':
    main()
