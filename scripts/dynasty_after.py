"""The Next Ten Years, after the one look: how big an effect of the men's ages the test could have seen, the great falls, and the oldest and youngest sides today.

    python scripts/heavy.py --need 1 scripts/dynasty_after.py         # data/dynasties/after.json. Nothing here changes a verdict
"""
import json

import numpy as np
import pandas as pd

from dynasty_model import AHEAD, DEST, FINAL, FORMATS, MODELS, WORK, drift, forecast, lead, luck, pairs, table

FALLS = [('West Indies', 1995), ('Australia', 2007), ('Sri Lanka', 2015)]                # named in the brief; each is looked at from the end of the year before
PLANT = (.02, .03, .04, .05, .06, .08, .1)


def planted(R, D):
    """The smallest gap that makes the key question pass, when sides with one step (a standard deviation) more left in their men are made that much better."""
    out = {}
    for h in AHEAD:
        P = pairs(R, D, h)
        late, true = (P.then >= P.fmt.map(FINAL)).to_numpy(), P.o.copy()
        z = P.left / P.groupby('fmt').left.transform('std')
        for g in PLANT:
            P['o'] = true + g * z
            a, b = forecast(P, MODELS['men']), forecast(P, MODELS['pack'])
            on = np.isfinite(b)
            if lead(P, a, b, on & late, deals=1)[0] > 0 and lead(P, a, b, on, deals=1000)[1] > 0:
                out[h] = g
                break
        else:
            out[h] = None
    return out


def old_and_strong(R):
    """Sides above the average of the eight strongest, split at the usual age of such sides: how far each half moved,
    and the gap between the halves once sides of the same strength are compared."""
    v = R.set_index(['fmt', 'side', 'year']).v
    rows = []
    for h in (3, 5, 10):
        x = R[(R.v > 0) & R.fmt.isin(['TEST', 'ODI'])].copy()
        x['then'] = [v.get((f, s, y + h), np.nan) for f, s, y in zip(x.fmt, x.side, x.year)]
        x = x.dropna(subset='then')
        x['d'], x['old'] = x.then - x.v, x.age > x.groupby('fmt').age.transform('median')
        r = np.random.default_rng(0)
        S = x.side.unique()
        by = {s: g for s, g in x.groupby('side')}
        gap = lambda t: t.d[t.old].mean() - t.d[~t.old].mean()
        def level(t):
            X = np.c_[np.ones(len(t)), t.v, t.fmt == 'TEST', t.old].astype(float)
            return np.linalg.lstsq(X, t.d, rcond=None)[0][-1]
        draws = [level(pd.concat([by[s] for s in r.choice(S, len(S))])) for _ in range(500)]
        rows.append([h, len(x), *(round(float(q), 3) for q in (x.d[x.old].mean(), x.d[~x.old].mean(), x.v[x.old].mean(), x.v[~x.old].mean(), gap(x), level(x), *np.nanquantile(draws, (.05, .95))))])
    return dict(cols='years sides older younger older_start younger_start gap same_strength low high'.split(), rows=rows)


def main():
    R, D = table()
    raw = pd.concat([pd.read_parquet(WORK / f'{f}_men.parquet') for f in FORMATS])
    raw['a'], raw['s'] = raw.age.fillna(28) * raw.share, raw.share
    raw = raw.groupby(['fmt', 'year', 'side'])[['a', 's']].sum()
    R['mean_age'] = [round(float(raw.a[k] / raw.s[k]), 1) for k in zip(R.fmt, R.year, R.side)]
    noise = luck(D[[FINAL[f] > y for f, y in zip(D.fmt, D.year)]])
    v = R.set_index(['fmt', 'side', 'year'])
    P = {h: pairs(R, D, h) for h in AHEAD}
    out = dict(planted=planted(R, D), strong=old_and_strong(R))

    # everything together, a sum made only after the verdicts
    big = {}
    for h in AHEAD:
        q = {k: forecast(P[h], MODELS[k]) for k in ('same', 'country', 'pack')}
        on = np.isfinite(q['pack'])
        big[h] = {k: lead(P[h], q['pack'], q[k], on) for k in ('same', 'country')}
    out['together'] = big

    falls = []
    for side, y in FALLS:
        for f in ('TEST', 'ODI'):
            y0 = y - 1
            now = v.loc[(f, side, y0)]
            peers = R[(R.fmt == f) & (R.year == y0)]
            row = dict(side=side, fmt=f, year=y0, v=round(float(now.v), 3), place=int((peers.v > now.v).sum()) + 1, of=len(peers), age=float(now.mean_age), age_place=int((peers.mean_age > now.mean_age).sum()) + 1)
            for h in (5, 10):
                p = P[h]
                i = np.flatnonzero((p.fmt == f) & (p.side == side) & (p.year == y0))
                q = {k: forecast(p, MODELS[k]) for k in ('pack', 'men')}
                w = 1.2816 * np.sqrt(drift(p, q['pack'], y0, noise))
                later = R[(R.fmt == f) & (R.year == y0 + h)]
                row[str(h)] = dict(v=round(float(v.v[(f, side, y0 + h)]), 3), place=int((later.v > v.v[(f, side, y0 + h)]).sum()) + 1,
                                   **({'pack': round(float(q['pack'][i[0]]), 3), 'men': round(float(q['men'][i[0]]), 3), 'wide': round(float(w), 3)} if len(i) and np.isfinite(q['pack'][i[0]]) else {}))
            falls.append(row)
    out['falls'] = falls

    # today: age against strength, over the years since 2000
    today = {}
    for f in FORMATS:
        x = R[(R.fmt == f) & (R.year >= 2000)]
        b = np.polyfit(x.v, x.mean_age, 1)
        t = x[x.year == x.year.max()].assign(extra=lambda d: d.mean_age - np.polyval(b, d.v)).sort_values('extra', ascending=False)
        today[f] = [[r.side, round(float(r.v), 3), float(r.mean_age), round(float(r.extra), 1)] for r in t.itertuples()]
    out['today'] = today
    stays = {}
    for f in FORMATS:
        top = {y: g.set_index('side').v.idxmax() for y, g in R[R.fmt == f].groupby('year')}
        stays[f] = {h: [sum(top[y] == top[y + h] for y in top if y + h in top), sum(y + h in top for y in top)] for h in AHEAD}
    out['stays'] = stays
    b = {h: None for h in AHEAD}
    for h in AHEAD:
        from dynasty_model import learn
        w = learn(P[h], MODELS['pack'])
        b[h] = [round(float(x), 3) for x in w]
    out['pull'] = b
    (DEST / 'after.json').write_text(json.dumps(out, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')
    for k, x in out.items():
        print(k, *(x if isinstance(x, list) else [f'{a}: {z}' for a, z in x.items()]), sep='\n   ')


if __name__ == '__main__':
    main()
