"""Career Stories, the third rule: how sure can we be that a man really was better, or worse, in some years than in the rest of his career?

    python scripts/heavy.py scripts/story_form.py          # tests it, by hand; writes data/stories/form.json (settings and results)

Why a third. The first two (story_rule.py, story_test.py) asked whether a career holds any sudden change. Both invent few chapters, 1 man in 20; but
so few careers hold a jump big enough to see that luck would explain about half of all the chapters they name, wherever the line is drawn.
This one learns from every man how far form truly moves, and how fast, and weighs each man's figures against that.

The model. A man's runs better than the average man in a match = his usual in that format + his form at the time + something shared by a tour + luck.
Form is in units of one match's spread, crosses formats, and drifts: how far (far), over how many years (years) and how big a tour's share is (tour)
are fitted on half of the men, for batting and for bowling. A claim is "he was better from A to B than in the rest of his career", and its chance
of being true comes from the model. Of all stretches of at least LEAST matches and at most MOST of his career, his peak is the one with the best
chance of being better, his low the one with the best chance of being worse. Either is named only if the chance is at least SURE.

The bars, written before any result:
A. Form is real: on the half of the men the settings never saw, with a third of each man's tours hidden, the model must forecast the hidden tours better
   than the same model with no drift in it (his flat career average), by more than luck (95% range of the gain above 0). For batting and bowling apart.
B. Made-up careers with NO change, 2,000 men: at most 1 man in 20 is given a peak or a low (low end of the 95% range at or under .05).
C. Made-up careers that drift as the model says real ones do: at least 9 in 10 of the peaks and lows named must be true ones, the man's made-up form
   being really better (worse) in that stretch than outside it. How many are found is reported.
SURE is the lowest of .95, .975, .99, .995 that passes B and C on one set of made-up careers; it is then judged on a second set.
If A fails for a job, or B or C on the second set, no peak or low is named for it: stories keep to the scorecards.
"""
import json
from collections import defaultdict

import numpy as np

import story_rule as R

LEAST, MOST = 12, .6
GRID = [(far, years, tour) for far in (0., .1, .15, .2, .25, .3, .4, .5) for years in (1., 2., 4., 8., 16.) for tour in (0., .15, .3, .45) if far or years == 1.]
WIDE = 9.                                                # what he usually is in a format may be anything: a wide guess
PATH = R.ROOT / 'data/stories/form.json'


def bins(rows, unit):
    """His matches tour by tour (an IPL season is one): when, format, matches, mean score in units of the format's spread; and one match's spread for him."""
    x, t, k = R.arrays(rows)
    days = np.array([R.day(r['date']).toordinal() for _, r in rows]) / 365.25
    ipl = k == list(R.FILES).index('IPL')
    t = np.where(ipl, 10 ** 6 + days.astype(int), t)
    z = x / np.array([unit[int(f)] for f in k])
    _, at = np.unique(t, return_inverse=True)
    n = np.bincount(at)
    when, kind = np.bincount(at, days) / n, np.array([k[at == i][0] for i in range(len(n))])
    left = sum(((z[k == f] - z[k == f].mean()) ** 2).sum() for f in np.unique(k))
    o = np.lexsort((kind, when))
    return dict(when=when[o], kind=kind[o], n=n[o], y=(np.bincount(at, z) / n)[o], var=(left + 20) / (len(z) - len(np.unique(k)) + 20), last=[max(rows[i][1]['date'] for i in np.flatnonzero(at == b)) for b in o],
                first=[min(rows[i][1]['date'] for i in np.flatnonzero(at == b)) for b in o])


def spreads(b, far, years, tour, y=None):
    """(form's covariance, everything's covariance) at his tours"""
    form = far ** 2 * np.exp(-np.abs(b['when'][:, None] - b['when'][None]) / years) * b['var']
    same = WIDE * (b['kind'][:, None] == b['kind'][None])
    return form, form + same + np.diag(b['var'] * (1 / b['n'] + tour ** 2))


def fit(b, how):
    """log likelihood"""
    _, V = spreads(b, *how)
    L = np.linalg.cholesky(V)
    a = np.linalg.solve(L, b['y'])
    return -.5 * a @ a - np.log(np.diag(L)).sum()


def claims(b, how):
    """[(chance he was better there than in the rest, first tour, last tour + 1, size)], for his peak, and the same for his low (the chance of worse)"""
    form, V = spreads(b, *how)
    A = np.linalg.solve(V, form).T
    m, C = A @ b['y'], form - A @ form
    n, N = b['n'], b['n'].sum()
    cn, cm = np.r_[0, np.cumsum(n)], np.r_[0, np.cumsum(n * m)]
    S = np.zeros((len(n) + 1,) * 2)
    S[1:, 1:] = np.cumsum(np.cumsum(C * n[:, None] * n[None], 0), 1)
    i, j = np.triu_indices(len(n) + 1, 1)
    size = cn[j] - cn[i]
    ok = (size >= LEAST) & (size <= MOST * N) & (N - size >= LEAST)
    i, j, size = i[ok], j[ok], size[ok]
    if not len(i):
        return []
    inside, all_ = cm[j] - cm[i], cm[-1]
    both = S[j, j] - S[i, j] - S[j, i] + S[i, i]
    cross = S[j, -1] - S[i, -1]
    p, q = 1 / size + 1 / (N - size), 1 / (N - size)        # mean inside less mean outside = p * inside - q * all
    gap = p * inside - q * all_
    sd = np.sqrt(np.maximum(p * p * both - 2 * p * q * cross + q * q * S[-1, -1], 1e-12))
    z, out = gap / sd, []
    for s in (1, -1):
        k = int((s * z).argmax())
        out.append((float(chance(s * z[k])), int(i[k]), int(j[k]), float(gap[k])))
    return out


def chance(z):
    from math import erf, sqrt
    return .5 * (1 + erf(z / sqrt(2)))


def wilson(k, n):
    if not n:
        return [0., 1.]
    p, z = k / n, 1.96
    m, h = p + z * z / 2 / n, z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return [round(float((m - h) / (1 + z * z / n)), 4), round(float((m + h) / (1 + z * z / n)), 4)]


def everybody():
    """({job: {id: his tours}}, {job: {format: one match's spread}}, {job: {id: match rows}})"""
    import player_links
    men, _ = player_links.people()
    jobs, _, _ = R.everyone(men)
    rows = {job: {p: v[job] for p, v in sorted(jobs.items()) if len(v.get(job, ())) >= R.ENOUGH} for job in ('bat', 'bowl')}
    unit = {}
    for job, those in rows.items():
        s = defaultdict(list)
        for l in those.values():
            x, _, k = R.arrays(l)
            for f in np.unique(k):
                s[int(f)].append(x[k == f] - x[k == f].mean())
        unit[job] = {f: float(np.concatenate(v).std()) for f, v in s.items()}
    return {job: {p: bins(l, unit[job]) for p, l in those.items()} for job, those in rows.items()}, unit, rows


def main():
    B, unit, rows = everybody()
    rng, out = np.random.default_rng(20261231), dict(least=LEAST, most=MOST, unit={j: {list(R.FILES)[f]: round(v, 2) for f, v in u.items()} for j, u in unit.items()})
    for job, those in B.items():
        ids = sorted(those)
        rng.shuffle(ids)
        half = [those[p] for p in ids[::2]]
        score = {g: sum(fit(b, g) for b in half) for g in GRID}
        best, flat = max(GRID, key=score.get), max((g for g in GRID if not g[0]), key=score.get)
        gain = []
        for p in ids[1::2]:
            b = those[p]
            hide = np.zeros(len(b['n']), bool); hide[rng.permutation(len(hide))[:len(hide) // 3]] = True
            hide &= np.isin(b['kind'], b['kind'][~hide])
            if not hide.any():
                continue
            miss = []
            for g in (flat, best):
                _, V = spreads(b, *g)
                seen = ~hide
                miss.append(float((b['n'][hide] * (b['y'][hide] - V[np.ix_(hide, seen)] @ np.linalg.solve(V[np.ix_(seen, seen)], b['y'][seen])) ** 2).sum()))
            gain.append((miss[0] - miss[1], miss[0]))
        gain = np.array(gain)
        boot = [gain[rng.integers(len(gain), size=len(gain))].sum(0) for _ in range(2000)]
        r = np.percentile([a / b for a, b in boot], [2.5, 97.5])
        out[job] = dict(men=len(ids), how=best, flat=flat, better=round(score[best] - score[flat], 1), gain=round(float(gain[:, 0].sum() / gain[:, 1].sum()), 5), range=[round(float(v), 5) for v in r], ok=bool(r[0] > 0))
        print(job, out[job], flush=True)

    noise = {}
    for job, those in rows.items():
        s = defaultdict(list)
        for l in those.values():
            x, _, k = R.arrays(l)
            for f in np.unique(k):
                s[int(f)].append((x[k == f] - x[k == f].mean()) / unit[job][int(f)])
        noise[job] = {f: np.concatenate(v) for f, v in s.items()}

    def made(job, b, how):
        """The same tours, with luck drawn from real matches and form that drifts as `how` says: (his tours, his form)"""
        far, years, tour = how
        sd = np.sqrt(b['var'])
        g = np.zeros(len(b['n']))
        if far:
            g = np.linalg.cholesky(spreads(b, far, years, 0)[0] + 1e-9 * np.eye(len(g))) @ rng.normal(size=len(g))
        y = [rng.choice(noise[job][int(k)], int(n)).mean() * sd for k, n in zip(b['kind'], b['n'])]
        return dict(b, y=np.array(y) + g + rng.normal(0, tour * sd, len(g))), g

    both = defaultdict(list)
    for job, those in B.items():
        for p in those:
            both[p].append(job)
    men = sorted(both)

    def judge(kind):
        """[(man, chance, true?)] for every peak and low of 2,000 made-up men"""
        got = []
        for m, p in enumerate(rng.choice(men, 2000)):
            for job in both[p]:
                how = tuple(out[job]['how'])
                b, g = made(job, B[job][p], (0, 1, how[2]) if kind == 'flat' else how)
                for s, (c, i, j, _) in zip((1, -1), claims(b, how)):
                    n, inn = b['n'], np.zeros(len(g), bool)
                    inn[i:j] = True
                    got.append((m, c, s * (np.average(g[inn], weights=n[inn]) - np.average(g[~inn], weights=n[~inn])) > 0))
        return got

    def verdict(flat, drift, sure):
        wrong = len({m for m, c, _ in flat if c >= sure})
        named = [t for _, c, t in drift if c >= sure]
        true = int(sum(named))
        return dict(sure=sure, flat=[wrong, 2000, *wilson(wrong, 2000)], true=[true, len(named), *wilson(true, len(named))], found=round(len({m for m, c, t in drift if c >= sure and t}) / 2000, 4),
                    ok=bool(wilson(wrong, 2000)[0] <= .05 and named and true / len(named) >= .9))
    first = judge('flat'), judge('drift')
    out['choosing'] = [verdict(*first, s) for s in (.95, .975, .99, .995)]
    for v in out['choosing']: print(v)
    sure = next((v['sure'] for v in out['choosing'] if v['ok']), .995)
    out['judged'] = verdict(judge('flat'), judge('drift'), sure)
    print('judged', out['judged'])
    named = sum(any(c >= sure for job in both[p] for c, *_ in claims(B[job][p], tuple(out[job]['how']))) for p in men)
    out['real'] = [named, len(men)]
    print('real men with a peak or a low named', out['real'])
    PATH.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
