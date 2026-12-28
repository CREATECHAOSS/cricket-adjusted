"""Data for the Cricket Twins page: data/twins/<format>-<job>.json and page.json.

    python scripts/heavy.py scripts/twins_page.py          # after twins_data.py; about a minute

For every man with enough behind him: his fingerprint, his nearest men in any era (scorecards), his nearest since 2001 (ball by ball too, where
that passed its test), and how far he is from everybody. For today's young: the men most like them at the same age.
A bowler's twin is one of his own kind, pace or spin, where both are known.
"""
import json
import sys

import numpy as np
import pandas as pd

from career_data import load
from every_ball import root
from twins import GROUPS, LEAST, Prints, people
from twins_data import OUT, ROOT

TWINS, YOUNG = 6, 27
SAY = {  # trait: (name, the low end, the high end)
    'quality': ('Runs', 'fewer', 'more'), 'pos': ('Place in the order', 'higher', 'lower'), 'speed': ('Scoring speed', 'slower', 'faster'),
    'fours': ('Runs in boundaries', 'fewer', 'more'), 'sixes': ('Runs in sixes', 'fewer', 'more'), 'start': ('Out before ten', 'less often', 'more often'),
    'notout': ('Not out', 'less often', 'more often'), 'bowled': ('Out bowled', 'less often', 'more often'), 'lbw': ('Out lbw', 'less often', 'more often'),
    'caught': ('Out caught', 'less often', 'more often'), 'bowls': ('His own bowling', 'less', 'more'),
    'strike': ('Wickets', 'fewer', 'more'), 'economy': ('Runs given away', 'fewer', 'more'), 'maidens': ('Maidens', 'fewer', 'more'),
    'load': ('Share of the overs', 'smaller', 'bigger'), 'opens': ('Takes the new ball', 'less often', 'more often'), 'bursts': ('Four at once', 'less often', 'more often'),
    'bats': ('His own batting', 'weaker', 'stronger'),
    'ball rate': ('Runs a ball', 'fewer', 'more'), 'ball dots': ('Dot balls', 'fewer', 'more'), 'ball fours': ('Boundary balls', 'fewer', 'more'),
    'ball twos': ('Twos and threes', 'fewer', 'more'), 'ball early': ('Speed in his first 20 balls', 'slower', 'faster'), 'ball later': ('Speed after 40 balls', 'slower', 'faster'),
    'ball edge': ('Risk in his first 20 balls', 'lower', 'higher'), 'ball settled': ('Risk after 40 balls', 'lower', 'higher'),
    'ball spin': ('Speed against spin', 'slower', 'faster'), 'ball pace': ('Speed against pace', 'slower', 'faster'),
    'ball spinout': ('Risk against spin', 'lower', 'higher'), 'ball paceout': ('Risk against pace', 'lower', 'higher'),
    'ball newrun': ('Runs given with the new ball', 'fewer', 'more'), 'ball late': ('Runs given late on', 'fewer', 'more'), 'ball tail': ('Wickets of set batters', 'fewer', 'more')}


def kind(style):
    s = style.lower()
    if any(k in s for k in ('fast', 'medium', 'pace')):
        return 'pace'
    return 'spin' if any(k in s for k in ('break', 'spin', 'orthodox', 'googly', 'slow', 'chinaman')) else ''


def flat(shape, W):
    """Squared gap between best guesses, as weighted for likeness."""
    z = shape @ W
    d = (z * shape).sum(1)
    return np.maximum(d[:, None] + d[None] - 2 * z @ shape.T, 0)


def totals(fmt, job):
    """id -> the plain figures: matches, runs and average, or wickets and average."""
    m = pd.read_parquet(OUT / f'{fmt}_m.parquet').set_index('key')
    d = pd.read_parquet(OUT / f'{fmt}_{"b" if job == "bat" else "w"}.parquet')
    d['y'] = d.mk.map(m.date).str[:4].astype(int)
    d['out'] = (d.how != 'no') * 1 if job == 'bat' else 0
    a, b = ('runs', 'out') if job == 'bat' else ('wkts', 'conc')
    g = d.groupby('pid').agg(n=('mk', 'nunique'), a=(a, 'sum'), b=(b, 'sum'), first=('y', 'min'), last=('y', 'max'), team=('team', lambda x: x.mode().iloc[0]))
    g['avg'] = (g.a / g.b if job == 'bat' else g.b / g.a).round(1)
    return g


def group(fmt, job, like, c):
    p = Prints(fmt, job).fit()                                      # the traits that repeat, on the discovery men
    keep = p.keep.copy()
    everyone = np.ones(len(p.men), bool)
    p.fit(men=everyone, choose=False)
    p.keep = keep
    on = np.ones(len(p.who), bool)
    ok = np.where(p.enough(on))[0]
    z, V = (x[ok] for x in p.shape(on))
    who = p.men[ok]
    at = {k: i for i, k in enumerate(c.ids)}
    tot, facts = totals(fmt, job), people()
    style = [c.style[at[k]] if k in at else '' for k in who]
    sort = np.array([kind(s) for s in style])
    apart = (sort[:, None] != sort[None]) & (sort[:, None] != '') & (sort[None] != '') if job == 'bowl' else np.zeros((len(ok),) * 2, bool)
    names = [p.traits[k] for k in np.where(p.keep)[0]]
    iu = np.triu_indices(len(ok), 1)
    out = {}
    _, var = p.raw(on)
    left = (var[p.keep][:, ok] / p.sd[p.keep, None] ** 2).T
    seen = left < 1                                                 # more known than guessed: else the page draws an open dot
    has = np.isfinite(left)[:, [n.startswith('ball ') for n in names]].all(1) & (np.bincount(p.who, (p.X[[t.startswith('ball ') for t in p.traits]][0, 1] > 0), len(p.men))[ok] >= 15)
    for layer in ('card', 'ball'):
        if not like[layer]['passed']:
            continue
        D = p.gap((z, V), (z, V), layer == 'card')
        every = np.sort(D[iu] if layer == 'card' else D[np.ix_(has, has)][np.triu_indices(has.sum(), 1)])
        D = np.where(apart, np.inf, D)
        np.fill_diagonal(D, np.inf)
        if layer == 'ball':
            D[~has] = np.inf
            D[:, ~has] = np.inf
        near = np.argsort(D, 1)[:, :TWINS]
        out[layer] = [[[int(j), round(float(1 - np.searchsorted(every, D[i, j]) / len(every)), 4)] for j in near[i] if np.isfinite(D[i, j])] for i in range(len(ok))]
    W = p.weights(True)
    F = flat(z, W) / (2 * np.trace(W @ p.cov))
    np.fill_diagonal(F, np.inf)
    alone = F.min(1)                                                # best guesses only, so being unsure about a man can't make him look unusual
    men = []
    for i, k in enumerate(who):
        t = tot.loc[k]
        name = c.names[at[k]] if k in at else k
        men.append([k, name, t.team, int(t['first']), int(t['last']), facts.get(k, ('', ''))[0] if job == 'bat' else style[i], int(t.n), int(t.a), float(t.avg),
                    [int(round(100 * x)) for x in z[i]], ''.join('1' if s else '0' for s in seen[i]), round(float(alone[i]), 2)])
    much = np.bincount(p.who, p.size, len(p.men))[ok] / np.array([m[6] for m in men])
    often = much >= (100 if fmt == 'test' else 40) if job == 'bowl' else much > 0                  # a man who hardly bowls is not an unusual bowler
    odd = [int(i) for i in np.argsort(-np.where(often, alone, 0))[:10]]
    # today's young, beside everybody at the same age
    born = np.array([c.born[at[k]] if k in at else np.nan for k in p.men])
    dates = np.array([int(d[:4]) + (int(d[5:7]) - .5) / 12 for d in p.date])
    now = dates.max()
    age_then = dates - born[p.who]
    young, share = [], .35
    fresh = np.bincount(p.who, dates > now - 1.5, len(p.men)) > 0
    pick = np.where(fresh & (now - born < YOUNG) & p.enough(on, share))[0]
    full = p.shape(on)
    base = every_card(p, z, V, iu)
    index = {k: i for i, k in enumerate(who)}
    for y in pick:
        age = now - born[y]
        then = age_then <= age
        cand = np.array([j for j in np.where(p.enough(then, share) & np.isfinite(born))[0] if j != y and p.men[j] in index and now - born[j] > YOUNG + 3])
        if len(cand) < 20:
            continue
        s = p.shape(then)
        d = p.gap(tuple(x[[y]] for x in full), tuple(x[cand] for x in s), True)[0]
        if job == 'bowl':
            a = kind(c.style[at[p.men[y]]])
            b = np.array([kind(c.style[at[p.men[j]]]) for j in cand])
            d = np.where((b != a) & (a != '') & (b != ''), np.inf, d)
        o = np.argsort(d)[:3]
        t = tot.loc[p.men[y]]
        n = lambda j, on: int(np.bincount(p.who[on], minlength=len(p.men))[j])
        young.append(dict(name=c.names[at[p.men[y]]], team=t.team, age=int(age), n=int(t.n), a=int(t.a), avg=float(t.avg), man=index.get(p.men[y], -1), size=float(np.bincount(p.who, p.size, len(p.men))[y]),
                          like=[[index[p.men[cand[j]]], round(float(1 - np.searchsorted(base, d[j]) / len(base)), 4), n(cand[j], then)] for j in o]))
    young.sort(key=lambda r: -r['a'])
    return dict(format=fmt, job=job, through=max(p.date.tolist()), traits=[[n, *SAY[n]] for n in names], men=men, twins=out, odd=odd, young=young[:12], pool=len(men), least=LEAST[fmt, job])


def every_card(p, z, V, iu):
    return np.sort(p.gap((z, V), (z, V), True)[iu])


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    like = {r['group']: r for r in json.loads((ROOT / 'data/twins/test_like_final.json').read_text())}
    nxt = json.loads((ROOT / 'data/twins/test_next_final.json').read_text())
    assert root().exists()
    cs = {f: load(f) for f in ('test', 'odi')}
    page = dict(groups={}, next={r['group'].replace(' ', '-'): dict(passed=r['passed'], miss=r['miss'], lead=r['moved_over_model'], style=r['moved_over_state'], forecasts=r['forecasts'], cuts=r['cuts']) for r in nxt})
    for fmt, job in GROUPS:
        r = like[f'{fmt} {job}']
        if not r['card']['passed']:
            continue
        d = group(fmt, job, r, cs[fmt])
        dump = json.dumps(d, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
        (ROOT / 'data' / 'twins' / f'{fmt}-{job}.json').write_text(dump, encoding='utf-8', newline='\n')
        page['groups'][f'{fmt}-{job}'] = dict(men=d['pool'], through=d['through'], **{k: {x: r[k][x] for x in ('men', 'of', 'twin', 'plain', 'anyone', 'finds_himself', 'passed')} for k in ('card', 'ball')})
        M = d['men']
        print(f'{fmt}-{job}', len(M), 'men', len(dump) // 1024, 'KB', d['through'])
        print('  unusual', [(M[i][1], M[i][11]) for i in d['odd']])
        for y in d['young']:
            print('  young', y['name'], y['age'], y['n'], [(M[j][1], s) for j, s, _ in y['like']])
        for i in sorted(range(len(M)), key=lambda i: -M[i][7])[:22]:
            print('  ', M[i][1], '|', [(M[j][1], M[j][3], s) for j, s in d['twins']['card'][i][:4]], '|', [M[j][1] for j, s in d['twins'].get('ball', [[]] * len(M))[i][:3]])
    (ROOT / 'data' / 'twins' / 'page.json').write_text(json.dumps(page, indent=1, allow_nan=False), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
