"""Data for one-cricket/: how each bowler is, or would be, scored off in every competition and phase.

    python scripts/heavy.py --need 1.7 scripts/one_cricket_page.py      # after one_cricket.py cache and one_cricket_tables.py all

Writes data/one-cricket/bowlers.json. Only what passed scripts/one_cricket_backtest.py is in it: runs off the bat from bowlers. For a
competition or phase a man has bowled in, the forecast is made with that part of his record hidden, so it can be put next to the real
thing. Numbers are thousandths of the average over there: 950 is 5% cheaper than usual.
"""
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import one_cricket_backtest as bt
from every_ball import root
from one_cricket import MET, TASKS, Skills
from one_cricket_tables import styles

ROOT = Path(__file__).resolve().parent.parent
LEAST, PLAYED, NEW = 300, 120, 30          # balls to be on the page; balls in a competition to compare; innings a newcomer's range is for
LABEL = dict(TEST='Tests', ODI='ODIs', T20I='T20Is', NTB='T20 Blast', SMA='Syed Mushtaq Ali', SAT='SA20', ILT='ILT20')
M = len(MET)


def people():
    """Name, side and first and last year of every bowler, from the ball files."""
    import pandas as pd
    name, side, years = {}, {}, {}
    for c in TASKS:
        d = pd.read_parquet(root() / 'every_ball' / f'{c}.parquet', columns=['date', 'bowler_id', 'bowler', 'bowl'])
        for (i, n, t), g in d.groupby(['bowler_id', 'bowler', 'bowl'], sort=False).date:
            lo, hi = g.min(), g.max()
            name.setdefault(i, Counter())[n] += len(g)
            side.setdefault(i, {}).setdefault(c in ('TEST', 'ODI', 'T20I'), []).append((hi, t))
            a = years.get(i, ('9', '0'))
            years[i] = (min(a[0], lo), max(a[1], hi))
    return {i: (name[i].most_common(1)[0][0], max(side[i].get(True) or side[i][False])[1], int(years[i][0][:4]), int(years[i][1][:4])) for i in name}, max(y[1] for y in years.values())


def test_names():
    """Every man who has played a Test since 1877, by his Cricsheet name: Cricsheet itself lacks the early ones and a few later."""
    t = json.loads((ROOT / 'data' / 'tests' / 'hist_tests_careers.json').read_text(encoding='utf-8'))['rows']['all']
    i, j = t['cols'].index('cs'), t['cols'].index('name')
    return {r[i] or r[j] for r in t['data']}


def elsewhere():
    """Bowlers in the site's ODI and T20I files, which hold matches the ball files here lack (Afghanistan's, for one): {name}, and sides by id."""
    out, side = [], {}
    for f in ('ODI', 'T20I'):
        d = json.loads((ROOT / 'data' / 'white-ball' / f'wb_ml_{f}.json').read_text(encoding='utf-8'))
        i = d['bowl_cols'].index('p')
        out.append({d['players'][r[i]] for r in d['bowl']})
        for r in json.loads((ROOT / 'data' / 'white-ball' / f'wb_ridge_{f}.json').read_text(encoding='utf-8'))['rows']:
            if r['role'] == 'bowl' and len(r['teams']) == 1:
                side[r['id']] = r['teams'][0]
    return out, side


def ratio(eta, w):
    """Runs a ball against par, from the log rates of the three ways of scoring."""
    return (w * np.exp(eta[..., 1:])).sum(-1) / np.maximum(w.sum(-1), 1e-9)


def forecast(name):
    """For every bowler and cell of a view: balls, forecast without that cell, its spread with luck, the real thing; and his best estimate."""
    bt.view(name)
    T, n = bt.T, len(bt.IDS)
    opt, sty, phi = bt.OPT, styles(bt.IDS), bt.Later('bowl').phi()
    z = np.load(root() / 'one_cricket' / 'upto_all.npz')
    now = z['kw'][:, 2].max() + .97
    o, e, raw, g, gv = bt.table('all', 'bowl', opt['tau'], now, n)
    balls, ro, re = raw[..., 8], raw[..., :M], raw[..., M:2 * M]
    idx = np.flatnonzero(balls.sum(1) > 0)
    x = np.stack([np.ones(n), sty == 1, sty == 2], 1).astype(float)
    flat, ph = lambda a: a.reshape(len(a), -1), np.tile(phi, T)
    model = Skills(opt['k'], opt['rounds'], opt['ridge'], bt.LIKE, opt['pool']).fit(flat(o[idx]), flat(e[idx]), ph, x[idx], g[idx], gv[idx])
    keep = np.flatnonzero(balls.sum(1) >= LEAST)
    ask = lambda i, o, e: [a.reshape(-1, T, M) for a in model.predict(flat(o), flat(e), ph, x[i], g[i], gv[i])[:2]]
    best, _ = ask(keep, o[keep], e[keep])
    blind, var = np.zeros((len(keep), T, M)), np.zeros((len(keep), T, M))
    for t in range(T):
        oo, ee = o[keep].copy(), e[keep].copy()
        oo[:, t], ee[:, t] = 0, 0
        a, v = ask(keep, oo, ee)
        blind[:, t], var[:, t] = a[:, t], v[:, t]
    # what an average over costs now, and how its runs split
    k, v = z['kw'], z['vw']
    c = bt.cell(k[:, 1], k[:, 3], k[:, 3])
    late = np.zeros(len(k), bool)
    for t in range(T):
        late |= (c == t) & (k[:, 2] > k[c == t, 2].max() - 3) if (c == t).any() else False
    tot = np.stack([np.bincount(c[late], q[late], T) for q in v.T], 1)
    innings = np.bincount(c, v[:, 8], T) / np.maximum(np.bincount(c, v[:, 9], T), 1)      # balls a bowler gets in one innings there
    R = bt.RUNS[1:]
    par = re.sum(0)[:, 1:] * R                                                            # runs expected, by way of scoring
    there = par.sum(1) > 0                                                                 # Tests have no closing overs
    level = np.where(there, (ro.sum(0)[:, 1:] * R).sum(1) / np.maximum(par.sum(1), 1e-9), 1)
    per = par / np.maximum(balls.sum(0), 1)[:, None]                                       # and on one ball
    f, b = ratio(blind, par[None]) / level, ratio(best, par[None]) / level
    played = balls[keep]
    size = np.where(played >= PLAYED, played, NEW * innings)
    mu = size[..., None] * per[None] / R * np.exp(blind[..., 1:])                          # events of each kind over that many balls
    sd = np.sqrt(((phi[1:] * mu + mu**2 * (np.exp(var[..., 1:]) - 1)) * R**2).sum(-1)) / np.maximum(size * per.sum(1)[None], 1e-9) / level
    real = (ro[keep][..., 1:] @ R) / np.maximum(re[keep][..., 1:] @ R, 1e-9) / level
    # The range was tested on first spells of 30 innings. Over whole careers it can be too narrow (Tests above all), so it is widened, never
    # narrowed, until four men in five are inside it.
    wide = np.ones(T)
    for t in np.flatnonzero(there):
        u = played[:, t] >= PLAYED
        wide[t] = max(1, np.quantile(np.abs(real[u, t] - f[u, t]) / sd[u, t], .8) / 1.2816)
        print(f'  {bt.NAMES[t]:11s} {u.sum():4d} bowlers, range x{wide[t]:.2f}, real on forecast: slope {np.polyfit(f[u, t], real[u, t], 1)[0]:.2f}, r {np.corrcoef(f[u, t], real[u, t])[0, 1]:.2f}')
    sd = sd * wide
    rough = (ro[keep][..., 1:] @ R) / np.maximum(played, 1) * 6
    return dict(keep=keep, balls=played, f=f, sd=sd, real=real, rough=rough, best=b, eta=best, par=par, cost=6 * (tot[:, 1:M] @ R) / np.maximum(tot[:, 8], 1), innings=innings,
                mean=(ro.sum(0) / np.maximum(re.sum(0), 1e-9))[:, 1:])


def picture(players):
    """The home page's card: every bowler with 1,200 Test balls, forecast from the rest of his cricket across, what really happened up."""
    from number_pictures import LINE, PEACH, SOFT, dot, svg, text
    pts = [(p[7][1] / 10 - 100, p[7][3] / 10 - 100, p[7][2], p[0]) for p in players if p[7][0] >= 1200]
    x, y = lambda v: 480 + 17 * v, lambda v: 262 + 6.4 * v                                # cheap is left and up; on the line, forecast and fact agree
    parts = [f'<path d="M{x(-22):.0f} {y(-22):.0f}L{x(24):.0f} {y(24):.0f}" stroke="{LINE}" stroke-width="3"/>',
             text(48, 510, '← cheaper in the rest of his cricket', 24, SOFT, 'start', 400), text(912, 56, 'cheaper in Tests ↑', 24, SOFT, 'end', 400)]
    named = {'SM Boland': 'Boland', 'JJ Bumrah': 'Bumrah', 'SP Narine': 'Narine'}
    x, y = (lambda f, lo, hi: lambda v: min(hi, max(lo, f(v))))(x, 34, 926), (lambda f, lo, hi: lambda v: min(hi, max(lo, f(v))))(y, 82, 474)      # nobody is left out
    parts += [dot(x(a), y(b), 9 if n in named else 5, PEACH if n in named else SOFT, 1 if n in named else .7) for a, b, _, n in sorted(pts, key=lambda q: q[3] in named)]
    parts += [text(x(a) + (16 if n != 'JJ Bumrah' else -14), y(b) + (9 if n != 'JJ Bumrah' else 40), named[n], 28, PEACH) for a, b, _, n in pts if n in named]
    return svg(parts)


def main():
    who, last = people()
    capped, (white, home) = test_names(), elsewhere()
    A, B = forecast('comp'), forecast('phase')
    bt.view('comp')
    keep, sty = A['keep'], styles(bt.IDS)
    p = lambda a: np.rint(np.asarray(a) * 1000).astype(int).tolist()

    def cells(D, r):
        """[balls, forecast, spread, real or 0, real runs an over x 100] for each cell, flat. A man's `seen` says if he has bowled in
        Tests, ODIs and T20Is at all, here or in a match this data lacks."""
        out = []
        for t in range(D['f'].shape[1]):
            seen = D['balls'][r, t] >= PLAYED
            out += [int(D['balls'][r, t]), *p([D['f'][r, t], D['sd'][r, t], D['real'][r, t] if seen else 0]), int(round(100 * D['rough'][r, t])) if seen else 0]
        return out
    at = {q: r for r, q in enumerate(B['keep'])}
    # fingerprint: small runs, fours and sixes against the average over, in Tests, ODIs and T20Is, everything known counted
    fp = np.exp(A['eta'][:, :3, 1:]) / A['mean'][None, :3]
    players = []
    for r, q in enumerate(keep):
        i = bt.IDS[q]
        n, side, first, end = who[i]
        side = home.get(i, side) if A['balls'][r, 1:3].sum() == 0 else side
        seen = [int(A['balls'][r, 0] > 0 or n in capped), *(int(A['balls'][r, 1 + j] > 0 or n in white[j]) for j in (0, 1))]
        players.append([n, side, int(sty[q]), first, end, int(A['balls'][r].sum()), seen, cells(A, r), cells(B, at[q]), p(fp[r].ravel())])
    players.sort(key=lambda a: -a[5])
    out = dict(meta=dict(last=last, least=LEAST, played=PLAYED, new=NEW, bowlers=len(players), balls=int(A['balls'].sum()),
                         comps=[LABEL.get(c, c) for c in TASKS], cost=[round(float(c), 2) for c in A['cost']],
                         phases=['Tests: new ball', 'Tests: older ball', '', 'ODIs: overs 1–10', 'ODIs: overs 11–40', 'ODIs: overs 41–50', 'T20: overs 1–6', 'T20: overs 7–16', 'T20: overs 17–20'],
                         phasecost=[round(float(c), 2) for c in B['cost']]), players=players)
    path = ROOT / 'data' / 'one-cricket' / 'bowlers.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    (ROOT / 'data' / 'home' / 'one-cricket.svg').write_text(picture(players), encoding='utf-8', newline='\n')
    print(len(players), 'bowlers', path.stat().st_size // 1024, 'KB', out['meta'])


if __name__ == '__main__':
    main()
