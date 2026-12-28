"""From captain_model.py's odds to what each call cost. Used by captain_test.py and captain_page.py."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from captain_model import LEADS, OUT, STEP, WAIT

TAGS = ('', '_a', '_b')
NEAR = dict(lead=75, rest=40, least=10)                    # "like positions": this many other Tests' declarations with a lead and time this close
AFTER = np.r_[0, WAIT]


def years(a, b, every=''):
    """every='all_': the runs with the whole match in them."""
    k, g, f, e = [], [], [], []
    for y in range(a, b + 1):
        if not (OUT / f'{every}{y}.parquet').exists():
            continue
        k.append(pd.read_parquet(OUT / f'{every}{y}.parquet').assign(year=y))
        with np.load(OUT / f'{every}{y}.npz') as z:
            g.append({n: z[n] for n in z.files})
        for x, n in ((f, 'fourth'), (e, 'follow')):
            if (OUT / f'{every}{n}_{y}.parquet').exists():
                x.append(pd.read_parquet(OUT / f'{every}{n}_{y}.parquet').assign(year=y))
    return pd.concat(k, ignore_index=True), {n: np.concatenate([x[n] for x in g]) for n in g[0]}, *(pd.concat(x, ignore_index=True) if x else None for x in (f, e))


def bend(b, w, d, lead):
    """The odds (win, draw) of the side defending `lead`, with the chase put right."""
    lose, x = np.maximum(1 - w - d, 1e-3), (np.asarray(lead) - 300) / 100
    z = np.stack([w, d * np.exp(b[0]), lose * np.exp(b[1] + b[2] * x)], -1)
    z /= z.sum(-1, keepdims=True)
    return z[..., 0], z[..., 1]


def chase(f, year, tag='', skip=False, seed=None):
    """What earlier years' fourth innings say of the odds given as they began. skip (only while building): every other building year instead.
    seed: learn it from those Tests drawn again, to see how sure it is."""
    f = f[(f.year >= 2009) & ((f.year < 2017) & (f.year != year) if skip else (f.year < year))]
    if seed is not None:
        f = f.iloc[np.random.default_rng([seed, year]).integers(0, len(f), len(f))]
    tag = tag if 'w' + tag in f else ''
    drew, won = (f.end == 1).to_numpy(), ((f.end == 0) == (f.side == 0)).to_numpy() & (f.end != 1).to_numpy()
    w0, d0, lead = f['w' + tag].to_numpy(), f['d' + tag].to_numpy(), f['lead'].to_numpy()

    def loss(b):
        w, d = bend(b, w0, d0, lead)
        p = np.where(drew, d, np.where(won, w, 1 - w - d))
        return -np.log(p.clip(1e-4)).sum() + .5 * (b[0] ** 2 + b[1] ** 2 + b[2] ** 2) / .75 ** 2
    return minimize(loss, np.zeros(3), method='BFGS').x


def price(k, g, f, draw=.5, tags=TAGS, seed=None, bends=None, meet=None):
    """Adds to each position, for the side batting, in points (win 100, draw 100 * `draw`): D closing now, O the best of batting on and closing later,
    H after how many overs that is, and the odds behind them. Also the whole curve. Tests before 2017 are put right by the building years without their own,
    later ones by every year before. bends: what was learnt, kept by captain_page.py, so f isn't needed.
    meet: {Test: how far its odds are moved, as one_clock.pull counts}, so that closing when he did is worth what The Long Game says an over later."""
    k = k.copy()
    curve = None
    for tag in tags:
        G = g['odds' + tag].astype(float)                                # position, overs waited, runs added, (win, draw)
        for y in k.year.unique():
            i = np.flatnonzero((k.year == y) & (k.inn == 2))
            if len(i):
                b = chase(f, y, tag, y < 2017, seed) if bends is None else np.array(bends[tag if tag in ('_a', '_b') else ''][str(min(y, int(max(bends['']))))])
                G[i, ..., 0], G[i, ..., 1] = bend(b, G[i, ..., 0], G[i, ..., 1], k['lead'].to_numpy()[i, None, None] + LEADS)
        if meet:
            import one_clock
            P = one_clock.back(one_clock.pull(np.concatenate([G, 1 - G.sum(-1, keepdims=True)], -1)) + np.array([meet.get(x, (0, 0)) for x in k.mid])[:, None, None])
            G = P[..., :2]
        A, B = g['alive' + tag].astype(float), g['gone' + tag].astype(float)
        out = np.einsum('ihl,ihlo->iho', B, G[:, 1:]).cumsum(1)          # bowled out on the way
        odds = np.concatenate([G[:, :1, 0], np.einsum('ihl,ihlo->iho', A, G[:, 1:]) + out], 1)
        worth = 100 * (odds[..., 0] + draw * odds[..., 1])
        h = worth[:, 1:].argmax(1) + 1
        r = np.arange(len(k))
        k['D' + tag], k['O' + tag], k['H' + tag] = worth[:, 0], worth[r, h], AFTER[h]
        k['dw' + tag], k['dd' + tag], k['ow' + tag], k['od' + tag] = odds[:, 0, 0], odds[:, 0, 1], odds[r, h, 0], odds[r, h, 1]
        curve = odds if curve is None else curve
    k['won'] = np.where(k.end == 1, 100 * draw, np.where((k.end == 0) == (k.side == 0), 100., 0))
    k['drew'] = (k.end == 1) * 1.
    return k, curve


def like(k):
    """Adds `like`: how many OTHER Tests saw a declaration in a like position: same innings, lead and time left close."""
    k, c, out = k.copy(), k[k.end_row], np.zeros(len(k), int)
    for p in range(3):
        i, j = (k.inn == p).to_numpy(), (c.inn == p).to_numpy()
        near = (np.abs(k['lead'].to_numpy()[i, None] - c['lead'].to_numpy()[j]) <= NEAR['lead']) & (np.abs(k.rest.to_numpy()[i, None] - c.rest.to_numpy()[j]) <= NEAR['rest'])
        near &= k.mid.to_numpy()[i, None] != c.mid.to_numpy()[j]
        out[i] = near.sum(1)
    k['like'] = out
    return k


def calls(k, pairs=(('', ''),)):
    """One row for each declaration: what was given up by closing when it was done (`early`) and by not closing sooner (`late`: points given up
    in each over batted on when closing was better, over the 40 before). pairs: which odds choose and which price; halves of the Tests that choose
    for each other can't be fooled by their own luck."""
    c, w = k[k.end_row].copy(), k[~k.end_row & (k.like >= NEAR['least'])]
    at = pd.MultiIndex.from_frame(c[['mid', 'inn']])
    c['early'] = sum((c['O' + a] > c['D' + a]) * (c['O' + b] - c['D' + b]) for a, b in pairs) / len(pairs)
    late = sum((w['D' + a] > w['O' + a]) * (w['D' + b] - w['O' + b]) for a, b in pairs) / len(pairs)
    c['late'] = late.groupby([w.mid, w.inn]).sum().reindex(at).fillna(0).to_numpy() * STEP
    c['net'] = c.late - c.early                                             # above none: too cautious
    return c


HALVES = (('_a', '_b'), ('_b', '_a'))
