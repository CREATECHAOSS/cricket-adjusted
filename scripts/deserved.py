"""Deserved: what each match should have ended as, with the luck taken out. Cricket's try at football's expected goals.

    python scripts/heavy.py --need 1.5 scripts/deserved_data.py      # first: a row a match
    python scripts/heavy.py --need 1 scripts/deserved.py dev         # earlier seasons only
    ... deserved.py final                                            # later seasons. Looked at ONCE
    ... deserved.py after                                            # two numbers for the write-up, worked out afterwards

THE RULES, written on 28 December 2026 before any deserved measure existed. Only the three rivals had been run, on the earlier seasons, to see how noisy results are.

What it is. Every ball has a worth: its runs, and what it did to the runs still to come (deserved_data.py). A match's deserved margin adds the balls up by kind
(dots, ones, fours, sixes, each kind of wicket, extras, the tail's runs, and timing: the same balls falling at a better or worse moment), each kind counted by how
well it repeats in later matches. How a side did on the balls that repeat is what it deserved; the rest is luck, as far as the records can show.
Not recorded, so never claimed: dropped catches, edges, ball speed, line and length, field settings.

Formats, each on its own: Tests, ODIs, T20Is, the IPL, and the ten other T20 leagues together. Earlier seasons are for building; the verdict is on matches
from 2014 (Tests, ODIs), 2017 (T20Is, IPL) and 2019 (leagues) on. A verdict season is forecast from the seasons before it and the matches so far in it.

The test football's expected goals passes: a side's deserved record so far must say more about its next match than what really happened to it. The three rivals:
(a) its record of wins and defeats, (b) its run margins, a chase played out at the usual rate, (c) Elo, which also weighs the opponents.
All go through the same frame (deserved_lib.py): how fast a rating moves and how much it keeps between seasons is picked for each on the earlier seasons,
and all know whose ground it is. Only what is fed in differs. Matches with a winner count; ties and no results are left out.

A format passes if, on its verdict seasons:
1. Who wins next: its log-loss is lower than that of each rival.
2. By how much: its typical squared miss on the next margin is smaller than that of each rival.
3. Against each rival, the 97.5% range of the lead is above nothing on 1 or on 2 (two tries, so a stricter range than 95%).
4. Its forecasts are honest: the 99% range of the calibration slope includes 1.
5. The replays are honest. A replay draws a match's luck again and leaves what repeats. A side given a chance p of the match it played must have won it
   about that often: the 99% range of the slope includes 1, no band of chances with 50 matches or more misses by over 8 points, and the 80% range
   of the replayed margin holds the real one 72% to 88% of the time.
Only formats that pass go on a page: matches, tournaments, sides and players of the others are not shown, and the page names them as failures.
If none passes there is no page and this is written up as a failure.
Changes after this line go in CHANGES.
"""
CHANGES = ['28 December 2026, before the later seasons were opened: design frozen. Three parts, each a match total: scoring off the bat and extras; wickets to the bowlers; and '
           'chance (run-outs, timing, and everything once seven are down). Each part has its own weight, learnt from earlier matches of the format and pulled firmly towards one weight '
           'for all, which would be plain run margins. Dropped in rehearsal for forecasting worse: a weight for each of the twelve kinds of ball, five and six parts, weights shared by all '
           'the white-ball formats, weaker pulling. In rehearsal it was level with run margins in T20s and slightly ahead in Tests and ODIs.',
           '28 December 2026, before the later seasons were opened: rule 5, on the replays, is looked at only in a format that passes rules 1 to 4, since the others are out already.']

import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from deserved_data import BUILD, KINDS, OUT  # noqa: E402
from deserved_lib import boot, logistic, loss, matches, ratings, record  # noqa: E402

DEST = Path(__file__).resolve().parent.parent / 'data' / 'deserved'
START = {'TEST': 2008, 'ODI': 2007, 'T20I': 2011, 'IPL': 2011, 'LEAGUES': 2016}          # first season forecast in rehearsal
T20 = ('T20I', 'IPL', 'LEAGUES')
PARTS = {'scoring': 'dot one two four six extras'.split(), 'wickets': 'bowled caught stumped'.split(), 'chance': 'runout timing tail'.split()}
OPT = dict(ridge=300., kin=.5)


def frame(name, until=None):
    m = matches(name)
    if until:
        m = m[m.year < until].reset_index(drop=True)
    x = m[KINDS].to_numpy() * m.scale.to_numpy()[:, None]
    g = m.margin.to_numpy() * m.scale.to_numpy()
    lim = 3 * np.std(g[m.date.str[:4] < BUILD[name]])
    f = np.clip(g, -lim, lim)
    # a runaway match is held to the same limit in every measure, so that none gains by it
    tot = x.sum(1)
    x = x * np.where(np.abs(tot) > lim, lim / np.maximum(np.abs(tot), 1e-9), 1)[:, None]
    return m, np.column_stack([x[:, [KINDS.index(k) for k in v]].sum(1) for v in PARTS.values()]), f


def walk(name, m, y1, D, single, sister=None):
    """Season by season: weights for the columns of D from earlier seasons (one column: just a slope), then the forecast. Returns win chance, margin and weights."""
    y, f, h, yr = m.won.to_numpy(), m.f.to_numpy(), m.home.to_numpy(), m.year.to_numpy()
    P, G, W = np.full(len(m), np.nan), np.full(len(m), np.nan), {}
    for s in range(START[name], y1):
        tr, te = yr < s, yr == s
        if not te.any():
            continue
        w = weights(D[tr], f[tr], h[tr], None if sister is None else sister(s)) if not single else np.ones(D.shape[1])
        W[s] = w
        d = D @ w
        Z = np.column_stack([h, d / (np.std(d[tr]) + 1e-9)])
        b = np.linalg.lstsq(Z[tr].T @ Z[tr] + np.eye(2), Z[tr].T @ f[tr], rcond=None)[0]
        G[te] = Z[te] @ b
        ok = tr & (y != .5)
        P[te] = 1 / (1 + np.exp(-Z[te] @ logistic(Z[ok], y[ok], ridge=1.)))
    return P, G, W


def weights(D, f, h, sister=None):
    """How much of each kind of ball carries into the next match: next margin on the ratings by kind, pulled towards one weight for all
    (which would be plain run margins), or in T20s towards what the other T20 matches say."""
    Z = np.column_stack([h, D])
    s = f.std()
    one = D.sum(1)
    base = max(float((one @ (f - h * (h @ f) / max(h @ h, 1)))) / float(one @ one + 1e-9), .05)
    prior = np.r_[0, np.full(D.shape[1], base)]
    if sister is not None:
        prior[1:] = OPT['kin'] * sister * base / max(sister.mean(), 1e-6) + (1 - OPT['kin']) * base
    sd = np.r_[1, D.std(0)]                                                   # a kind that never varies between sides learns nothing and stays where it was
    R = np.diag(np.r_[.01, np.full(D.shape[1], OPT['ridge'] * np.median(sd[1:]) ** 2)])
    return np.linalg.solve(Z.T @ Z + R, Z.T @ f + R @ prior)[1:] / base


GRID = [(K, c) for c in (1., .8, .6, .4) for K in (.03, .06, .1, .15, .22, .3)]


def tune(name, m, x, y1):
    """The pace and memory of each measure, by its log-loss and margin miss in rehearsal. Returns {measure: (K, carry)}."""
    a, b, s, won = m.a.to_numpy(), m.b.to_numpy(), m.season.to_numpy(), 2 * m.won.to_numpy() - 1
    ev = ((m.year >= START[name]) & (m.won != .5)).to_numpy()
    out, best = {}, {}
    for K, c in GRID:
        for k, D in (('deserved', lambda: ratings(a, b, x, s, K, c)), ('margin', lambda: ratings(a, b, m.f, s, K, c)),
                     ('elo', lambda: ratings(a, b, won, s, K, c)), ('record', lambda: record(a, b, won, s, K, c))):
            P, G, _ = walk(name, m, y1, D(), k != 'deserved')
            l = loss(P[ev], m.won.to_numpy()[ev]).mean() + .5 * ((G[ev] - m.f.to_numpy()[ev]) ** 2).mean() / m.f.var()
            if l < best.get(k, 9):
                best[k], out[k] = l, (K, c)
    return out


def run(name, m, x, y1, pick, sister=None):
    a, b, s, won = m.a.to_numpy(), m.b.to_numpy(), m.season.to_numpy(), 2 * m.won.to_numpy() - 1
    D = dict(deserved=ratings(a, b, x, s, *pick['deserved']), margin=ratings(a, b, m.f, s, *pick['margin']),
             elo=ratings(a, b, won, s, *pick['elo']), record=record(a, b, won, s, *pick['record']))
    return {k: walk(name, m, y1, d, k != 'deserved', sister) for k, d in D.items()}


def marks(m, R, y0):
    ev = ((m.year >= y0) & (m.won != .5)).to_numpy()
    y, f = m.won.to_numpy()[ev], m.f.to_numpy()[ev]
    L = {k: loss(v[0][ev], y) for k, v in R.items()}
    S = {k: (v[1][ev] - f) ** 2 / f.var() for k, v in R.items()}
    return dict(n=int(ev.sum()), loss={k: round(float(v.mean()), 4) for k, v in L.items()}, miss={k: round(float(v.mean()), 4) for k, v in S.items()},
                lead={k: [[round(t, 4) for t in boot(q[k] - q['deserved'], q=(1.25, 98.75))] for q in (L, S)] for k in ('record', 'margin', 'elo')})


def rehearse(names=BUILD):
    for name in names:
        y1 = int(BUILD[name])
        m, x, f = frame(name, y1)
        m['f'] = f
        pick = tune(name, m, x, y1)
        R = run(name, m, x, y1, pick)
        r = marks(m, R, START[name])
        print(name, r['n'], pick, '\n  loss', r['loss'], 'miss', r['miss'], '\n  lead', r['lead'])
        print('   weights', dict(zip(PARTS, np.round(R['deserved'][2][max(R['deserved'][2])], 2).tolist())), flush=True)


def final():
    out = {}
    for name in BUILD:
        y0 = int(BUILD[name])
        m, x, f = frame(name, y0)
        m['f'] = f
        pick = tune(name, m, x, y0)                                            # pace and memory from the building seasons, then left alone
        m, x, f = frame(name)
        m['f'] = f
        R = run(name, m, x, int(m.year.max()) + 1, pick)
        r = marks(m, R, y0)
        ev = ((m.year >= y0) & (m.won != .5)).to_numpy()
        y, z = m.won.to_numpy()[ev], np.log(R['deserved'][0][ev] / (1 - R['deserved'][0][ev]))[:, None]
        g = np.random.default_rng(2)
        b = [logistic(z[i], y[i])[0] for i in (g.integers(0, len(y), len(y)) for _ in range(1000))]
        r['slope'] = [round(float(v), 3) for v in (logistic(z, y)[0], *np.percentile(b, (.5, 99.5)))]
        r['weights'] = {str(s): np.round(w / w.mean(), 3).tolist() for s, w in R['deserved'][2].items() if s >= y0}
        r['pick'] = pick
        rivals = ('record', 'margin', 'elo')
        r['rules'] = [all(r['loss']['deserved'] < r['loss'][k] for k in rivals), all(r['miss']['deserved'] < r['miss'][k] for k in rivals),
                      all(max(v[1] for v in r['lead'][k]) > 0 for k in rivals), r['slope'][1] <= 1 <= r['slope'][2]]
        r['passed'] = all(r['rules'])
        out[name] = r
        print(name, r['n'], 'PASS 1-4' if r['passed'] else 'fail', r['rules'], '\n  loss', r['loss'], 'miss', r['miss'], '\n  lead', r['lead'], '\n  slope', r['slope'], 'weights', list(r['weights'].values())[-1], pick, flush=True)
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / 'check.json').write_text(json.dumps(dict(formats=out), indent=1) + '\n', encoding='utf-8', newline='\n')


def after():
    """Worked out after the verdict, so no proof of anything: run margins against the other two rivals, and everything against a coin with the ground known."""
    d = json.loads((DEST / 'check.json').read_text(encoding='utf-8'))
    d['after'] = {}
    for name in BUILD:
        y0 = int(BUILD[name])
        m, x, f = frame(name)
        m['f'] = f
        R = run(name, m, x, int(m.year.max()) + 1, d['formats'][name]['pick'])
        R['home'] = walk(name, m, int(m.year.max()) + 1, np.zeros((len(m), 1)), True)
        ev = ((m.year >= y0) & (m.won != .5)).to_numpy()
        L = {k: loss(v[0][ev], m.won.to_numpy()[ev]) for k, v in R.items()}
        d['after'][name] = dict(home=round(float(L['home'].mean()), 4), margin_ahead={k: [round(v, 4) for v in boot(L[k] - L['margin'])] for k in ('record', 'elo', 'home')})
        print(name, d['after'][name])
    (DEST / 'check.json').write_text(json.dumps(d, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    {'dev': rehearse, 'final': final, 'after': after}[sys.argv[1]](*([sys.argv[2:]] if sys.argv[2:] else []))
