"""Every T20 match with both elevens turned into runs, using only what was known on the first of that month (sel_model.py has the figures).

    python scripts/heavy.py --need 1.5 scripts/sel_data.py 2020        # matches up to that year -> .refresh/selection/games_2020.pkl

For each side three elevens are worked out: today's, and the one it named in its match before, with today's figures for both.
"""
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sel_model import WORK, Usual, eleven_runs, known  # noqa: E402

COMPS = 'T20I IPL BBL PSL CPL NTB SMA SAT ILT MLC BPL LPL'.split()
FROM = 2012


def links():
    W = WORK.parent / 'wins'
    return {**json.load(open(W / 'link_ODI.json')), **json.load(open(W / 'link_TEST.json'))}


def build(name, until):
    import sides
    from every_ball import root
    from cricsheet_io import FULL_MEMBERS
    G = sides.Games(name, until)
    if name == 'T20I':
        G.on = G.on & G.m.t0.isin(FULL_MEMBERS).to_numpy() & G.m.t1.isin(FULL_MEMBERS).to_numpy()
    ids, link = np.load(root() / 'one_cricket' / 'balls.npz')['ids'], links()
    at = {p: i for i, p in enumerate(G.pids)}
    man = np.full(len(G.pids), -1)
    for j, c in enumerate(ids):
        p = link.get('c:' + c, 'c:' + c)
        if p in at:
            man[at[p]] = j
    mk = {k: i for i, k in enumerate(G.m.mk)}
    b = pd.read_parquet(sides.DATA / 'T20_bat.parquet', columns=['mk', 'pid', 'pos'])
    w = pd.read_parquet(sides.DATA / 'T20_bowl.parquet', columns=['mk', 'pid', 'balls'])
    place = {(mk[m], at[p]): q for m, p, q in b.itertuples(index=False) if m in mk and p in at}
    balls = {(mk[m], at[p]): n for m, p, n in w.itertuples(index=False) if m in mk and p in at}
    U = Usual(len(G.pids))
    X, new, swapped = np.full((G.M, 2, 2, 2, 4), np.nan), np.zeros((G.M, 2)), np.full((G.M, 2), -1)
    last, now, F = {}, None, None
    date = G.m.date.astype(str)
    for i in range(G.M):
        sides_ = G.men[i]
        if G.on[i]:
            if G.year[i] >= FROM:
                if date[i][:7] != now:
                    now, F = date[i][:7], known(date[i][:7], len(ids))
                c = COMPS.index(G.comps[G.comp[i]])
            for s, t in enumerate((G.a[i], G.b[i])):
                men, was = sides_[s], last.get(t)
                if G.year[i] >= FROM:
                    X[i, s, 0], new[i, s] = eleven_runs(men, man, U, F, c)
                    if was is not None and G.day[i] - was[1] <= 60:                    # the same tournament or tour
                        X[i, s, 1] = eleven_runs(was[0], man, U, F, c)[0]
                        swapped[i, s] = len(set(men) - set(was[0]))
                last[t] = men, G.day[i]
        for s in (0, 1):
            for p in sides_[s]:
                U.add(p, place.get((i, p)), balls.get((i, p), 0))
    lev = sides.eleven(G, *sides.SET[name]['elevens'])[G.on]
    return dict(X=X[G.on], new=new[G.on], swapped=swapped[G.on], lev=lev, H=G.only())


if __name__ == '__main__':
    y = int(sys.argv[1])
    out = {n: build(n, y) for n in ('LEAGUES', 'T20I')}
    pickle.dump(out, open(WORK / f'games_{y}.pkl', 'wb'))
    print({n: len(v['lev']) for n, v in out.items()})
