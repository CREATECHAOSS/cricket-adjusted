"""The Lost Years' page data: every gap the model may fill, by the rule in lost_test.py. Writes data/lost-years/lost.json,
top.json (the real record lists, redone by every build) and data/home/lost-years.svg.

    python scripts/heavy.py --need 2 scripts/lost_build.py

The model here learns from every man, both halves; the test's figures come from half of them. Reasons are only those a public source
confirmed (WHY, with the address). Everyone else is "missing from Tests", and why isn't said.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data' / 'lost-years'
W = 'https://en.wikipedia.org/wiki/'
SRC = {
    'ww1': ('The First World War', W + 'Cricket_in_World_War_I'),
    'ww2': ('The Second World War', W + 'List_of_cricketers_who_were_killed_during_military_service'),
    'sa': ('South Africa shut out of Tests', W + 'International_cricket_in_South_Africa_(1971_to_1981)'),
    'zim': ('Zimbabwe out of Tests', W + 'Zimbabwean_cricket_crisis'),
}
# Wars, by side: the first year without Tests, the year Tests came back, and the full years of war its matches are guessed for
SHUT = [('ww1', 'England', 1915, 1920, 5), ('ww1', 'Australia', 1913, 1920, 5), ('ww1', 'South Africa', 1915, 1921, 5),
        ('ww2', 'England', 1940, 1946, 6), ('ww2', 'Australia', 1939, 1946, 6), ('ww2', 'South Africa', 1940, 1947, 6),
        ('ww2', 'West Indies', 1940, 1948, 6), ('ww2', 'New Zealand', 1938, 1946, 6),
        ('sa', 'South Africa', 1971, 1979, 8), ('zim', 'Zimbabwe', 2006, 2011, 5)]
CI = 'https://www.espncricinfo.com/'
REBEL = W + 'South_African_rebel_tours'
DIED = {
    'Hedley Verity': ('Died in July 1943 of wounds received in Sicily', 'https://www.cwgc.org/stories/stories/captain-hedley-verity/'),
    'Ken Farnes': ('Killed in October 1941 when his RAF bomber crashed', W + 'Ken_Farnes'),
    'Chud Langton': ('Killed in November 1942 when his bomber crashed in Nigeria', W + 'Arthur_Langton'),
    'Sonny Moloney': ('Died a prisoner after El Alamein in July 1942', W + 'Sonny_Moloney'),
    'Tibby Cotter': ('Killed at Beersheba in October 1917', 'https://adb.anu.edu.au/biography/cotter-albert-tibby-5785'),
}
ILL = {'Victor Trumper'}                                                   # died of kidney disease in June 1915: not years the war took
# men who came back: reason, source
WHY = {
    'Mike Gatting': ('Banned for leading the 1990 tour of South Africa', W + 'Mike_Gatting'),
    'John Emburey': ('Banned for joining the 1990 tour of South Africa', CI + 'story/the-apartheid-tour-that-turned-sour-616889'),
    'Terry Alderman': ('Banned for joining the 1985–86 tour of South Africa', CI + 'print/story/638487'),
    'Carl Rackemann': ('Banned for joining the 1985–86 tour of South Africa', CI + 'print/story/638487'),
    'Mohammad Amir': ('Banned five years for spot-fixing', 'https://www.aljazeera.com/amp/sports/2011/2/5/pakistan-trio-handed-long-bans'),
    'Bob Simpson': ('Retired, then came back at 41', W + 'Bob_Simpson_(cricketer)'),
    'Fred Titmus': ('Lost four toes in a boat accident in 1968', CI + 'story/rewind-to-1968-the-speedboat-and-the-toes-543469'),
}
# men who never came back: first missing year, the year after the last, reason, source
BANNED = [
    ('Colin Croft', 1983, 1989, 'Banned for life for the 1983 tour of South Africa; the bans were lifted in 1989', REBEL),
    ('Alvin Kallicharran', 1983, 1989, 'Banned for life for the 1983 tour of South Africa; the bans were lifted in 1989', REBEL),
    ('Sylvester Clarke', 1983, 1989, 'Banned for life for the 1983 tour of South Africa; the bans were lifted in 1989', REBEL),
    ('Kim Hughes', 1985, 1988, 'Banned three years for leading the 1985–86 tour of South Africa', REBEL),
    ('Graham Yallop', 1985, 1988, 'Banned three years for joining the 1985–86 tour of South Africa', REBEL),
    ('John Dyson', 1985, 1988, 'Banned three years for joining the 1985–86 tour of South Africa', REBEL),
    ('Rodney Hogg', 1985, 1988, 'Banned three years for joining the 1985–86 tour of South Africa', REBEL),
    ('Chris Broad', 1990, 1993, 'Banned for joining the 1990 tour of South Africa', CI + 'story/the-apartheid-tour-that-turned-sour-616889'),
    ('Hansie Cronje', 2001, 2009, 'Banned for life in 2000 after admitting match-fixing and dealings with bookmakers; he died in 2002', W + 'List_of_cricketers_banned_for_corruption'),
    ('Mohammad Azharuddin', 2001, 2009, 'Banned for life in 2000 for match-fixing; a court overturned it in 2012', W + 'List_of_cricketers_banned_for_corruption'),
    ('Saleem Malik', 2000, 2008, 'Banned for life in 2000 for match-fixing; overturned in 2008', W + 'List_of_cricketers_banned_for_corruption'),
    ('Salman Butt', 2011, 2016, 'Banned for spot-fixing: ten years, five of them suspended', 'https://www.aljazeera.com/amp/sports/2011/2/5/pakistan-trio-handed-long-bans'),
    ('Mohammad Asif', 2011, 2016, 'Banned for spot-fixing: seven years, two of them suspended', 'https://www.aljazeera.com/amp/sports/2011/2/5/pakistan-trio-handed-long-bans'),
    ('Kevin Pietersen', 2015, 2023, 'Told in February 2014 that England would not pick him again', CI + 'print/story/716277'),
]


def gaps(c):
    from lost_model import LONG, guess
    y0, out = c.y0, []
    at = {n: [p for p in np.flatnonzero(c.ok) if c.names[p] == n] for n in {b[0] for b in BANNED} | set(DIED)}
    shut = {(t, a, b): (k, w) for k, t, a, b, w in SHUT}
    for k, side, a, b, war in SHUT:
        t = c.teams.index(side)
        for p in np.flatnonzero(c.ok):
            if c.team[p, a - y0 - 1] != t or c.m[p, a - y0 - 2:a - y0].sum() == 0 or c.m[p, a - y0:b - y0].sum() or c.names[p] in ILL:
                continue
            back = c.m[p, b - y0:].sum() > 0
            case = 'blind' if k == 'sa' or c.names[p] in DIED else 'back' if back else 'gone'
            why, src = DIED.get(c.names[p], SRC[k]) if k in ('ww1', 'ww2') else SRC[k]
            N = guess(c, t, a - y0, b - y0, k != 'sa') / (b - a) * war
            out.append(dict(p=p, t=t, a=a - y0, b=b - y0, N=N, guessed=1, case=case, kind=k, why=why, src=src))
    for name, a, b, why, src in BANNED:
        p, = at[name]
        t = c.team[p, a - y0 - 1]
        out.append(dict(p=p, t=t, a=a - y0, b=b - y0, N=c.n[t, a - y0:b - y0].sum(), guessed=0, case='blind', kind='ban' if 'an' in why[:4] else 'dropped', why=why, src=src))
    done = {(x['p'], x['a'] + 2) for x in out} | {(x['p'], x['a'] + i) for x in out for i in range(8)}
    for p in np.flatnonzero(c.ok):
        on = np.flatnonzero(c.m[p] > 0)
        for i, j in zip(on, on[1:]):
            a, b, t = i + 1, j, c.team[p, i]
            if b - a not in LONG or (p, a) in done or c.team[p, j] != t or c.n[t, a:b].sum() < b - a or (c.n[t, a:b] > 0).mean() < .6:
                continue
            why, src = WHY.get(c.names[p], ('', ''))
            out.append(dict(p=p, t=t, a=a, b=b, N=c.n[t, a:b].sum(), guessed=0, case='back', kind='ban' if why.startswith('Banned') else 'other' if why else 'missing', why=why, src=src))
    q = pd.DataFrame(out)
    return q.assign(before=[int(c.m[r.p, :r.a].sum()) for r in q.itertuples()])


def fill(c, f, q):
    """Matches, runs and wickets for each gap, where the rule lets them be shown."""
    from lost_test import known, spread
    off = {o: spread(c, np.flatnonzero(c.ok), o) for o in (True, False)}
    rng, rows = np.random.default_rng(1), {}
    for case, g in q[q.before >= 3].groupby('case'):
        N = np.array([r.N * (rng.choice(off[case != 'blind'], 4000) if r.guessed else np.ones(4000)) for r in g.itertuples()])
        for k, name, least in (('R', 'runs', 20), ('W', 'w', 1.5)):
            if k == 'W' and case == 'back':                                  # failed its test
                continue
            j = known(c, g, case, k) >= least
            if not j.any():
                continue
            Z = f.fill(g[j], case, name, n=4000, N=N[j])
            s = f.at[case, name]
            for (i, r), z, (_, w) in zip(g[j].iterrows(), Z, f.like(g[j], case, name)):
                like = []
                for o in np.argsort(-w):
                    if s.p[o] not in [x[0] for x in like]:
                        like.append((s.p[o], s.a[o], s.b[o]))
                    if len(like) == 3:
                        break
                lo, mid, hi = np.percentile(z[:, 1], [10, 50, 90])
                rows.setdefault(i, {})[k] = dict(v=[round(x) for x in (lo, mid, hi)], m=[round(x) for x in np.percentile(z[:, 0], [10, 50, 90])], none=round(float((z[:, 0] < .5).mean()), 2),
                                                 like=[[c.names[p], int(a + c.y0), int(b + c.y0 - 1), int(c.m[p, a:b].sum()), int((c.runs if k == 'R' else c.w)[p, a:b].sum())] for p, a, b in like])
    return rows


def main():
    from lost_model import Filler, Tests                                   # sklearn: build.py, which only needs top(), does without
    from lost_test import known
    c = Tests()
    q = gaps(c)
    f = Filler(c, np.flatnonzero(c.ok))
    rows = fill(c, f, q)
    box, out = json.loads((ROOT / 'data/tests/hist_tests_careers.json').read_text(encoding='utf-8'))['rows']['all'], []
    caps = {m[box['cols'].index('id')]: m[box['cols'].index('tests')] for m in box['data']}          # Tests he was picked for, whether or not he batted or bowled
    for i, r in q.iterrows():
        x = dict(id=c.ids[r.p], n=c.names[r.p], t=c.teams[r.t], to=int(r.b + c.y0 - 1), age=int(c.age[r.p, r.a] - .5), case=r.case, kind=r.kind, why=r.why, src=r.src, N=round(float(r.N)), guessed=int(r.guessed),
                 before=r.before, tot=[caps[c.ids[r.p]], int(c.runs[r.p].sum()), int(c.w[r.p].sum())])
        x['from'] = int(r.a + c.y0)
        if i in rows:
            x.update(rows[i], y=[[int(y + c.y0), int(c.m[r.p, y]), int(c.runs[r.p, y]), int(c.w[r.p, y])] for y in np.flatnonzero(c.m[r.p] > 0)])
        else:
            x['no'] = 'few' if r.before < 3 else 'bowler' if r.case == 'back' and known(c, q.loc[[i]], 'back', 'W')[0] >= 1.5 else 'low'
        out.append(x)
    meta = dict(through=c.last, script='scripts/lost_build.py', test=json.loads((DATA / 'test.json').read_text(encoding='utf-8')))
    txt = '{"meta": ' + json.dumps(meta, ensure_ascii=False) + ',\n"gaps": [\n' + ',\n'.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) for x in out) + '\n]}\n'
    (DATA / 'lost.json').write_text(txt, encoding='utf-8', newline='\n')
    print(len(out), 'gaps,', len(rows), 'filled,', len(txt) // 1024, 'KB')
    top(c), picture()


def top(c=None):
    """The real record lists as they stand; build.py redoes this, so they follow every refresh."""
    d = json.loads((ROOT / 'data/tests/hist_tests_box.json').read_text(encoding='utf-8'))
    bat, bowl = d['bat_cols'].index('runs'), d['bowl_cols'].index('wkts')
    out = {'through': max(m[0] for m in d['matches'])[:10]}
    for k, rows, i in (('R', d['bat'], bat), ('W', d['bowl'], bowl)):
        t = np.bincount([r[0] for r in rows], [r[i] for r in rows], len(d['players'])).astype(int)
        out[k] = [[d['player_ids'][p], d['players'][p], int(t[p])] for p in np.argsort(-t, kind='stable')[:40]]
    (DATA / 'top.json').write_text(json.dumps(out, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    return out


def picture(who='Donald Bradman'):
    """data/home/lost-years.svg: his runs as they were, and the years the war took, with their range."""
    g = next(x for x in json.loads((DATA / 'lost.json').read_text(encoding='utf-8'))['gaps'] if x['n'] == who)
    lo, mid, hi = g['R']['v']
    y0, y1, most = g['y'][0][0] - 1, g['y'][-1][0] + 1, g['tot'][1] + hi
    X, Y = lambda y: 110 + 610 * (y - y0) / (y1 - y0), lambda v: 470 - 400 * v / most
    at = lambda v: f'{X(v[0]):.0f},{Y(v[1]):.0f}'
    pre, run = [(y0 + .5, 0)], 0
    for y, _, r, _ in g['y']:
        if y < g['from']:
            run += r
            pre.append((y + 1, run))
    a, b, gone = pre[-1], g['to'] + 1, run
    real, mids, los, his = [a, (b, gone)], [a, (b, gone + mid)], [a, (b, gone + lo)], [a, (b, gone + hi)]
    for y, _, r, _ in g['y']:
        if y > g['to']:
            run += r
            for line, add in ((real, 0), (mids, mid), (los, lo), (his, hi)):
                line.append((y + 1, run + add))
    P = lambda v: ' '.join(map(at, v))
    grid = ''.join(f'<path d="M110 {Y(v):.0f}H720" stroke="#33446e" stroke-width="2"/><text x="96" y="{Y(v) + 9:.0f}" font-size="26" fill="#b9c6e4" text-anchor="end">{v:,}</text>' for v in range(0, most, 4000))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>'
           f'{grid}<polygon points="{P(los)} {P(his[::-1])}" fill="#ffc24b" opacity=".25"/><polyline points="{P(real)}" fill="none" stroke="#8fa3d1" stroke-width="5"/><polyline points="{P(pre)}" fill="none" stroke="#fff" stroke-width="6"/><polyline points="{P(mids)}" fill="none" stroke="#ffc24b" stroke-width="6" stroke-dasharray="14 9"/>'
           f'<text x="736" y="{Y(run + mid) + 10:.0f}" font-size="34" font-weight="700" fill="#ffc24b">{round(run + mid, -2):,}?</text><text x="736" y="{Y(run) + 10:.0f}" font-size="30" font-weight="600" fill="#b9c6e4">{run:,} real</text>'
           + ''.join(f'<text x="{X(y):.0f}" y="512" font-size="26" fill="#b9c6e4" text-anchor="middle">{y}</text>' for y in (g['from'], g['to'] + 1)) + '</svg>\n')
    (ROOT / 'data/home/lost-years.svg').write_text(svg, encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
