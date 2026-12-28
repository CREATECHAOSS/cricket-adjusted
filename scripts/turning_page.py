"""The Turning Points' files for the page, after turning_model.py final and turning_balls.py balls. By hand.

    python scripts/heavy.py --need 1.5 scripts/turning_page.py      # data/turning/page.json, balls.json and data/home/turning.svg

page.json    the tournaments, how much of each was decided by its biggest balls, the famous ones, and the 100 that moved a title most
balls.json   every tournament's ten biggest balls with what else each could have done, and every side's title chance with the match won and lost
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import great_model as G  # noqa: E402
from turning_balls import END, FINAL19, chance, level_after, load_models, super_over  # noqa: E402
from turning_data import NAME, OUT  # noqa: E402
from turning_model import DATA, KINDS, STAGES, kind, stage_of  # noqa: E402

TOP, EACH = 100, 10
CODES = ['W', '0', '1', '2', '3', '4', '6', '+1']                      # +1: a wide or a no-ball
MOVES = {'W': (0, 1, 1), '0': (0, 0, 1), '1': (1, 0, 1), '2': (2, 0, 1), '3': (3, 0, 1), '4': (4, 0, 1), '6': (6, 0, 1), '+1': (1, 0, 0)}
OF = [0, 0, 1, 2, 3, 4, 5, 6, 7, 7, 7, 0]                             # great_model.OUTCOMES -> CODES
CI = 'https://www.espncricinfo.com'
# what the files can't show, each from the page named. (match, innings, ball of it as it stands in the file)
FAMOUS = [
    (FINAL19, 1, 305, 'The throw that hit Stokes’s bat', 'Three balls left, nine wanted. Guptill’s throw hit the diving Stokes’s bat and ran for four, so two runs became six. Simon Taufel, a former umpire, said it should have been five, with Rashid on strike.',
     'https://africa.espn.com/cricket/story/_/id/27194046/2019-world-cup-final-umpires-made-error-judgement-overthrows-simon-taufel', 'https://www.wisden.com/series/icc-cricket-world-cup-2019/cricket-news/simon-taufel-umpire-error-final', {'2': 'no deflection', '5': 'as Taufel said', '6': 'as given'}),
    (FINAL19, 1, 299, 'Boult treads on the rope', 'Boult caught Stokes at long-on, then stepped on the boundary. It went down as six.', f'{CI}/ci/content/story/1388342.html', 'https://www.1news.co.nz/2019/07/17/trent-boult-reflects-on-world-cup-final-fielding-mistake-silly-of-me', {'W': 'the catch stands'}),
    ('287879', 1, 123, 'Misbah’s scoop', 'Six wanted from four balls with one wicket left. Misbah scooped the ball to short fine leg, where Sreesanth caught it.', f'{CI}/series/8604/game/287879', None, {}),
    ('1415755', 1, None, 'Suryakumar at the rope', 'Sixteen wanted from the last over. Miller hit the first ball high towards long-off, and Suryakumar caught it at the rope, threw it up, stepped out and in, and caught it again.', f'{CI}/ci/content/story/1492298.html', 'https://wisden.com/series/icc-mens-t20-world-cup-2024/cricket-news/doubts-raised-over-crucial-suryakumar-yadav-catch-due-to-displaced-rope-and-slo-mo-replay', {'6': 'over the rope'}),
    ('1144528', 1, None, 'Dhoni run out', 'Dhoni came back for a second run and Guptill hit the stumps from the deep. Our odds had India nearly beaten already, but they don’t know that it was Dhoni batting.', f'{CI}/ci/content/story/1390581.html', None, {'2': 'he gets home'}),
    ('1273755', 1, None, 'Hasan Ali drops Wade', 'Wade hit it high to the leg side and Hasan Ali dropped it. Wade hit the next three balls for six.', 'https://africa.espn.com/cricket/story/_/id/32607671/men-t20-world-cup-semi-final-luck-index-hasan-ali-drop-costs-pakistan-15-priceless-runs', None, {'W': 'the catch is held'}),
]
FIND = {'1415755': lambda x: x[(x.inn == 1) & (x.out == 'DA Miller')], '1144528': lambda x: x[(x.inn == 1) & (x.out == 'MS Dhoni')], '1273755': lambda x: x[(x.inn == 1) & (x.left <= 12) & (x.striker == 'MS Wade')].iloc[-4:-3]}


def often():
    """How often each kind of ball comes, by format, innings, part of it and wickets down: for balls that aren't at the end of a chase."""
    T = {}
    for g in ('T20', 'ODI'):
        d, _ = G.read(g)
        legal, out, t = d.fair.to_numpy() == 1, d.wkt.to_numpy() == 1, d.tot.to_numpy()
        c = np.where(out, 0, np.where(~legal, 7, np.select([t == 0, t == 1, t == 2, t == 3, t <= 5], [1, 2, 3, 4, 5], 6)))
        full = G.OVERS[g] * 6
        n = np.zeros((2, 5, 3, 8)) + 1
        np.add.at(n, (d.inn, np.minimum((full - d.left) * 5 // full, 4), np.minimum(d.down // 4, 2), c), 1)
        T[g] = n / n.sum(-1, keepdims=True)
    return T


class What:
    """What a ball could have been: [code, how often such a ball brings it, the chasing side's chance after it]."""

    def __init__(self, supers):
        self.M, self.T = {(g, t): load_models(g, t) for g, t in (('T20', ''), ('ODI', ''), ('T20', '_fresh'), ('ODI', '_fresh'))}, often()
        f = next(x for x in supers if x['id'] == FINAL19)
        self.v = 1 - f['start']
        self.level = None

    def model(self, b):
        M = self.M[b.g, b.tag]
        return M.get((int(b.year), int(b.fold))) if not b.cut else M[min(M, key=lambda q: (abs(q[0] - b.year), q[1]))]

    def ball(self, b, more=()):
        m = self.model(b)
        codes = CODES + [c for c in more if c not in CODES]
        mv = [MOVES.get(c) or (int(c), 0, 1) for c in codes]
        left, down, score = (np.array([int(v) - k * x[i] for x in mv]) for v, k, i in ((b.left, 1, 2), (b.down, -1, 1), (b.score, -1, 0)))
        p = chance(m, int(b.inn), left, down, score, int(b.s), b.par, b.edge)
        if b.mid == FINAL19 and b.inn == 1 and b.left <= 60:
            self.level = level_after(m.f, 60) if self.level is None else self.level
            need = np.clip(int(b.s) + 1 - score, 0, self.level.shape[2] - 1)
            p = p + (self.v - .5) * np.where((left <= 0) | (down >= 10), need == 1, self.level[np.maximum(left, 0), np.minimum(down, 10), need])
        if b.inn == 1 and b.left <= G.END[b.g][1]:
            i, j, k = G.cells(int(b.left), int(b.down), max(int(b.s + 1 - b.score), 1))
            q = np.bincount(OF, m.f[i, j, k], 8)
        else:
            full = m.full
            q = self.T[b.g][int(b.inn), min(int((full - b.left) * 5 // full), 4), min(int(b.down) // 4, 2)]
        q = q / q.sum()
        return [[c, round(float(q[i]), 3) if i < 8 else 0, round(float(p[i]), 4)] for i, c in enumerate(codes)]

    def extra(self, s, r):
        """The same for a ball of a super over."""
        M = self.M['T20', '']
        m = M[min(M, key=lambda q: (abs(q[0] - s['year']), q[1]))]
        Q, S = super_over(m.f, s['level'])
        out, runs = [], s['target'] - 1
        need = max(runs - r['score'] + 1, 1) if r['side'] else 13 * r['left'] / 6
        q = np.bincount(OF, m.f[tuple(int(x) for x in G.cells(r['left'], 0, need))], 8)
        for c in CODES:
            x, w, legal = MOVES[c]
            b, k, mine = r['left'] - legal, r['wk'] - w, r['score'] + x
            if r['side']:
                p = float(Q[b, k, max(runs - mine + 1, 0)])
            else:
                left = np.arange(S.shape[2])
                p = float(S[b, k] @ Q[6, 2, np.minimum(mine + left + 1, Q.shape[2] - 1)] / S[b, k].sum())
            out.append([c, round(float(q[CODES.index(c)] / q.sum()), 3), round(p, 4)])
        return out


def picture(d, supers):
    """data/home/turning.svg: England's chance through the last two overs of the 2019 final and its super over."""
    x = d[(d.mid == FINAL19) & (d.inn == 1) & (d.left <= 12)].sort_values('n')
    s = next(x for x in supers if x['id'] == FINAL19)
    v = [*x.p, *(1 - r['p'] for r in s['balls']), 1 - s['balls'][-1]['to']]
    px, py = (lambda i: 90 + 780 * i / (len(v) - 1)), (lambda p: 440 - 330 * p)
    cut = px(len(x))
    line = 'M' + 'L'.join(f'{px(i):.0f} {py(p):.0f}' for i, p in enumerate(v))
    text = lambda x, y, t, fill='#b9c6e4', more='': f'<text x="{x:.0f}" y="{y}" font-size="28" fill="{fill}"{more}>{t}</text>'
    (HERE.parent / 'data' / 'home' / 'turning.svg').write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs><rect width="960" height="540" fill="url(#g)"/>'
        f'<path d="M90 {py(.5):.0f}H870" stroke="#3b4f82" stroke-width="2" stroke-dasharray="6 8"/><path d="M{cut:.0f} 100V440" stroke="#3b4f82" stroke-width="2"/><path d="{line}" fill="none" stroke="#ffc24b" stroke-width="7" stroke-linejoin="round"/><circle cx="{px(len(v) - 1):.0f}" cy="{py(v[-1]):.0f}" r="11" fill="#ffc24b"/>'
        + text(90, 66, 'England’s chance of the 2019 World Cup', '#ffc24b') + text(90, 494, 'Last two overs') + text(870, 494, 'Super over', more=' text-anchor="end"') + '</svg>\n', encoding='utf-8', newline='\n')


def label(cup):
    c, y = cup['name'].rsplit(' ', 1)
    if c in NAME:
        first, last = cup['fixtures'][0]['date'][:4], cup['fixtures'][-1]['date'][:4]
        return f"{NAME[c]} {first}" + (f"–{last[2:]}" if first != last else '')
    return cup['name']


def main():
    cups = json.loads((OUT / 'cups.json').read_text(encoding='utf-8'))
    title = json.loads((OUT / 'title.json').read_text(encoding='utf-8'))
    check = json.loads((DATA / 'check.json').read_text(encoding='utf-8'))
    supers = json.loads((OUT / 'supers.json').read_text(encoding='utf-8'))
    d = pd.read_parquet(OUT / 'balls.parquet')
    ok = lambda c, s: check['kinds'][KINDS[kind(c)]]['passed'] and check['stages'][STAGES[s]]['passed']
    rows, extras, mx = [], [], {}
    at = {}
    for ci, (k, c) in enumerate(cups.items()):
        A, B, st = np.array(title[k]['a']), np.array(title[k]['b']), stage_of(c)
        for i, f in enumerate(c['fixtures']):
            gain = A[i] - B[i]
            at[f['comp'], f['id']] = (ci, i, np.abs(gain).sum() / 2, f['a'], ok(c, st[i]))
    d['key'] = list(zip(d.comp, d.mid))
    d['cup'], d['fx'], d['worth'] = (d.key.map(lambda k, j=j: at[k][j]) for j in (0, 1, 2))
    d = d[d.key.map(lambda k: at[k][4])].copy()
    d['up'] = d.to - d.p
    d['moved'] = d.up.abs() * d.worth
    d['side'] = 'match'
    so = []
    for n, s in enumerate(supers):
        ci, i, w, a, fine = at[s['comp'], s['id']]
        s['year'] = int(cups[list(cups)[ci]]['fixtures'][i]['date'][:4])
        for j, r in enumerate(s['balls']):
            if fine:
                so.append(dict(cup=ci, fx=i, worth=w, p=r['p'], to=r['to'], moved=abs(r['to'] - r['p']) * w, so=(n, j), comp=s['comp'], mid=s['id']))
    e = pd.concat([d, pd.DataFrame(so)], ignore_index=True)
    e['ci'] = e.cup.astype(int)
    e = e.sort_values('moved', ascending=False, kind='stable').reset_index(drop=True)
    print(len(e), 'balls;', e.ci.nunique(), 'tournaments')
    # ---- how much the big ones decide
    names, share = list(cups), {}
    for ci, x in e.groupby('ci'):
        c = cups[names[ci]]
        w = c['teams'].index(c['champion'])
        A, B, F = (np.array(title[names[ci]][v]) for v in ('a', 'b', 'first'))
        m = x.moved.to_numpy()
        share[ci] = dict(balls=len(m), all=float(m.sum()), top=float(m[:10].sum()), hundred=float(m[:100].sum()), quiet=float(m[-1000:].sum()), below=float(m[len(m) // 2:].sum()), half=int(np.searchsorted(np.cumsum(m), m.sum() / 2)) + 1, square=float((m[:10] ** 2).sum() / (m ** 2).sum()),
                         start=float(F[0] * A[0, w] + (1 - F[0]) * B[0, w]), matches=x.drop_duplicates(['comp', 'mid']).shape[0], of=len(c['fixtures']))
    # ---- the balls to show
    pick = set(e.index[:TOP]) | set(e.groupby('ci').head(EACH).index)
    famous = {}
    for n, (mid, inn, ball, *_) in enumerate(FAMOUS):
        x = e[(e.mid == mid) & e.so.isna()].sort_values(['inn', 'n'])
        x = x[(x.inn == inn) & (x.n == ball)] if ball is not None else FIND[mid](x)
        assert len(x) == 1, (mid, len(x))
        famous[x.index[0]] = n
    pick = sorted(pick | set(famous))
    what, teams, fx, rows = What(supers), [], {}, []
    team = lambda t: teams.index(t) if t in teams else teams.append(t) or len(teams) - 1
    for i in pick:
        b = e.loc[i]
        k, c = names[b.ci], cups[names[b.ci]]
        f = c['fixtures'][int(b.fx)]
        key = f'{b.ci}-{int(b.fx)}'
        if key not in fx:
            A, B = (np.array(title[k][v][int(b.fx)]) for v in ('a', 'b'))
            on = [t for t in range(len(A)) if max(A[t], B[t]) >= .0005]
            fx[key] = dict(d=f['date'], a=team(f['a']), b=team(f['b']), r=(f['name'] or ''), v=f['venue'], t=[team(c['teams'][t]) for t in on], A=[round(float(A[t]), 4) for t in on], B=[round(float(B[t]), 4) for t in on],
                           won=team(f['won']) if f['won'] else None, cut=bool((d.mid[(d.mid == b.mid) & (d.comp == b.comp)].size > 0) and d.cut[(d.mid == b.mid) & (d.comp == b.comp)].any()))
        if isinstance(b.so, tuple):
            s = supers[b.so[0]]
            r = s['balls'][b.so[1]]
            chaser, bat, wanted = s['two'], s['two'] if r['side'] else s['one'], s['target'] - r['score'] if r['side'] else None
            alts, at_ball, ty = what.extra(s, r), f'0.{7 - r["left"]}', 2
            say = [r['score'], 2 - r['wk'], r['left'], wanted]
            who = r
        else:
            chaser = b.bat if b.inn == 1 else b.bowl
            bat, full = b.bat, G.OVERS[b.g] * 6
            more = FAMOUS[famous[i]][7] if i in famous else {}
            alts, at_ball, ty = what.ball(b, more), f'{(full - int(b.left)) // 6}.{(full - int(b.left)) % 6 + 1}', int(b.inn)
            if b.cut:
                cap = int(b.done0)
                at_ball = f'{cap // 6}.{cap % 6 + 1}'
            say = [int(b.score), int(b.down), int(b.left), int(b.s + 1 - b.score) if b.inn == 1 else None]
            who = b
        got = 'W' if who['kind'] else '+1' if who['wide'] or who['nb'] else str(int(who['runs'] + who['extras']))
        same = [x for x in alts if x[0] == got]
        if same and not who['wide'] and not who['nb'] and abs(same[0][2] - b.to) > .02:
            print('   not the same as its own ending:', k, b.mid, at_ball, got, round(b.p, 3), same[0][2], round(b.to, 3), 'runs', who['runs'], who['extras'])
        rows.append([key, int(chaser == f['a']), ty, at_ball, team(bat), who['striker'], who['bowler'], int(who['runs']), int(who['extras']), int(bool(who['wide'])) + 2 * int(bool(who['nb'])), who['kind'], who['out'],
                     round(float(b.p), 4), round(float(b.to), 4), round(100 * float(b.moved), 1), say, alts, int(ty == 1 and b.g == 'ODI' and b.left <= 30 and (.2 <= b.p <= .8 or .2 <= b.to <= .8))])
    place = {i: n for n, i in enumerate(pick)}
    cup_rows = [dict(l=label(c), w=team(c['champion']), k=kind(c), y=c['fixtures'][-1]['date'], s={x: round(v, 4) for x, v in share[ci].items()}, big=[place[i] for i in e[e.ci == ci].index[:EACH]]) if ci in share else None for ci, (k, c) in enumerate(cups.items())]
    page = dict(last=str(d.date.max()), balls=len(e), matches=int(e.drop_duplicates(['comp', 'mid']).shape[0]), of=sum(len(c['fixtures']) for c in cups.values()), cups=cup_rows, kinds=KINDS,
                top=[place[i] for i in e.index[:TOP]], famous=[dict(i=place[i], t=FAMOUS[n][3], s=FAMOUS[n][4], u=FAMOUS[n][5], also=FAMOUS[n][6], say=FAMOUS[n][7], rank=int(e.index.get_loc(i)) + 1) for i, n in sorted(famous.items(), key=lambda x: x[1])],
                tie19=round(what.v, 3), supers=len(supers))
    dump = lambda f, x: (DATA / f'{f}.json').write_text(json.dumps(x, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    dump('page', page)
    picture(d, supers)
    dump('balls', dict(teams=teams, fx=fx, rows=rows))
    n = pd.DataFrame(share).T
    print(n.assign(ten=n.top / n['all'], hund=n.hundred / n['all'], q=n.quiet / n['all'], low=n.below / n['all'])[['balls', 'all', 'ten', 'hund', 'q', 'low', 'half', 'square']].describe().round(3).to_string())
    for i in list(e.index[:40]) + list(famous):
        r = rows[place[i]]
        print(int(e.index.get_loc(i)) + 1, page['cups'][int(r[0].split('-')[0])]['l'], fx[r[0]]['r'], teams[r[4]], r[3], r[5], r[6], r[7], r[8], r[10], r[12:16], r[16] if i in famous else '')
    print({f.name: f.stat().st_size // 1024 for f in DATA.glob('*.json')}, 'KB')


if __name__ == '__main__':
    main()
