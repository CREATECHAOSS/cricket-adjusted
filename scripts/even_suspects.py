"""Why were our odds for the IPL no better than 50-50 in 2021 to 2026? The suspects, one at a time.

    python scripts/heavy.py --need 1.5 scripts/even_suspects.py     # -> data/even/suspects.json

IPL matches after 2020 have been seen, so no suspect is tried on them: only IPL seasons to 2020, and other leagues. Everything here was looked at
freely, many ways at once, so none of it is a finding by itself. Needs .refresh/selection (sel_model.py, sel_data.py) and .refresh/even.
"""
import json
import pickle
import sys

import numpy as np
import pandas as pd

from even_model import ROOT, WORK, K, fit, hope, load, middle, pieces, seasons, title

FACTOR = 1.9                                 # a width of margins, in log-odds of the result: the one figure that fits all the leagues' results best
HOST = dict(IPL='India', BBL='Australia', PSL='Pakistan', CPL='West Indies', NTB='England', SAT='South Africa', BPL='Bangladesh', LPL='Sri Lanka')
r3 = lambda v: [round(float(x), 3) for x in v]


def slope(x, y):
    b = (x * y).sum() / (x * x).sum()
    e = np.sqrt((((y - b * x) * x) ** 2).sum()) / (x * x).sum()
    return r3((b, b - 1.96 * e, b + 1.96 * e))


def share(k, n):
    p, e = k / n, 1.96 * np.sqrt(k / n * (1 - k / n) / n)
    return dict(n=int(n), share=r3((p, p - e, p + e)))


def men(until=2026):
    """Our lead in each match from the men alone, split by who they are: home or overseas, and used to this league or not."""
    import sides
    from every_ball import root
    from sel_data import COMPS, FROM, links
    from sel_model import PAR, Usual, known, shares
    G = sides.Games('LEAGUES', until)
    ids, link = np.load(root() / 'one_cricket' / 'balls.npz')['ids'], links()
    at = {p: i for i, p in enumerate(G.pids)}
    man = np.full(len(G.pids), -1)
    for j, c in enumerate(ids):
        p = link.get('c:' + c, 'c:' + c)
        if p in at:
            man[at[p]] = j
    # a man's country is the one he has played T20Is for
    T, xi = pd.read_parquet(sides.DATA / 'T20_match.parquet'), pd.read_parquet(sides.DATA / 'T20_xi.parquet')
    t = T[T.comp == 'T20I'].set_index('mk')
    x = xi[xi.mk.isin(t.index)]
    side = 'side' if 'side' in x else 'team'
    land = {p: (t.at[m, 't0'] if s == 0 else t.at[m, 't1']) if side == 'side' else s for m, p, s in x[['mk', 'pid', side]].itertuples(index=False)}
    mk = {k: i for i, k in enumerate(G.m.mk)}
    b, w = (pd.read_parquet(sides.DATA / f'T20_{q}.parquet', columns=['mk', 'pid', c]) for q, c in (('bat', 'pos'), ('bowl', 'balls')))
    place = {(mk[m], at[p]): q for m, p, q in b.itertuples(index=False) if m in mk and p in at}
    balls = {(mk[m], at[p]): n for m, p, n in w.itertuples(index=False) if m in mk and p in at}
    U, B = Usual(len(G.pids)), np.array(json.loads((ROOT / 'data/selection/rating.json').read_text())['worth']).reshape(2, 4)
    seen, now, F, date, rows = {}, None, None, G.m.date.astype(str), []
    for i in range(G.M):
        if G.on[i] and G.year[i] >= FROM:
            if date[i][:7] != now:
                now, F = date[i][:7], known(date[i][:7], len(ids))
            comp = G.comps[G.comp[i]]
            out = np.zeros(4)
            for s, sign in ((0, 1), (1, -1)):
                m = np.array(G.men[i][s])
                v = np.zeros(len(m))
                for q, ((pos, E, fresh), z) in enumerate(zip(F, shares(U.place(m), U.balls(m)))):
                    k = pos[man[m]]
                    v += z * (np.where((k >= 0)[:, None], E[k, COMPS.index(comp)], fresh[COMPS.index(comp)]) * PAR @ B[q])
                over = np.array([land.get(G.pids[p], HOST.get(comp)) != HOST.get(comp) for p in m])
                used = np.array([seen.get((comp, p), 0) >= .5 * max(sum(seen.get((c, p), 0) for c in G.comps), 1) for p in m])
                out += sign * np.array([v[over].sum(), v[~over].sum(), v[used].sum(), v[~used].sum()])
            rows.append((G.m.mk.iloc[i], *out))
        for s in (0, 1):
            for p in G.men[i][s]:
                U.add(p, place.get((i, p)), balls.get((i, p), 0))
                if G.on[i]:
                    seen[G.comps[G.comp[i]], p] = seen.get((G.comps[G.comp[i]], p), 0) + 1
    return pd.DataFrame(rows, columns='mk overseas own used other'.split())


def main():
    from sel_test import chances, leads
    a, d = pickle.load(open(ROOT / '.refresh/selection/games_2026.pkl', 'rb'))['LEAGUES'], load()
    mu = leads('LEAGUES', a)[0]
    z = dict(mu=mu, P=chances(a['H'], mu, 2026), mk=a['H'].m.mk.to_numpy().astype(str))
    np.savez(WORK / 'sel.npz', **z)                                   # The Selection Room's odds match by match, for even_ipl.py too
    d = d.merge(pd.DataFrame(dict(mk=z['mk'], mu=z['mu'], p=z['P'][:, 0] / (z['P'][:, 0] + z['P'][:, 2]))), on='mk').merge(men(), on='mk', how='left')
    old, out = (d.comp != 'IPL') | (d.year <= 2020), {}
    P = {k: pieces(v) for k, v in seasons(d).items()}

    # 1. how level, and the best anyone could do
    out['level'], out['titles'], rng, every = {}, {}, np.random.default_rng(7), seasons(d)
    for c in sorted(d.comp.unique()):
        w, h, s = fit([p for k, p in P.items() if k[0] == c])
        m = middle(w)
        i = np.searchsorted(K, m[0])
        home = h[i] / s[i] * FACTOR * d.home[d.comp == c].to_numpy()
        H = [hope(FACTOR * k, home) for k in m]
        out['level'][c] = dict(best_loss=r3(x[0] for x in H), better_side_wins=r3(x[1] for x in H), half_skill=[round(4 / max(FACTOR * k, .02) ** 2) for k in m])
        t = [(k[1], x) for k in every if k[0] == c and (x := title(every[k], w, h, s, rng))]
        out['titles'][c] = dict(n=len(t), best=round(float(np.mean([x['best'] for _, x in t])), 3), by_lot=round(float(np.mean([1 / x['sides'] for _, x in t])), 3), **(dict(seasons={int(y): x for y, x in t}) if c == 'IPL' else {}))
    # 2. are our odds the right size, league by league?
    out['size'] = {}
    for c in sorted(d.comp.unique()):
        g = d[old & (d.comp == c) & (d.year >= 2015) & (d.res != .5) & d.p.notna()]
        if len(g) >= 80:
            x, y = np.log(g.p / (1 - g.p)).to_numpy(), g.res.to_numpy()
            f = np.linspace(-2, 4, 601)
            l = np.array([-np.logaddexp(0, -np.where(y == 1, k, -k) * x).sum() for k in f])
            q = np.exp(l - l.max())
            out['size'][c] = dict(n=len(g), stretch=r3(middle(q / q.sum(), f)))
    # 3. the ground: sides at home, IPL to 2020
    g = d[(d.comp == 'IPL') & (d.year <= 2020) & (d.res != .5)]
    h = g[g.home != 0]
    out['home'] = dict(ipl=share(((h.res == 1) == (h.home > 0)).sum(), len(h)))
    # 4. the toss
    out['toss'] = {c: share((x.toss == x.won).sum(), len(x)) for c, x in d[old & (d.res != .5) & d.toss.notna()].groupby('comp')}
    # 5. changed squads: how much of last season's strength is left
    S, rows = seasons(d[old]), []
    F = d[old].groupby(['comp', 'year', 'a']).fresh_a.mean()
    strength = {}
    for (c, y), s in S.items():
        for i, t in enumerate(s['teams']):
            v = np.r_[s['y'][s['a'] == i], -s['y'][s['b'] == i]]
            strength[c, t, y] = v.mean(), len(v)
    for (c, t, y), (v, n) in strength.items():
        was = max((k for (cc, tt, k) in strength if cc == c and tt == t and k < y), default=None)
        if was and y - was <= 2 and c != 'SMA' and (c, y, t) in F.index and min(n, strength[c, t, was][1]) >= 6:
            rows.append((c, y, F[c, y, t], strength[c, t, was][0], v))
    r = pd.DataFrame(rows, columns='comp year fresh was now'.split())
    cut = r.fresh.median()
    out['carry'] = dict(cut=round(float(cut), 2), few_changes=dict(n=int((r.fresh <= cut).sum()), slope=slope(r.was[r.fresh <= cut], r.now[r.fresh <= cut])),
                        many=dict(n=int((r.fresh > cut).sum()), slope=slope(r.was[r.fresh > cut], r.now[r.fresh > cut])),
                        ipl=dict(n=int((r.comp == 'IPL').sum()), slope=slope(r.was[r.comp == 'IPL'], r.now[r.comp == 'IPL'])))
    # 6. the men: overseas or not, used to the league or not. 1 is right, 0 says nothing
    out['men'] = {}
    for lab, g in (('ipl_to_2020', d[(d.comp == 'IPL') & (d.year.between(2014, 2020))]), ('others', d[(d.comp != 'IPL') & (d.comp != 'SMA') & (d.year >= 2014) & d.comp.isin(HOST)])):
        for a, b in (('overseas', 'own'), ('used', 'other')):
            X, y = g[[a, b, 'home']].to_numpy(float), g.y.to_numpy()
            V = np.linalg.inv(X.T @ X)
            m = V @ X.T @ y
            e = np.sqrt(np.diag(V) * ((y - X @ m) ** 2).mean())
            out['men'].setdefault(lab, dict(n=len(g))).update({q: r3((m[i], m[i] - 1.96 * e[i], m[i] + 1.96 * e[i])) for i, q in enumerate((a, b))})
    # 7. the impact player, which can only be tried in the Syed Mushtaq Ali Trophy (from October 2022)
    out['impact'] = {lab: r3(middle(fit([p for k, p in P.items() if k[0] == 'SMA' and f(k[1])])[0])) for lab, f in (('before', lambda y: y < 2022), ('since', lambda y: y >= 2022))}
    # 8. how often luck alone makes odds like ours look this bad: strengths and results of 419 matches made up, our odds as bold as they were
    g = d[(d.comp == 'IPL') & (d.year > 2020) & (d.res != .5) & d.p.notna()]
    x = np.log(g.p / (1 - g.p)).to_numpy()
    width = np.sqrt(2) * FACTOR * middle(fit([p for k, p in P.items() if k[0] == 'IPL' and k[1] <= 2020])[0])[0]
    out['luck'] = dict(n=len(g), seen=round(float(np.logaddexp(0, -np.where(g.res == 1, x, -x)).mean()), 4), bold=round(float(x.std()), 3), width_to_2020=round(float(width), 3), if_right=0, link={})
    def bad(true):
        won = rng.random((20_000, len(x))) < 1 / (1 + np.exp(-true))
        l = np.logaddexp(0, -np.where(won, x, -x)).mean(1)
        return dict(usual=round(float(l.mean()), 4), as_bad=round(float((l >= out['luck']['seen']).mean()), 3), worse_than_even=round(float((l >= np.log(2)).mean()), 3))
    out['luck']['if_right'] = bad(x)
    for c in (0, .3, .6, 1.):                 # how closely our odds follow the true strengths
        out['luck']['link'][str(c)] = bad(c * width * (x - x.mean()) / x.std() + np.sqrt(1 - c * c) * width * rng.standard_normal((20_000, len(x))))
    (ROOT / 'data/even').mkdir(exist_ok=True)
    (ROOT / 'data/even/suspects.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    for k, v in out.items():
        print(k, json.dumps(v))


if __name__ == '__main__':
    main()
