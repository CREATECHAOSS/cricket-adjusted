"""The Selectors: the rule, written before any match from 2015 on was opened, and its one run.

    python scripts/heavy.py --need 2 scripts/selectors_judge.py          # writes data/selectors/check.json

Everything was chosen on matches up to 31 December 2014. The run below is on matches from 2015 to 2026. "Range" is the middle 95% when the
men are drawn again at random (a man's matches stay together). Nothing below is changed after the run; what fails is reported as failed.

1. THE PROJECTIONS. In each format, for batting and for bowling, the model must forecast a man's next match better than the simple rule (career
   average and last-ten average in that format, mixed as well as earlier years allow). Passes when the range of the improvement in squared error
   is above nought. A craft and format that fails uses the simple rule on the page.
2. DROPPED TOO SOON, KEPT TOO LONG. A drop is a man who had just played missing five Tests, or ten ODIs or T20Is, in a row. He is set beside the
   lowest-projected man picked in his role in the first match he missed. `margin` is how much better the numbers thought him.
   What is measured is each man's next ten matches for the country, counted match by match (a man who fails is dropped again quickly, so
   averaging men instead of matches would make every return look a failure). On the early years a margin was worth only part of itself:
   REAL below. Passes when (a) over all drops a bigger margin goes with a bigger measured gain, range above nought, in at least two formats
   and none clearly below nought, and (b) where the numbers preferred the man left out, he did better than the man kept, range above nought, with the three
   formats put together, each in units of its own match-to-match spread. If (a) passes and (b) fails, the page may say how good men were
   projected to be and may not say the selectors were wrong. Men who never came back leave no result: they are counted, never scored.
3. NEVER GOT THE CHANCE. Only T20 leagues are on file, so only T20. Uncapped men the numbers put above the lowest man picked in their role are
   compared with him the next season wherever both played in the same league. Passes when they did better there, range above nought.
4. WHICH COUNTRY PICKS BEST. Three scores: runs a match left out of the side (margins above nought, at their REAL worth; a country with more men
   on file has more to leave out); order, how often a man picked was projected above a man in his role who was free and left out (a big
   pool gives no edge); and how much picked men beat their projections. A score may rank countries only if it repeats: countries' figures in odd and even years must agree
   (rank correlation, all formats together, better than 95% of shuffles).

Afterwards. The one run is kept in data/selectors/first_run.json. It sent bowling back to the simple rule (part 1), so parts 2 to 4 had to be
run again on the numbers the page shows ("published" there). Making the page then showed that Afghanistan's players, whose internationals
Cricsheet withholds, and associate countries' players were being taken for uncapped Englishmen and Australians. That was mended in
selectors_data.py and everything run again: check.json. No rule, setting or REAL figure was changed.
"""
import json

import numpy as np
import pandas as pd

from selectors_model import CRAFTS, DATA, FMTS, HELD, WORK, everything, forecasts, score
from selectors_picks import against, spells

REAL = dict(TEST=(-1.0, .57), ODI=(-.1, .38), T20I=(-.1, .5))    # measured gain = a + b x margin, from drops before 2015 (T20I had too few: b is set, not measured)


def moments(q):
    """For every dropped man, the sums the gain and its slope are made of, so that a redraw of the men is one addition."""
    out = []
    for y, n in (('back', 'back_n'), ('stead', 'stead_n')):
        v, w, x, up = q[y].fillna(0).to_numpy(), np.where(q[y].notna(), q[n], 0.), q.margin.to_numpy(), q.margin.to_numpy() > 0
        out += [w, w * x, w * x * x, w * v, w * x * v, w * up, w * up * v]
    return pd.DataFrame(np.column_stack(out)).groupby(q.pid.to_numpy()).sum().to_numpy()


def made(m):
    """From those sums (rows of redraws): intercept, slope, and the gain where the numbers preferred the man left out."""
    side = []
    for k in (m[:, :7], m[:, 7:]):
        w, x, xx, y, xy, u, uy = k.T
        b = (w * xy - x * y) / (w * xx - x * x)
        side.append(np.column_stack([(y - b * x) / w, b, uy / u]))
    return side[0] - side[1]


def redraw(m, times=2000, seed=1):
    rng = np.random.default_rng(seed)
    return np.stack([m[rng.integers(0, len(m), len(m))].sum(0) for _ in range(times)])


def span(b):
    return [round(float(v), 3) for v in np.quantile(b, [.025, .975])]


def league(P, perf):
    """Next season in the same league: the man left out less the man picked, a row for each pair and season."""
    L = perf[perf.fmt == 'LEAGUE']
    v = L.assign(v=L.bat.fillna(0) + L.bowl.fillna(0), Y=L.date.str[:4].astype(int)).groupby(['pid', 'comp', 'Y']).v.agg(['sum', 'size']).reset_index()
    m = against(P[P.fmt == 'T20I'])
    m['Y'] = m.date.str[:4].astype(int) + 1
    m = m.groupby(['Y', 'pid', 'pid_out']).agg(margin=('margin', 'mean'), capped=('capped_out', 'last')).reset_index()
    j = m.merge(v, on=['Y', 'pid']).merge(v.rename(columns=dict(pid='pid_out', sum='sum_out', size='size_out')), on=['Y', 'pid_out', 'comp'])
    j['d'], j['w'] = j['sum_out'] / j['size_out'] - j['sum'] / j['size'], 1 / (1 / j['size'] + 1 / j['size_out'])
    return j


def countries(P):
    """Each country's three scores, by year and format."""
    m = against(P)
    m['lost'] = [max(REAL[f][0] + REAL[f][1] * d, 0) for f, d in zip(m.fmt, m.margin)]
    q = P[P.picked]
    games = q.groupby(['fmt', 'team', 'date', 'opp']).agg(beat=('did', 'sum'), was=('worth', 'sum')).reset_index()
    games['beat'] -= games.was
    games = games.merge(m.groupby(['fmt', 'team', 'date', 'opp']).lost.sum().reset_index(), how='left').fillna({'lost': 0})
    f = P[P.picked | (P.since <= 60) & (P.until <= 60)]
    k = ['fmt', 'team', 'date', 'opp']
    f = f.assign(r=f.groupby(k + ['role']).worth.rank(), one=f.picked.astype(int))
    f['rp'] = f.r * f.one
    a = f.groupby(k + ['role']).agg(rp=('rp', 'sum'), p=('one', 'sum'), n=('one', 'size')).reset_index()
    a['won'], a['pairs'] = a.rp - a.p * (a.p + 1) / 2, a.p * (a.n - a.p)
    a = a.groupby(k)[['won', 'pairs']].sum().query('pairs > 0')
    games = games.merge((a.won / a.pairs).rename('order').reset_index(), how='left')
    games['year'] = games.date.str[:4].astype(int)
    return games


def repeats(games, col, times=2000, seed=1):
    """Do countries' odd and even years agree? Mean rank correlation over the formats, and how often shuffled countries do as well."""
    rng, pairs = np.random.default_rng(seed), []
    for f, g in games.groupby('fmt'):
        n = g.groupby('team').size()
        g = g[g.team.isin(n[n >= 30].index)]
        t = g.groupby(['team', g.year % 2])[col].mean().unstack().dropna().rank()
        pairs.append((t[0].to_numpy(), t[1].to_numpy()))
    r = lambda ps: np.mean([np.corrcoef(a, b)[0, 1] for a, b in ps])
    real = r(pairs)
    return dict(r=round(float(real), 2), chance=round(float(np.mean([r([(a, rng.permutation(b)) for a, b in pairs]) >= real for _ in range(times)])), 3))


def main():
    perf, people, usage, st = everything()
    out = dict(projections={}, drops={})
    for f in FMTS:
        for c in CRAFTS:
            r = score(forecasts(f, c, perf, st[c], people, usage, HELD, 2026))
            out['projections'][f'{f} {c}'] = dict(r, passed=r['low'] > 0)
            print(f, c, r, flush=True)
    P = pd.read_parquet(WORK / 'pool.parquet')
    P = P[P.worth.notna()]
    s = spells(P)
    s = s[(s.date >= str(HELD)) & s.margin.notna()]
    z, w = [], []
    for f in FMTS:
        q = s[s.fmt == f]
        m = moments(q)
        point, b = made(m.sum(0)[None])[0], made(redraw(m))
        g = b[:, 2]
        sd = P[(P.fmt == f) & P.picked].did.std()
        z.append(g / sd)
        w.append((sd / g.std()) ** 2)
        a = q[q.back.notna() & (q.margin > 0)]
        out['drops'][f] = d = dict(drops=len(q), returned=int(q.next.notna().sum()), preferred=int((q.margin > 0).sum()), preferred_returned=len(a), slope=round(float(point[1]), 2), slope_range=span(b[:, 1]), start=round(float(point[0]), 2),
                                   gain=round(float(point[2]), 2), gain_range=span(g), claimed=round(float(q[q.margin > 0].margin.mean()), 2), spread=round(float(sd), 1))
        print(f, d, flush=True)
    w = np.array(w) / sum(w)
    point = sum(k * out['drops'][f]['gain'] / out['drops'][f]['spread'] for k, f in zip(w, FMTS))
    pooled = span(sum(k * x for k, x in zip(w, z)))
    up = [out['drops'][f]['slope_range'] for f in FMTS]
    out['together'] = dict(gain=round(float(point), 3), range=pooled, a=sum(u[0] > 0 for u in up) >= 2 and all(u[1] > 0 for u in up), b=pooled[0] > 0)
    j = league(P[P.date >= str(HELD)], perf)
    out['league'] = {}
    for name, q in (('never capped', j[~j.capped.astype(bool)]), ('left out', j[j.capped.astype(bool)])):
        q = q[q.margin > 0]
        men = pd.DataFrame(dict(a=q.d * q.w, b=q.w)).groupby(q.pid_out).sum().to_numpy()
        draws = redraw(men)
        out['league'][name] = dict(pairs=len(q), men=int(q.pid_out.nunique()), margin=round(float(q.margin.mean()), 2), gain=round(float(men[:, 0].sum() / men[:, 1].sum()), 2), range=span(draws[:, 0] / draws[:, 1]))
    out['league']['passed'] = out['league']['never capped']['range'][0] > 0
    g = countries(P[P.date >= str(HELD)])
    out['countries'] = {k: repeats(g, k) for k in ('lost', 'order', 'beat')}
    for k in ('together', 'league', 'countries'):
        print(k, out[k])
    DATA.mkdir(parents=True, exist_ok=True)
    (DATA / 'check.json').write_text(json.dumps(out, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()
