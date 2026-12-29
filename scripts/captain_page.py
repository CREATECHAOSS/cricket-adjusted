"""The Captain's Call page's data, from captain_model.py's odds. After the test, by hand:

    python scripts/heavy.py --need 1.5 scripts/captain_page.py freeze         # frozen.json: the correction to chases for each year; names.json: who was captain
    python scripts/heavy.py --need 1.5 scripts/captain_page.py write all      # calls.json, from every year

    python scripts/heavy.py --need 2 scripts/captain_page.py again            # check.json: the same rule on the odds as they are since One Clock (one_clock.py)

and every Monday, after long_game.py states and long_page.py balls:

    python scripts/heavy.py scripts/captain_page.py new                       # works out the years that may have new Tests, about two minutes each, and adds them
"""
import json
import subprocess
import sys

import numpy as np
import pandas as pd

import captain_judge as J
import long_game as L
from captain_model import WAIT

DEST = L.HERE.parent / 'data' / 'captains-call'
SIX = ('', '_a', '_b', '_short', '_long', '_fast')
read = lambda f: json.loads((DEST / f).read_text(encoding='utf-8'))
AHEAD = 12                                                 # overs more: what closing is set against in the best calls
ASK = (5, 12, 20)                                          # what the game offers besides closing now
APART = 4                                                  # points between the best and the worst of them, or it isn't worth asking
KEYS = 'id date side other ground captain score down lead over left close wait hours early late low high saved like won before after'.split()


def save(f, x):
    (DEST / f).write_text(json.dumps(x, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')


def freeze():
    import captain_test
    f = pd.concat([pd.read_parquet(p).assign(year=int(p.stem[-4:])) for p in sorted(J.OUT.glob('fourth_*.parquet'))], ignore_index=True)
    last = int(f.year.max()) + 1
    out = {t: {str(y): J.chase(f, y, t, y < 2017).round(4).tolist() for y in range(2001, last + 1)} for t in ('', '_a', '_b')}
    save('frozen.json', dict(note="Written once by captain_page.py freeze: how each year's chases are put right.", **out))
    m, who = pd.read_parquet(L.OUT / 'matches.parquet'), captain_test.captains()
    k = pd.concat([pd.read_parquet(p) for p in sorted(J.OUT.glob('20*.parquet'))])
    k = k[k.end_row & (k.inn == 2)].merge(m[['mid', 'first', 'other']], on='mid')
    save('names.json', {x: who[x, s] for x, s in zip(k.mid, np.where(k.side == 0, k['first'], k.other)) if who.get((x, s))})


def meet(p):
    """How far each Test's odds must move for closing when he did to be worth what The Long Game says once it's done: one answer on both pages (one_clock.py).
    The whole curve moves with it. A Test with no ball after the declaration stays as it is."""
    import one_clock as K
    from great_tests import finish, read as every_ball
    b = every_ball()
    a = b[(b.inn == 3) & (b.over == b.groupby(['mid', 'inn']).over.transform('min')) & (b.n == 0) & b.mid.isin(p.mid)]
    a = finish(a, balls=b).set_index('mid')
    c = p[p.end_row & p.mid.isin(a.index)].set_index('mid')
    a = a.loc[c.index]
    want = np.where((a.side == 0).to_numpy()[:, None], a[['b', 'd', 'a']], a[['a', 'd', 'b']])                # as the side that declared sees it
    have = np.stack([c.dw, c.dd, 1 - c.dw - c.dd], 1)
    return dict(zip(c.index, K.pull(want) - K.pull(have)))


def rows(years):
    """Every third-innings declaration of these years, as KEYS; and moments before or at them for the game: match, overs before he closed, lead,
    wickets down, overs left, and the odds of closing now and of each of ASK."""
    k, g, _, _ = J.years(min(years), max(years))
    i = (k.inn == 2).to_numpy()
    k, g = k[i].reset_index(drop=True), {a: b[i] for a, b in g.items()}
    fz, names = read('frozen.json'), read('names.json')
    p, _ = J.price(k.assign(like=99), g, None, tags=('',), bends=fz)
    p, curve = J.price(k.assign(like=99), g, None, tags=SIX, bends=fz, meet=meet(p))
    m, o = pd.read_parquet(L.OUT / 'matches.parquet').set_index('mid'), pd.read_parquet(L.OUT / 'states.parquet', columns=['mid', 'inn', 'r', 'k'])
    total = o[o.inn == 2].groupby('mid').agg(r=('r', 'sum'), k=('k', 'sum'))
    six = {t: J.calls(p, ((t, t),)) for t in SIX}
    at = int(np.flatnonzero(WAIT == AHEAD)[0]) + 1
    worth = 100 * (curve[..., 0] + curve[..., 1] / 2)
    pc = lambda q: [round(100 * float(v), 1) for v in q]
    out = []
    for i, c in p[p.end_row].iterrows():
        x, cost = m.loc[c.mid], [float(six[t].loc[i, 'early'] + six[t].loc[i, 'late']) for t in SIX]
        side, other = (x['first'], x.other) if c.side == 0 else (x.other, x['first'])
        b = p[(p.mid == c.mid) & ~p.end_row]
        out.append([c.mid, c.date, side, other, x.venue, names.get(c.mid), int(total.r[c.mid]), int(total.k[c.mid]), int(c['lead']), int(c.t), int(round(c.rest)),
                    pc((c.dw, c.dd)), pc((c.ow, c.od)), int(c.H), round(float(six[''].early[i]), 1), round(float(six[''].late[i]), 1), round(min(cost), 1), round(max(cost), 1),
                    round(float(worth[i, 0] - worth[i, at]), 1), 0, int(c.won),
                    [[int(c.over - h), int(l), int(w), *pc((a, d))] for h, l, w, a, d in zip(b.over, b['lead'], b.wkts, b.dw, b.dd)], [pc(q) for q in curve[i, 1:]]])
    to, game = [0, *(int(np.flatnonzero(WAIT == a)[0]) + 1 for a in ASK)], []
    gap = np.ptp(worth[:, to], 1)
    for mid, q in p.assign(gap=gap).groupby('mid', sort=False):
        i = q.gap.idxmax()
        if q.gap[i] >= APART:
            game.append([mid, int(q.over[q.end_row].iloc[0] - q.over[i]), int(q['lead'][i]), int(q.wkts[i]), int(round(q.rest[i])), [pc(curve[i, j]) for j in to]])
    return out, game


def again():
    """Rule 2 of captain_test.py, and what declarations say of the odds, on the odds the page has had since 29 December 2026. Not a fresh look: `now` in check.json,
    beside what was found first. The page claims only what both say."""
    import captain_test as T
    from one_clock import known
    k, g, f, _ = J.years(2001, max(L.FINAL))
    i = (k.inn == 2).to_numpy()
    k, g = J.like(k[i].reset_index(drop=True)), {a: b[i] for a, b in g.items()}
    move, plain = meet(J.price(k, g, f, tags=('',))[0]), J.price
    J.price = lambda *a, **q: plain(*a, **q, meet=move)
    try:
        caution = T.caution(k, g, f, L.FINAL, 2)
        c = J.calls(J.price(k, g, f)[0])
    finally:
        J.price = plain
    c['captain'] = T.named(c)
    out = read('check.json')
    out['now'] = dict(right=known()['final']['declared']['right'], caution=caution, captains=T.differ(c[c['like'] >= J.NEAR['least']]))
    (DEST / 'check.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(out['now'])


def write(years, keep=(), quiz=()):
    new, game = rows(years)
    all_ = sorted([*keep, *new], key=lambda r: (r[1], r[0]))
    a = np.array([[r[KEYS.index('lead')], r[KEYS.index('left')]] for r in all_], float)
    like = lambda x: int(((np.abs(a - x) <= (J.NEAR['lead'], J.NEAR['rest'])).all(1)).sum())      # Tests that saw a declaration in a like position
    for r, x in zip(all_, a):
        r[KEYS.index('like')] = like(x) - 1
    game = [q for q in [*quiz, *game] if like(np.array([q[2], q[4]])) > J.NEAR['least']]
    save('calls.json', dict(last=str(pd.read_parquet(L.OUT / 'matches.parquet').date.max()), least=J.NEAR['least'], ahead=AHEAD, wait=WAIT.tolist(), keys=KEYS, rows=all_, ask=ASK, game=game))
    import number_pictures
    (number_pictures.OUT / 'captains-call.svg').write_text(number_pictures.captains_call(), encoding='utf-8', newline='\n')
    print(len(all_), 'declarations', len(game), 'for the game')


if __name__ == '__main__':
    DEST.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'freeze':
        freeze()
    elif sys.argv[1] == 'again':
        again()
    elif sys.argv[1] == 'write':
        write(range(2001, 2100))
    else:
        old = read('calls.json')
        first, now = int(old['last'][:4]), int(pd.read_parquet(L.OUT / 'matches.parquet', columns=['date']).date.max()[:4])
        subprocess.run([sys.executable, str(L.HERE / 'captain_model.py'), str(first), str(now)], check=True)
        write(range(first, now + 1), [r for r in old['rows'] if int(r[1][:4]) < first], [q for q in old['game'] if q[0] in {r[0] for r in old['rows'] if int(r[1][:4]) < first}])
