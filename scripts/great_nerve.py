"""Who stands up when it matters most? The second of The Greatest Matches' two tests (the first: great_test.py).

    python scripts/heavy.py --need 3 scripts/great_nerve.py balls T20      # and ODI, TEST -> .refresh/great/nerve_<format>.parquet
    python scripts/heavy.py scripts/great_nerve.py judge                   # one look -> data/greatest-matches/nerve.json

THE RULE, written on 28 December 2026 before anybody's record under pressure was looked at.
What is known already (Myth Lab): nobody can be shown to be better or worse in knock-outs, in chases or in fourth innings; in T20s a
small part of a finisher's edge at the death is real. So a man is held against himself in the same part of an innings, and being
good at the death doesn't count as nerve.

Changed before anything was looked at: the trees are also told the year, and the chances are those of great_test.py's second rule.
Finishing has got better, so without it a whole generation would have looked as if it had nerve.

  A ball's weight    how far an ordinary ball in that spot moved the chances, from trees fitted on the other half of the matches.
  When it matters    the tenth of a format's balls with the most weight.
  What he did        how far the ball moved his side's chances, over its weight, less what trees fitted on the other half of the
                     matches expect there from this batter against this bowler (their records in other matches, his balls faced).
                     Byes and run-outs at the other end go to nobody.
  His edge           his average when it matters less his average on other balls in the same part of an innings (T20: overs 1-6, 7-15,
                     16-20; ODI: 1-10, 11-40, 41-50; Tests: each innings of the match), the parts weighed by how much they can tell.
  Does it repeat?    His matches are numbered in order; the edge in the odd ones against the edge in the even ones, over everybody
                     with 30 such balls in each. The size is what the two halves share: the spread of true edges.

Six trials: batting and bowling in T20s, ODIs and Tests. A trial passes if the halves agree more than in 95% of shuffles that pair
each man's odd matches with another man's even ones, after Holm's correction for six. Only then are names given, and only men whose
own edge, drawn in towards nought as far as the trial says it should be, has a 95% range clear of nought. If none passes the page
says that nobody can be shown to have it, and how big an edge this could have missed (planted edges found four times in five).

THE LOOK, 28 December: none of the six passes (p from 0.53 to 0.93; the halves agree by -0.09 to 0.00). After it a slip was put right: a
Test batter's own run-outs had been left out. Before that his trial read p 0.44; no verdict changed. An ordinary true gap between
men of 0.07 of a ball's weight in T20s, 0.11 in ODIs or 0.18 to 0.22 in Tests would have been found four times in five: about 2 to 5
points of win chance in a match with such balls.
"""
import json
import sys

import numpy as np
import pandas as pd

from great_model import HERE, OUT, read, steps

LEAST, TOP = 30, .1
PARTS = {'T20': [6, 15], 'ODI': [10, 40]}
NOT_HIS = {'run out', 'retired hurt', 'retired out', 'retired not out', 'obstructing the field', 'handled the ball', 'timed out'}


def halves(X, y, fold, rounds=120, leaf=300):
    from sklearn.ensemble import HistGradientBoostingRegressor
    out = np.empty(len(y))
    for a in (0, 1):
        m = HistGradientBoostingRegressor(max_iter=rounds, learning_rate=.08, min_samples_leaf=leaf, early_stopping=False).fit(X[fold != a], y[fold != a])
        out[fold == a] = m.predict(X[fold == a])
    return out


def balls(g):
    from every_ball import expected, load
    cols = 'comp mid date inn over ball legal striker striker_id bowler bowler_id runs extras byes wide nb kind out'.split()
    e = expected(load(g, cols)).rename(columns=dict(p='pw'))
    e = e.drop(columns=['down', 'score', 'year'])
    if g == 'TEST':
        from long_page import moves
        t = pd.read_parquet(OUT / 'TEST_p.parquet')
        up, bats, bowls = moves(t)
        e = e[e.mid.isin(t.mid.unique())]
        e['n'], t['at'] = e.groupby(['mid', 'inn', 'over']).cumcount(), np.arange(len(t))
        e = e.merge(t[['mid', 'inn', 'over', 'n', 'at']], on=['mid', 'inn', 'over', 'n'])
        t = t.iloc[e['at'].to_numpy()].reset_index(drop=True)
        up = up.iloc[e['at'].to_numpy()].to_numpy()
        me = np.where(t.side == 0, t.a, t.b)
        X = np.stack([t.year, t.inn, t.wkts, t['lead'], me, t.d, t.over_match], 1).astype('float32')
        part = t.inn.to_numpy()
    else:
        d, m = read(g)
        d['p'] = pd.read_parquet(OUT / f'{g}_p.parquet').p
        d['up'] = steps(d) * np.where(d.inn == 1, 1, -1)
        d['mid'], d['comp'] = m.mid.to_numpy()[d.m], m.comp.to_numpy()[d.m]
        k = ['comp', 'mid', 'inn']
        d['n'], e['n'] = d.groupby(k).cumcount(), e.groupby(k).cumcount()
        e = e.merge(d[[*k, 'n', 'left', 'down', 'score', 's', 'p', 'up', 'tot']].rename(columns=dict(down='dn', score='sc')), on=[*k, 'n'])
        assert (e.tot == e.runs + e.extras).all()
        e['mid_year'] = e.date.str[:4].astype(int)
        up, one = e.up.to_numpy(), (e.inn == 0).to_numpy()
        X = np.stack([e.mid_year, e.inn, e.left, e.dn, np.where(one, e.sc, e.s + 1 - e.sc), np.where(one, 1 - e.p, e.p)], 1).astype('float32')
        part = np.digitize(e.over, PARTS[g])
    fold = np.random.default_rng(2).integers(0, 2, e.match.max() + 1)[e.match.to_numpy()]
    weight = np.maximum(halves(X, np.abs(up), fold), .02)
    y = up / weight
    fair = halves(np.column_stack([X, e.pw, e.xr]).astype('float32'), y, fold)
    pd.DataFrame(dict(mid=e.comp + e.mid, date=e.date, bat=e.striker_id, batter=e.striker, bowl=e.bowler_id, bowler=e.bowler, part=part, weight=weight, did=y - fair,
                      his=(e.byes == 0) & ~((e.kind == 'run out') & (e.out != e.striker)), ball=(e.byes == 0) & ~e.kind.isin(NOT_HIS))).to_parquet(OUT / f'nerve_{g}.parquet')
    print(g, len(e), 'balls; weight at the top tenth', np.quantile(weight, 1 - TOP).round(2), 'mean', weight.mean().round(2))


def edges(d, top):
    """One row per man with enough balls that mattered in both halves: his edge in the odd matches, in the even ones, and how sure each is."""
    # d: who, mid, date, part, weight, did
    d = d.sort_values(['who', 'date', 'mid'], kind='stable')
    new = (d.who != d.who.shift()) | (d.mid != d.mid.shift())
    d['half'] = (new.groupby(d.who).cumsum() % 2).to_numpy()
    d['on'] = (d.weight >= top).to_numpy().astype(int)
    t = d.groupby(['who', 'half', 'part', 'on']).did.agg(['sum', 'size', lambda x: float((x ** 2).sum())]).unstack('on', fill_value=0)
    t.columns = ['s0', 's1', 'n0', 'n1', 'q0', 'q1']
    t = t[(t.n0 > 0) & (t.n1 > 0)]
    t['w'] = t.n0 * t.n1 / (t.n0 + t.n1)
    t['gap'] = t.w * (t.s1 / t.n1 - t.s0 / t.n0)
    h = t.groupby(['who', 'half'])[['gap', 'w', 'n1', 'q0', 'q1', 'n0']].sum()
    h['gap'] /= h.w
    h = h[h.n1 >= LEAST].unstack('half').dropna()
    return pd.DataFrame(dict(a=h.gap[1], b=h.gap[0], wa=h.w[1], wb=h.w[0], n=h.n1[0] + h.n1[1], noise=(h.q0.sum(axis=1) + h.q1.sum(axis=1)) / (h.n0.sum(axis=1) + h.n1.sum(axis=1))))


def shared(a, b, w):
    """Covariance of the two halves over men: the square of the spread of true edges."""
    return float((w * (a - np.average(a, weights=w)) * (b - np.average(b, weights=w))).sum() / w.sum())


def trial(e, shuffles=4000, seed=0):
    r = np.random.default_rng(seed)
    a, b, w = e.a.to_numpy(), e.b.to_numpy(), np.sqrt(e.wa * e.wb).to_numpy()
    got = shared(a, b, w)
    noise = np.array([shared(a, b[j], np.sqrt(e.wa.to_numpy() * e.wb.to_numpy()[j])) for j in (r.permutation(len(e)) for _ in range(shuffles))])
    boot = [shared(a[j], b[j], w[j]) for j in (r.integers(0, len(e), len(e)) for _ in range(shuffles))]
    need = np.quantile(noise, .95)
    missed = next((s for s in np.arange(.01, 3, .01) if np.mean([shared(a[j] + t, b[k] + t, w) > need for j, k, t in ((r.permutation(len(e)), r.permutation(len(e)), r.normal(0, s, len(e))) for _ in range(200))]) >= .8), None)
    root = lambda v: float(np.sign(v) * np.sqrt(abs(v)))
    return dict(men=len(e), p=float((1 + (noise >= got).sum()) / (1 + shuffles)), spread=root(got), low=root(np.percentile(boot, 2.5)), high=root(np.percentile(boot, 97.5)),
                corr=float(got / np.sqrt(shared(a, a, w) * shared(b, b, w))), missed=missed)


def judge():
    out = {}
    for g in ('T20', 'ODI', 'TEST'):
        f = pd.read_parquet(OUT / f'nerve_{g}.parquet')
        top = float(np.quantile(f.weight, 1 - TOP))
        for role, mine, sign in (('bat', f.his, 1), ('bowl', f.ball, -1)):
            d = f.loc[mine, [role, 'mid', 'date', 'part', 'weight', 'did']].rename(columns={role: 'who'})
            d['did'] *= sign
            e = edges(d, top)
            x = trial(e)
            on = d[(d.weight >= top) & d.who.isin(e.index)]
            x.update(top=top, stake=float(on.weight.mean()), each=float(len(on) / on.groupby(['who', 'mid']).ngroups))      # points a ball is worth there, and such balls in a match that has any
            n = f[mine].groupby(role)[{'bat': 'batter', 'bowl': 'bowler'}[role]].last()
            both, w = (e.a * e.wa + e.b * e.wb) / (e.wa + e.wb), e.wa + e.wb
            both -= np.average(both, weights=w)
            v = e.noise / w
            pull = max(x['spread'], 0) ** 2 / (max(x['spread'], 0) ** 2 + v)
            lo, hi = pull * both - 1.96 * np.sqrt(pull * v), pull * both + 1.96 * np.sqrt(pull * v)
            # every man as he looks on paper: his edge in odd matches, in even ones, overall, and a 95% range, in hundredths of a ball's weight
            x['mean'] = [round(float(100 * np.average(q, weights=k))) for q, k in ((e.a, e.wa), (e.b, e.wb))]
            x['his'] = sorted([str(n[i]), *(int(round(100 * q)) for q in (r.a - np.average(e.a, weights=e.wa), r.b - np.average(e.b, weights=e.wb), both[i], 1.96 * v[i] ** .5)), int(r.n)] for i, r in e.iterrows())
            x['clear'] = [int((lo > 0).sum()), int((hi < 0).sum())]
            out[f'{g}_{role}'] = x
    order = sorted(out, key=lambda k: out[k]['p'])
    ok = True
    for i, k in enumerate(order):                                        # Holm
        ok = ok and out[k]['p'] < .05 / (len(order) - i)
        out[k]['passed'] = ok
    for k, x in out.items():
        print(k, {q: v if not isinstance(v, float) else round(v, 3) for q, v in x.items() if q != 'his'})
    (HERE.parent / 'data/greatest-matches').mkdir(exist_ok=True)
    (HERE.parent / 'data/greatest-matches/nerve.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    judge() if sys.argv[1] == 'judge' else balls(sys.argv[2])
