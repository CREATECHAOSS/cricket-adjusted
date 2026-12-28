"""The Gloves: does what a wicketkeeper has done behind the stumps say what he will do next?

    python scripts/heavy.py scripts/gloves_model.py practice      # 2010 to 2017: chooses the settings, writes data/gloves/settings.json
    python scripts/heavy.py scripts/gloves_model.py final         # 2018 to 2026, looked at once: writes data/gloves/check.json

THE RULE, written on 28 December 2026 before any keeper's figure was worked out or any result seen.

Three skills, each in Tests, ODIs and T20s (T20Is between full members and 11 leagues), so nine trials, each on its own:
  catches     catches by the keeper
  stumpings   stumpings by the keeper
  byes        runs in byes
What is forecast is how many come in each match, given the balls bowled and who bowled them to whom. Chances he missed are not in the data. So a
keeper with few catches may have dropped some or been given few, and that is why the bowlers are in the model.

Model. The count for one bowler, one batter and one stage of an innings is Poisson, with a rate per ball that depends on: the stage, which innings,
pace or spin, the year, the competition, the bowler, the batter, the ground and the keeper. The last four are each pulled towards the average, as
far as the settings say. Only matches where we are at least 80% sure who kept (gloves_who.py, which never looks at the match itself).

Forecast. Each year from the years before it only. Men with 10 or more earlier matches as keeper in that format have a figure, and only their
matches are marked. The rivals:
  equal   the same model with every keeper the same
  side    the same model with a figure for the side in the field instead of the man, in case it is the team's doing and not his
Every model's level is set right for the year being forecast, so only the differences between men are on trial.

A skill passes in a format if, on 2018 to 2026, the average gain in log likelihood per match over "equal" is above zero at the low end of a 90%
range (keepers resampled whole, 2,000 times), and that is true twice:
  1. in all his later matches;
  2. counting only bowlers he had never kept to before, so that it isn't the bowlers' figure wearing his name;
and 3. its gain over "side" is above zero in all his later matches.
Practice years choose the four pulls and nothing else. If a trial fails, it is written up and no keeper's figure for it is shown.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.sparse import csr_matrix, hstack

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from bowler_styles import load_styles  # noqa: E402

WORK, DEST = HERE.parent / '.refresh' / 'gloves', HERE.parent / 'data' / 'gloves'
FORMATS, SKILLS = ('TEST', 'ODI', 'T20'), ('catches', 'stumpings', 'byes')
PRACTICE, FINAL, LEAST = range(2010, 2018), range(2018, 2027), 10
PULLS = dict(bowl=(.1, .2, .4, .7), bat=(.1, .2, .4), venue=(.1, .2, .4), keeper=(.02, .05, .1, .15, .2, .3, .5), side=(.02, .05, .1, .15, .2, .3, .5))


def table(fmt):
    """One row for each bowler, batter and stage, with the keeper and what he did."""
    C = pd.read_parquet(WORK / f'{fmt}_cell.parquet')
    K = pd.read_parquet(WORK / 'kept.parquet', columns=['mk', 'side', 'pid']).rename(columns=dict(pid='keeper'))
    C = C.merge(K, on=['mk', 'side'])
    O = pd.read_parquet(WORK / f'{fmt}_out.parquet')
    O = O[~O['sub']].merge(K, on=['mk', 'side'])
    O = O[O.by == O.keeper]
    key = ['mk', 'inn', 'bowl', 'bat', 'phase']
    n = O.groupby([*key, 'kind']).size().unstack(fill_value=0).reindex(columns=['caught', 'stumped'], fill_value=0).rename(columns=dict(caught='catches', stumped='stumpings'))
    C = C.merge(n.reset_index(), on=key, how='left').fillna(dict(catches=0, stumpings=0))
    C['year'] = C.date.str[:4].astype(int)
    style = load_styles()
    C['kind'] = C.bowl.map(style).map(lambda s: s if s in ('Pace', 'Spin') else 'Unknown')
    C['side'] = C.comp + '|' + C.side
    return C.sort_values(['date', 'mk', 'inn'], kind='stable').reset_index(drop=True)


def design(C, by, pulls):
    """Sparse columns and the pull on each: loose for the fixed parts, 1/sd^2 for men, grounds and sides."""
    blocks, prior, codes = [np.ones(len(C))[:, None]], [1e-6], {}
    t = (C.year.to_numpy() - 2012) / 10
    blocks += [t[:, None], (t * t)[:, None]]
    prior += [.1, 1.]
    for f, sd in [('phase', 3), ('inn', 1), ('kind', 3), ('comp', 1), *((k, pulls[k]) for k in by)]:
        code, names = pd.factorize(C[f])
        blocks.append(csr_matrix((np.ones(len(C)), (np.arange(len(C)), code)), shape=(len(C), len(names))))
        codes[f] = (len(prior), names)
        prior += [1 / sd ** 2] * len(names)
    return hstack([csr_matrix(b) for b in blocks], format='csr'), np.array(prior), codes


def fit(X, prior, y, balls, train, start=None):
    A, yy, off = X[train], y[train], np.log(balls[train])
    AT = A.T.tocsr()

    def loss(b):
        mu = np.exp(np.minimum(A @ b + off, 20))
        return mu.sum() - yy @ (A @ b) + (prior * b * b).sum() / 2, AT @ (mu - yy) + prior * b
    b0 = np.zeros(X.shape[1]) if start is None else start
    if start is None:
        b0[0] = np.log(max(yy.sum(), 1) / balls[train].sum())
    return minimize(loss, b0, jac=True, method='L-BFGS-B', options=dict(maxiter=300, maxfun=400, ftol=1e-10)).x


def forecast(C, skill, by, pulls, years):
    """The expected count of every row in these years, each from the years before, at the right level for the year."""
    X, prior, _ = design(C, by, pulls)
    y, balls, year, out, b = C[skill].to_numpy(float), C.balls.to_numpy(float), C.year.to_numpy(), np.full(len(C), np.nan), None
    for q in years:
        now = year == q
        if now.any():
            b = fit(X, prior, y, balls, year < q, b)
            mu = balls[now] * np.exp(X[now] @ b)
            for c in np.unique(C.comp[now]):                                          # the level is given, not forecast: one for each competition and year
                i = (C.comp[now] == c).to_numpy()
                mu[i] *= max(y[now][i].sum(), .5) / mu[i].sum()
            out[now] = mu
    return out


def gain(y, mu, rival):
    return y * np.log(mu / rival) - mu + rival


def marked(C, years):
    """Rows that count: the keeper has a figure, from LEAST or more matches before the year. And whether the bowler was new to him."""
    m = C.drop_duplicates(['mk', 'keeper'])[['keeper', 'year']]
    n = m.groupby(['keeper', 'year']).size().unstack(fill_value=0).reindex(columns=range(2000, 2028), fill_value=0)
    before = n.cumsum(axis=1).shift(1, axis=1, fill_value=0).stack()
    had = before.reindex(pd.MultiIndex.from_arrays([C.keeper, C.year])).to_numpy()
    first = C.groupby(['keeper', 'bowl']).year.transform('min').to_numpy()
    return (had >= LEAST) & np.isin(C.year, list(years)), first == C.year.to_numpy()


def span(C, on, g, seed=1):
    """Gain per match with its 90% range, keepers resampled whole."""
    d = pd.DataFrame(dict(k=C.keeper[on], mk=C.mk[on], g=g[on])).groupby('k').agg(g=('g', 'sum'), n=('mk', 'nunique'))
    s, n = d.g.to_numpy(), d.n.to_numpy()
    j = np.random.default_rng(seed).integers(0, len(d), (2000, len(d)))
    return [round(float(v), 5) for v in (s.sum() / n.sum(), *np.quantile(s[j].sum(1) / n[j].sum(1), (.05, .95)))], int(len(d)), int(n.sum())


MEN = ['bowl', 'bat', 'venue']


def practice():
    out = {}
    for f in FORMATS:
        C = table(f)
        on, _ = marked(C, PRACTICE)
        for s in SKILLS:
            y = C[s].to_numpy(float)
            score = lambda mu: float((y[on] * np.log(mu[on]) - mu[on]).sum())
            pulls = dict(bowl=.4, bat=.2, venue=.2)
            for k in MEN:                                                             # one pull at a time, with every keeper equal
                pulls[k] = max(PULLS[k], key=lambda v: score(forecast(C, s, MEN, {**pulls, k: v}, PRACTICE)))
            for k in ('keeper', 'side'):
                pulls[k] = max(PULLS[k], key=lambda v: score(forecast(C, s, MEN + [k], {**pulls, k: v}, PRACTICE)))
            out[f'{f} {s}'] = pulls
            print(f, s, pulls, judge(C, s, pulls, PRACTICE), flush=True)
    DEST.mkdir(exist_ok=True)
    (DEST / 'settings.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')


def judge(C, s, pulls, years):
    y, (on, new) = C[s].to_numpy(float), marked(C, years)
    equal, side, man = (forecast(C, s, MEN + k, pulls, years) for k in ([], ['side'], ['keeper']))
    with np.errstate(invalid='ignore', divide='ignore'):
        a, b = gain(y, man, equal), gain(y, man, side)
    r = {}
    r['later'], r['keepers'], r['matches'] = span(C, on, a)
    r['new'], _, r['new_matches'] = span(C, on & new, a)
    r['side'], _, _ = span(C, on, b)
    r['count'] = int(y[on].sum())
    z = np.log(man[on] / equal[on])
    r['stretch'] = round(float(max(np.linspace(-1, 3, 81), key=lambda k: (y[on] * k * z - equal[on] * np.exp(k * z)).sum())), 2)      # 1: gaps between men as wide as they turned out
    r['spread'] = round(float(np.sqrt(np.average(z ** 2, weights=equal[on]))), 4)
    r['passed'] = r['later'][1] > 0 and r['new'][1] > 0 and r['side'][0] > 0
    return r


def final():
    pulls = json.loads((DEST / 'settings.json').read_text(encoding='utf-8'))
    out = {}
    for f in FORMATS:
        C = table(f)
        for s in SKILLS:
            out[f'{f} {s}'] = judge(C, s, pulls[f'{f} {s}'], FINAL)
            print(f, s, out[f'{f} {s}'], flush=True)
    (DEST / 'check.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    dict(practice=practice, final=final)[sys.argv[1]]()
