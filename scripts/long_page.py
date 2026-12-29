"""The Long Game's page data, from the frozen model (scripts/long_game.py, long_model.py). Every Monday, after long_game.py states and one_clock.py start:

    python scripts/heavy.py scripts/long_page.py people          # who was in at every ball
    python scripts/heavy.py scripts/long_page.py balls [0 2]     # odds before every ball of every Test -> .refresh/long/balls_<year>.parquet
    python scripts/heavy.py scripts/long_page.py write           # data/long-game/index.json, table.json and one file a year
    python scripts/heavy.py scripts/long_page.py new             # instead of balls, every Monday: only the years with something new. write then keeps the rest as published

The odds are one_clock.py's since 29 December 2026: long_model.py's, starting from The Ledger's and knowing what a declaration says about the time left.

Once, by hand, after the first tests (long_game.py dev and final, long_chase.py practice and final):

    python scripts/heavy.py scripts/long_page.py freeze          # frozen.json and check.json, as they were before One Clock; then one_clock.py freeze

The weekly run only reads clock.json, frozen.json and check.json. So a finished year always comes out the same, and a new year is read by a model of the years
before it with the last correction learnt.

A Test from 2009 on is read by a model that knew only earlier years. Too few came before 2009 to do that for the older ones, so those
are read by a model built on 2009-2016. Swings are in points of a match: a win is 100, a draw 50, a defeat 0.
"""
import base64
import json
import sys

import numpy as np
import pandas as pd

import long_game as L
from great_tests import finish, read as every_ball  # noqa: E402
import long_model as Q
import one_clock
from every_ball import BOWLERS, root

DEST = L.HERE.parent / 'data' / 'long-game'
OLD = 2009                                            # the first year read from earlier Tests alone
STRETCH = 30                                          # overs in a "spell of play": about a session


def deliveries():
    d = pd.read_parquet(root() / 'every_ball/TEST.parquet', columns='mid date inn over ball bat legal striker striker_id bowler bowler_id runs extras byes kind out'.split())
    return d.sort_values(['date', 'mid', 'inn', 'over', 'ball'], kind='stable').reset_index(drop=True)


def fitted(o, m, y):
    """The model that reads year y, and its correction."""
    when, t = m.date.str[:4].astype(int), frozen()['settled']
    if y >= OLD:
        return Q.Overs(o, m[when < y], y), np.array(t[str(min(y, max(map(int, t))))])
    return Q.Overs(o, m[(when >= OLD) & (when < 2017)], 2017), np.array(frozen()['before'])


def frozen():
    return json.loads((DEST / 'frozen.json').read_text(encoding='utf-8'))


def freeze(o, m):
    """What the test settled, kept so that no later run has to learn or judge again."""
    t = {k: v for f in ('dev', 'final') for k, v in json.load(open(L.OUT / f'{f}_settled.json')).items()}
    y = max(L.FINAL) + 1                                                          # the first year after the test: learnt the same way, from all the years before it
    raw = pd.concat([L.raw_year(o, m, k) for k in range(2005, y)], ignore_index=True)
    t[str(y)] = Q.learn(raw, y).tolist()
    old = Q.learn(raw[raw.date.str[:4].astype(int).between(OLD, 2016)], 2017).tolist()
    f = pd.read_parquet(L.OUT / 'chase_final.parquet').groupby('mid')          # the odds as published: with the end of a chase as a race
    end, low = f.end.first(), {c: f[c].min() <= .05 for c in 'ab'}
    fell = int(low['a'].sum() + low['b'].sum()), int(((end == 0) & low['a']).sum() + ((end == 2) & low['b']).sum())
    out = dict(note='Written once by long_page.py freeze. settled: the correction each year is read with; before: for the years before 2009.', learnt_to=str(o.date.max()),
               settled=t, before=old, fell=fell, honest=honest(pd.read_parquet(L.OUT / 'chase_final.parquet')))
    (DEST / 'frozen.json').write_text(json.dumps(out, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    new = {k: json.load(open(L.OUT / f'chase_{f}.json')) for k, f in (('final', 'final'), ('build', 'practice'))}
    assert new['final']['passed']                                                # or the page keeps the old odds
    verdict = {k: dict(new[k].pop('judge'), years=[min(y), max(y)]) for k, y in (('final', L.FINAL), ('build', L.BUILD))}
    verdict['chase'] = new                                                       # the old odds against the new
    (DEST / 'check.json').write_text(json.dumps(verdict, indent=1) + '\n', encoding='utf-8', newline='\n')


def value(M, t, s, now):
    """Odds for any states: s needs inn, side, lead, wkts, t, left, set, gw, ew, gr, er, mid."""
    T = M.clock.left(s.mid.map(now.country).to_numpy(), s.t.to_numpy())
    more = M.shift(s)
    odds = np.stack([Q.ask(V, s, T, more) for V in M.values], 1)
    for a in range(3):
        for b in range(3):
            s[f'w{a}{b}'], s[f'd{a}{b}'] = odds[:, a, b].T
    s['rest'], s['unit'], s['edge'] = T.mean(1), M.edge, s.mid.map(now.edge).to_numpy()
    s['ground_rpw'], s['ground_speed'] = M.ground(now, s.mid)
    return Q.odds(t, Q.ready(s))


def balls(o, m, d, who, y):
    """Odds before every ball of a year. At the start of an over they are the ones that were judged."""
    now = m[m.date.str[:4].astype(int) == y].set_index('mid')
    M, _ = fitted(o, m, y)
    s = o[o.mid.isin(now.index)].reset_index(drop=True)
    T = M.clock.left(s.mid.map(now.country).to_numpy(), s.t.to_numpy())
    for k, v in M.so_far(s, T.mean(1)).items():
        s[k] = v
    s['ew1'], s['er1'] = M.expected(s, T.mean(1))
    b = d[d.mid.isin(now.index)].reset_index(drop=True)
    g = b.groupby(['mid', 'inn', 'over'])
    b['n'] = g.cumcount()
    tot, out = b.runs + b.extras, b.kind.ne('').astype(int)
    key = [b.mid, b.inn, b.over]
    b['r0'], b['k0'] = tot.groupby(key).cumsum() - tot, out.groupby(key).cumsum() - out
    done = np.minimum(b.n / g.n.transform('size'), .999)
    b = b.merge(s[['mid', 'inn', 'over', 'side', 'lead', 'wkts', 't', 'gw', 'ew', 'gr', 'er', 'ew1', 'er1', 'last', 'over_match', 'end']], on=['mid', 'inn', 'over'], how='left')
    b = b.merge(who, on=['mid', 'inn', 'over', 'n'], how='left')
    b['lead'], b['wkts'], b['t'] = b['lead'] + b.r0, b.wkts + b.k0, b.t + done
    b['gw'], b['gr'], b['ew'], b['er'] = b.gw + b.k0, b.gr + b.r0, b.ew + done * b.ew1, b.er + done * b.er1
    b[['a', 'd', 'b']] = one_clock.value(o, m, M, b, now, y)
    return b[['mid', 'date', 'inn', 'over', 'n', 'side', 'striker_id', 'bowler_id', 'striker', 'bowler', 'runs', 'extras', 'byes', 'kind', 'out', 'last', 'over_match', 'end', 'wkts', 'lead', 'a', 'd', 'b']]


def due(o, m):
    """The years to read again: the last one published on, and any with a Test the page (or the two that read these files) hasn't got as it now stands on file."""
    read = lambda f: json.loads((DEST.parent / f).read_text(encoding='utf-8'))
    index = read('long-game/index.json')
    year, first = m.set_index('mid').date.str[:4].astype(int), min(int(index['last'][:4]), int(read('captains-call/calls.json')['last'][:4]))
    shown = {k: [i[:4] for i in v['inns']] for y in {t[1][:4] for t in index['tests']} for k, v in read(f'long-game/{y}.json').items()}
    great = {r[1] for r in read('greatest-matches/index.json')['rows']}
    now = {k: [] for k in year.index}
    for (k, _), g in o.sort_values(['mid', 'inn', 'over']).groupby(['mid', 'inn']):
        now[k].append([int(g.side.iloc[0]), len(g), int(g.r.sum()), int(g.k.sum())])
    return sorted({int(y) for k, y in year.items() if y >= first or shown.get(k) != now[k] or f'TEST-{k}' not in great})


def rest(o, d, years):
    """Every ball of the other years, without odds: the race at the end of a chase is counted on all of them."""
    b = d[~d.date.str[:4].astype(int).isin(years)].merge(o[['mid', 'inn', 'over', 'side', 'lead', 'wkts']], on=['mid', 'inn', 'over'])
    b['n'] = b.groupby(['mid', 'inn', 'over']).cumcount()
    b['wkts'] += b.kind.ne('').astype(int).groupby([b.mid, b.inn, b.over]).cumsum() - b.kind.ne('')
    return b.assign(a=np.nan, d=np.nan, b=np.nan)


def moves(b):
    """What each ball did to the batting side's chances, in points, and whose it was."""
    v = 100 * (b.a + b.d / 2)                          # the side that batted first
    nxt = v.groupby(b.mid).shift(-1)
    final = nxt.isna()
    nxt = nxt.where(~final, b.end.map({0: 100., 1: 50., 2: 0.}))
    up = (nxt - v) * np.where(b.side == 0, 1, -1)
    end = b.groupby(['mid', 'inn']).n.cumcount(ascending=False) == 0
    called = end & (b.wkts + b.kind.ne('') < 10) & ~((b.inn == 3) & (b.end != 1))      # declared, or stumps on a draw: the captains' doing, or the clock's
    up = up.where(~called, 0)
    return up, (b.byes == 0) & ~(b.kind.eq('run out') & (b.out != b.striker)), b.byes.eq(0) & (b.kind.eq('') | b.kind.isin(BOWLERS))


def pack(*cols):
    return base64.b64encode(np.stack([np.clip(np.rint(np.asarray(c, float)), 0, 255).astype('u1') for c in cols], 1).tobytes()).decode()


def table(o, m):
    """Odds for any position between two equal sides on an ordinary pitch, read by the newest model: innings, lead, wickets down, overs left on paper."""
    y = int(m.date.max()[:4]) + 1
    M, years = fitted(o, m, y)[0], one_clock.known()['years']
    t = np.array(years[str(min(y, max(map(int, years))))]['odds'])
    M.values = [Q.backwards(M, x) for x in Q.SCALE]
    near = [-(n - 1) for n in (100, 85, 70, 60, 50, 40, 32, 20, 15, 11, 8, 6, 5, 4, 3, 2)]      # runs wanted at the end of a chase: every one counts
    axes = dict(lead=sorted({*range(-600, 601, 25), *near}), wkts=list(range(10)), left=[0, 5, 10, 15, 20, 30, 40, 50, 60, 75, 90, 105, 120, 150, 180, 210, 240, 270, 300, 330, 360, 390, 420, 450])
    q = pd.MultiIndex.from_product([range(4), axes['lead'], axes['wkts'], axes['left']], names=['inn', 'lead', 'wkts', 'over_left']).to_frame(index=False)
    q['t'] = np.minimum(450. - q.over_left, 449)
    q['side'], q['mid'] = 0, 'x'
    q['left'], q['set'] = q.wkts.map(M.usual['left']), q.wkts.map(M.usual['set'])
    q['gw'] = q['ew'] = .165 * q.t
    q['gr'] = q['er'] = 3.3 * q.t
    M.seen = M.seen.iloc[:1].assign(rpw=0., speed=0.)
    M.clock.left = known(M.clock)
    P = value(M, t, q, pd.DataFrame(dict(country=['-'], venue=['-'], edge=[0.]), index=['x']))
    q['year'] = y
    P = finish(q.assign(a=P[:, 0], d=P[:, 1], b=P[:, 2]), balls=every_ball())[['a', 'd', 'b']].to_numpy()
    return dict(axes, odds=pack(250 * P[:, 0], 250 * P[:, 1]))


def known(clock):
    """In the table the overs left are what is on paper, less what weather and light usually take from now on."""
    usual = clock.left
    return lambda country, t: np.minimum(usual(country, t), (450 - t)[:, None])


def honest(s):
    """On the Tests kept back: how often things given each chance happened, with a range from drawing matches again. [[said, happened, low, high, Tests], ...]"""
    w, code = 1 / s.groupby('mid').t.transform('size').to_numpy(), pd.factorize(s.mid)[0]
    draws = np.random.default_rng(1).multinomial(code.max() + 1, np.full(code.max() + 1, 1 / (code.max() + 1)), 1000)
    out = {}
    fine = (0, .05, .2, .4, .6, .8, .95, 1.01)
    for name, cols, cuts in (('win', (('a', 0), ('b', 2)), fine), ('draw', (('d', 1),), (*fine[:5], 1.01))):               # few Tests were ever nearly sure to be drawn
        p, y = np.concatenate([s[c] for c, _ in cols]), np.concatenate([(s.end == j) * 1. for _, j in cols])
        ww, cc, rows = np.tile(w, len(cols)), np.tile(code, len(cols)), []
        for lo, hi in zip(cuts, cuts[1:]):
            i = (p >= lo) & (p < hi)
            n, k = (np.bincount(cc[i], ww[i] * v, code.max() + 1) for v in (1., y[i]))
            r = 100 * (draws @ k) / np.maximum(draws @ n, 1e-9)
            rows.append([round(100 * float(np.average(p[i], weights=ww[i])), 1), round(100 * float(k.sum() / n.sum()), 1), *[round(float(x), 1) for x in np.percentile(r, [2.5, 97.5])], int((n > 0).sum())])
        out[name] = rows
    return out


def write(o, m):
    """Everything the page loads."""
    m = m.set_index('mid')
    said = {(d, frozenset((a, b))): r for d, a, b, r in L.results()[['date', 't1', 't2', 'result']].itertuples(index=False)}
    rows, swings, spells, back, drawn, wild, years = [], [], [], [], [], [], {}
    every = every_ball()
    fresh = every[every.a.notna()]
    if len(fresh) < len(every):                                                 # after `new`: the other years stay as published
        old = json.loads((DEST / 'index.json').read_text(encoding='utf-8'))
        stay = {r[0] for r in old['tests'] if int(r[1][:4]) not in set(fresh.year) and r[0] in m.index}
        rows, swings, spells, back, drawn, wild = ([r for r in old[k] if r[0] in stay] for k in ('tests', 'swings', 'spells', 'back', 'drawn', 'wild'))
    for y, b in finish(fresh, balls=every).groupby('year'):                          # the end of a chase as a race: scripts/long_chase.py
        b = b.reset_index(drop=True)
        b['up'], b['bats'], b['bowls'] = moves(b)
        own = pd.concat([b[b.bats].assign(who=b.striker, u=b.up, bat=1), b[b.bowls].assign(who=b.bowler, u=-b.up, bat=0)])
        own['side'] = np.where(own.bat == 1, own.side, 1 - own.side)
        own = own.groupby(['mid', 'who', 'side', 'bat']).u.sum().unstack('bat', fill_value=0.).reset_index()
        own['u'] = own[0] + own[1]
        v = b[b.n == 0].copy()
        g = b.groupby(['mid', 'inn', 'over'], sort=False)                       # in the order they were bowled, as in v
        v['r'], v['k'] = (g.runs.sum() + g.extras.sum()).to_numpy(), g.kind.agg(lambda x: (x != '').sum()).to_numpy()
        out = years[int(y)] = {}
        for x, q in v.groupby('mid', sort=False):
            f = m.loc[x]
            result = said[f.date, frozenset((f['first'], f.other))].replace('Match drawn', 'Drawn')
            inns = []
            for _, h in q.groupby('inn'):
                e = h.iloc[-1]
                inns.append([int(e.side), len(h), int(h.r.sum()), int(e.wkts + e.k), int(e['last'] and not e.over_match and e.wkts + e.k < 10)])
            best = own[own.mid == x].sort_values('u', ascending=False)
            stars = [
                [w, int(i), int(round(u)), int(round(bt)), int(round(bl))] for w, i, u, bt, bl in zip(best.who[:3], best.side[:3], best.u[:3], best[1][:3], best[0][:3])]
            out[x] = dict(inns=inns, odds=pack(250 * q.a, 250 * q.d, q.r, q.k), stars=stars)
            rows.append([x, f.date, f['first'], f.other, f.venue.split(',')[0], result, int(f.end)])
            a, d, n = q.a.to_numpy(), q.d.to_numpy(), len(q)
            swings += [[x, *r] for r in stars]
            worth = np.r_[a + d / 2, (1, .5, 0)[int(f.end)]]
            wild.append([x, int(round(100 * np.abs(np.diff(worth)).sum()))])
            if f.end != 1:
                win = a if f.end == 0 else 1 - a - d
                back.append([x, int(win.argmin()), round(float(win.min()), 4)])
            else:
                lose = np.stack([1 - a - d, a])
                i, j = np.unravel_index(lose.argmax(), lose.shape)
                drawn.append([x, int(j), round(float(lose.max()), 4), int(i)])
            k = min(STRETCH, n)
            jump = worth[k:] - worth[:-k]
            j = int(np.abs(jump).argmax())
            spells.append([x, j, int(round(100 * abs(jump[j]))), int(jump[j] < 0)])
    known = frozen()
    top = lambda l, key, n=12: sorted(l, key=key)[:n]
    rows.sort(key=lambda r: (r[1], r[0]))
    index = dict(last=str(o.date.max()), old=OLD, stretch=STRETCH, tests=rows, fell=known['fell'], honest=known['honest'], back=top(back, lambda r: r[2]), drawn=top(drawn, lambda r: -r[2]), spells=top(spells, lambda r: -r[2]),
                 swings=top(swings, lambda r: -r[3], 20), wild=top(wild, lambda r: -r[1]))
    dump = lambda f, d: (DEST / f).write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    dump('index.json', index)
    for y, d in years.items():
        dump(f'{y}.json', d)
    dump('table.json', table(o, m.reset_index()))


if __name__ == '__main__':
    o, m = L.read()
    years = sorted(m.date.str[:4].astype(int).unique())
    if sys.argv[1] == 'people':
        L.people(o, m.copy(), True).to_parquet(L.OUT / 'who.parquet')
    elif sys.argv[1] == 'balls':
        i, n = map(int, sys.argv[2:] or (0, 1))
        who = pd.read_parquet(L.OUT / 'who.parquet')
        d = deliveries()
        for y in years[i::n]:
            balls(o, m, d, who, y).to_parquet(L.OUT / f'balls_{y}.parquet')
            print(y, flush=True)
    elif sys.argv[1] == 'new':
        who, d, todo = pd.read_parquet(L.OUT / 'who.parquet'), deliveries(), due(o, m)
        for f in L.OUT.glob('balls_*.parquet'):
            f.unlink()
        rest(o, d, todo).to_parquet(L.OUT / 'balls_rest.parquet')
        for y in todo:
            balls(o, m, d, who, y).to_parquet(L.OUT / f'balls_{y}.parquet')
            print(y, flush=True)
    elif sys.argv[1] == 'freeze':
        freeze(o, m)
    elif sys.argv[1] == 'write':
        write(o, m)
