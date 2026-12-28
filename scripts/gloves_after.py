"""The Gloves, after the look: how big a gap the test could have found, whether any man stands out, and what keepers have done with the bat.

    python scripts/heavy.py scripts/gloves_after.py power     # made-up keepers whose gaps are known, put through the same test
    python scripts/heavy.py scripts/gloves_after.py men       # the skills that passed: every man's figure with its range
    python scripts/heavy.py scripts/gloves_after.py bat       # keepers' batting by decade, from every scorecard (needs wins_data.py's .refresh/wins/link_*.json)

Nothing here changes a verdict. All of it goes in data/gloves/after.json.
"""
import json
import sys

import numpy as np
import pandas as pd

import gloves_model as G
import packed

FILE, DATA = G.DEST / 'after.json', G.HERE.parent / 'data'
TRY = dict(catches=(0, .1, .2), stumpings=(.2, .4), byes=(.2, .4))                    # 0: how often luck alone passes


def keep(**new):
    d = json.loads(FILE.read_text(encoding='utf-8')) if FILE.exists() else {}
    FILE.write_text(json.dumps({**d, **new}, indent=1, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')


def power(goes=10):
    """[gap, share that passed, how many made-up worlds]: the share of made-up worlds where the test passes its first two parts, when keepers really differ by this much (a standard deviation)."""
    pulls, out, r = json.loads((G.DEST / 'settings.json').read_text()), {}, np.random.default_rng(0)
    for f in G.FORMATS:
        C = G.table(f)
        on, new = G.marked(C, G.FINAL)
        men, names = pd.factorize(C.keeper)
        for s in G.SKILLS:
            p, real = pulls[f'{f} {s}'], C[s].to_numpy(float)
            X, prior, _ = G.design(C, G.MEN, p)
            balls = C.balls.to_numpy(float)
            mu = balls * np.exp(X @ G.fit(X, prior, real, balls, np.ones(len(C), bool)))
            size = real[real > 0] if s == 'byes' else np.ones(1)                      # byes come in lumps
            for sd in TRY[s]:
                ok = []
                for _ in range(goes if f != 'T20' else 5):
                    many = r.poisson(mu * np.exp(r.normal(0, sd, len(names))[men] - sd * sd / 2) / size.mean())
                    y = np.zeros(len(C))
                    np.add.at(y, np.repeat(np.arange(len(C)), many), r.choice(size, many.sum()))
                    D = C.assign(**{s: y})
                    use = {**p, 'keeper': p['keeper'] if not sd else min(G.PULLS['keeper'], key=lambda v: abs(v - sd))}
                    g = G.gain(y, G.forecast(D, s, G.MEN + ['keeper'], use, G.FINAL), G.forecast(D, s, G.MEN, use, G.FINAL))
                    ok.append(G.span(D, on, g)[0][1] > 0 and G.span(D, on & new, g)[0][1] > 0)
                out.setdefault(f'{f} {s}', []).append([sd, round(float(np.mean(ok)), 2), len(ok)])
            print(f, s, out[f'{f} {s}'], flush=True)
            keep(power=out)


def men():
    pulls, check, out = (json.loads((G.DEST / f'{k}.json').read_text()) for k in ('settings', 'check')), None, {}
    pulls, check = pulls
    for k in [k for k, v in check.items() if v['passed']]:
        f, s = k.split()
        C = G.table(f)
        X, prior, codes = G.design(C, G.MEN + ['keeper'], pulls[k])
        balls, y = C.balls.to_numpy(float), C[s].to_numpy(float)
        b = G.fit(X, prior, y, balls, np.ones(len(C), bool))
        at, who = codes['keeper']
        mu = balls * np.exp(X @ b)
        got = C.assign(mu=mu, y=y).groupby('keeper').agg(mu=('mu', 'sum'), y=('y', 'sum'), n=('mk', 'nunique')).reindex(who)
        sd = 1 / np.sqrt(got.mu.to_numpy() + prior[at])                               # the least it can be: the bowlers are taken as known
        v = pd.DataFrame(dict(pid=who, n=got.n.to_numpy(), took=got.y.to_numpy(), up=b[at:at + len(who)], sd=sd))
        v = v[v.n >= G.LEAST]
        out[k] = dict(men=len(v), clear=int((abs(v.up) > 1.645 * v.sd).sum()), most=[round(float(100 * v.up.min()), 2), round(float(100 * v.up.max()), 2)],
                      each=round(float(y.sum() / C.drop_duplicates(['mk', 'side']).shape[0]), 2), range=round(float(164.5 * v.sd.min()), 1))
        print(k, out[k])
        print(v.sort_values('up').iloc[[0, 1, 2, -3, -2, -1]].round(4).to_string())
    keep(men=out)


def bat():
    """Keepers' averages by decade beside the specialist batters in the same matches (men whose usual place is 6 or higher).

    Where every ball is on file the keeper is the man gloves_who.py is sure of. In other matches he is the man with the
    most stumpings a match over his career (the matches count 20 more than they are), and `rule` says how often that is right where we are sure."""
    W = packed.loads((DATA / 'wins/players.json').read_text(encoding='utf-8'))
    K, c, out, stars = pd.read_parquet(G.WORK / 'kept.parquet'), W['cols'], {}, {}
    for f, box in (('TEST', 'tests/hist_tests_box'), ('ODI', 'white-ball/hist_odi_box')):
        link = json.loads((G.WORK.parent / 'wins' / f'link_{f}.json').read_text(encoding='utf-8'))
        do = {p[0]: p[3][f] for p in W['players'] if f in p[3]}
        d = json.loads((DATA / f'{box}.json').read_text(encoding='utf-8'))
        B = pd.DataFrame(d['bat'], columns=d['bat_cols'])
        ids, teams = d['player_ids'], d['teams']
        B['pid'], B['date'], B['side'] = B.p.map(dict(enumerate(ids))), np.array([m[0] for m in d['matches']])[B.m], B.t.map(dict(enumerate(teams)))
        B['st'], B['place'] = (B.pid.map({k: g(v) for k, v in do.items()}) for g in (lambda v: v[c.index('st')] / (v[0] + 20) if v[c.index('st')] >= 2 else 0, lambda v: v[c.index('place')]))
        k = K[K.fmt == f]
        sure = dict(zip(zip(k.date, k.side), k.pid.map(lambda p: link.get('c:' + p, link.get(p, 'c:' + p)))))
        old = B[B.st > 0].sort_values('st', ascending=False).drop_duplicates(['m', 't'])
        old = dict(zip(zip(old.date, old.side), old.pid))
        balls = set(pd.read_parquet(G.WORK / f'{f}_xi.parquet', columns=['date', 'side']).itertuples(index=False, name=None))
        both = [k for k in sure if k in old]
        rule = round(sum(sure[k] == old[k] for k in both) / len(both), 3)
        who = [sure.get(z) if z in balls else old.get(z) for z in zip(B.date, B.side)]
        B['k'], B['known'] = B.pid == pd.Series(who, B.index), [w is not None for w in who]
        B = B[B.known & B.groupby(['m', 't']).k.transform('any')]
        B['dec'] = B.date.str[:4].astype(int) // 10 * 10
        avg, rows = lambda z: float(z.runs.sum() / max(z.outs.sum(), 1)), []
        for dec, x in B.groupby('dec'):
            a, b = x[x.k], x[~x.k & (x.place <= 6)]
            if len(a) < 60:
                continue
            draw = np.random.default_rng(0)
            men_, r_ = a.groupby('pid')[['runs', 'outs']].sum().to_numpy(float), []
            for _ in range(2000):
                z = men_[draw.integers(0, len(men_), len(men_))].sum(0)
                r_.append(z[0] / max(z[1], 1) / avg(b))
            rows.append([int(dec), len(a), len(men_), round(avg(a), 1), round(avg(b), 1), round(avg(a) / avg(b), 2), *(round(float(v), 2) for v in np.quantile(r_, (.05, .95))), round(float(a.outs.mean()), 2)])
        out[f] = dict(cols='decade matches men keepers batters share low high outs'.split(), rows=rows, rule=[rule, len(both)])
        name = dict(zip(ids, d['players']))
        x = B[B.k].groupby('pid').agg(m=('m', 'nunique'), runs=('runs', 'sum'), outs=('outs', 'sum'), first=('date', 'min'), last=('date', 'max'))
        rival = B[~B.k & (B.place <= 6)]
        for p, r in x[x.m >= 20].sort_values('m', ascending=False).iterrows():
            z = rival[(rival.date >= r['first']) & (rival.date <= r['last'])]
            stars.setdefault(f, []).append([name[p], int(r.m), int(r['first'][:4]), int(r['last'][:4]), round(r.runs / max(r.outs, 1), 1), round(avg(z), 1)])
        print(f, out[f]['rule'], *rows, *stars[f][:25], sep='\n')
    keep(bat=out, men_bat=stars)


if __name__ == '__main__':
    dict(power=power, men=men, bat=bat)[sys.argv[1]]()
