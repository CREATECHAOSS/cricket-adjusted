"""What The Selection Room's page needs.

    python scripts/heavy.py --need 1.5 scripts/sel_page.py rating      # by hand, before a season: what runs are worth, and each club's own strength -> data/selection/rating.json
    python scripts/sel_page.py weekly                                  # every man's figures as they stand -> data/selection/men.json

`rating` needs .refresh/selection/games_2026.pkl (sel_data.py). `weekly` needs One Cricket's tables and the elevens sides_data.py leaves.
The odds in the reader's browser (assets/selection-core.js) are those of sel_test.py: test_selection.py checks one against the other.
"""
import csv
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sel_model import FACED, FADE, PAR, WORK, Usual, figures  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, SIDES, WINS = ROOT / 'data' / 'selection', ROOT / '.refresh' / 'sides', ROOT / '.refresh' / 'wins'
COMPS = 'T20I IPL BBL PSL CPL NTB SMA SAT ILT MLC BPL LPL'.split()
OFFER = ('IPL', 'SMA')
NAMES, ABROAD = dict(IPL=12, SMA=11), dict(IPL=4, SMA=0)                # an IPL side names an impact player too; overseas men allowed
write = lambda f, d: (OUT / f).write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')


def rating(last=2026):
    import pickle
    from sides import learn
    from sel_model import rate
    from sel_test import DOUBT, PRIOR, leads, settings, slope, stretch, chances
    a = pickle.load(open(WORK / f'games_{last}.pkl', 'rb'))['LEAGUES']
    H, X, end = a['H'], np.nan_to_num(a['X']), {}
    rate(H, (X[:, 0, 0] - X[:, 1, 0]).reshape(-1, 8), PRIOR, DOUBT, **settings('LEAGUES'), keep=lambda i, m, P: end.update(m=m) if i == H.M - 1 else None)
    m, S, L = end['m'], len(H.teams), len(H.lands)
    mu, move, changed, y = leads('LEAGUES', a)
    comp, site = np.array(H.comps)[H.comp], H.m.venue.str.split(',').str[0].to_numpy()
    out = dict(upto=str(H.m.date.iloc[-1])[:10], worth=[round(float(v), 5) for v in m[S + L + len(H.comps):]], comps={})
    P = chances(H, mu, last)
    for c in OFFER:
        own = comp == 'SMA' if c == 'SMA' else comp != 'SMA'
        scale = float(learn(mu, None, H.res, own & (H.year > last - 3))[0])
        now = np.flatnonzero((comp == c) & (H.day > H.day[comp == c].max() - 120))
        clubs = {}
        for t in sorted(set(H.a[now]) | set(H.b[now])):
            g = [site[i] for i in range(H.M) if t in (H.a[i], H.b[i])][-20:] if c == 'IPL' else []
            clubs[H.teams[t].split('|')[1]] = dict(s=round(float(m[t]), 4), at={k: round(v / (len(g) + 3), 3) for k, v in Counter(g).most_common(3) if v >= 2})
        on = (comp == c) & (H.year >= 2021) & (H.res != .5)
        k = on & changed
        pts = np.abs(move[k]) * scale * 25
        out['comps'][c] = dict(scale=round(scale, 3), home=round(float(m[S + L + H.comps.index(c)] + m[S + list(H.lands).index('India')]), 4), clubs=clubs,
                               alone=dict(n=int(on.sum()), stretch=stretch(P[on], H.res[on]), slope=slope(move[k], (y - (mu - move))[k])),
                               changes=dict(n=int(k.sum()), typical=round(float(np.median(pts)), 1), big=round(float(np.quantile(pts, .95)), 1)))
    OUT.mkdir(exist_ok=True)
    write('rating.json', out)
    print(json.dumps(out)[:1500])


def weekly():
    from every_ball import root
    from sides import SAME
    ids = np.load(root() / 'one_cricket' / 'balls.npz')['ids']
    R = json.loads((OUT / 'rating.json').read_text(encoding='utf-8'))
    link = {**json.load(open(WINS / 'link_ODI.json')), **json.load(open(WINS / 'link_TEST.json'))}
    names = json.load(open(SIDES / 'names_T20.json', encoding='utf-8'))
    pid = lambda c: link.get('c:' + c, 'c:' + c)
    M, xi = pd.read_parquet(SIDES / 'T20_match.parquet'), pd.read_parquet(SIDES / 'T20_xi.parquet')
    M = M.sort_values(['date', 'mk'], kind='stable')
    last = M.date.max()
    fig = figures('all', (pd.Timestamp(last) - pd.Timestamp('2000-01-01')).days / 365, root())
    # where he bats and how much he bowls
    row = {p: i for i, p in enumerate(xi.pid.unique())}
    U = Usual(len(row) + 1)
    bat, bowl = (pd.read_parquet(SIDES / f'T20_{f}.parquet').groupby(['mk', 'pid'])[c].first().to_dict() for f, c in (('bat', 'pos'), ('bowl', 'balls')))
    order = xi.assign(at=xi.mk.map({k: i for i, k in enumerate(M.mk)})).dropna(subset='at').sort_values('at', kind='stable')
    for mk, p in zip(order.mk, order.pid):
        U.add(row[p], bat.get((mk, p)), bowl.get((mk, p), 0))
    stumped, code = xi.groupby('pid').st.sum(), {pid(c): j for j, c in enumerate(ids)}
    squads = {'IPL': {}, 'SMA': {}}
    full = {}
    for r in csv.DictReader(open(ROOT / 'data/draft/ipl_2027_squads.csv', encoding='utf-8')):
        squads['IPL'].setdefault(r['club'], []).append((pid(r['cricsheet_id']) if r['cricsheet_id'] else None, r['player'], bool(r['overseas'])))
    s = M[(M.comp == 'SMA')]
    s = s[s.date > str(pd.Timestamp(s.date.max()) - pd.Timedelta(days=120))[:10]]
    q = xi.merge(s[['mk', 't0', 't1']], on='mk')
    for t, p in dict.fromkeys(zip(q.t0.where(q.side == 0, q.t1), q.pid)):
        squads['SMA'].setdefault(SAME.get(t, t), []).append((p, None, False))
    worth, at = np.array(R['worth']), [{j: k for k, j in enumerate(f[0])} for f in fig]
    out, men = dict(last=last, faced=FACED.tolist(), comps={}), 0
    for c, clubs in squads.items():
        cell, table = COMPS.index(c), {}
        fresh = []
        for (i, eta, _, balls, var), w in zip(fig, (worth[:4], worth[4:])):
            few, W = balls < 300, w * PAR
            fresh.append((float(W @ (np.exp(eta[few, cell].mean(0)) - 1)), float(np.sqrt((W ** 2) @ (np.exp(2 * eta[few, cell]) * var[few, cell]).mean(0)))))
        for club, squad in sorted(clubs.items()):
            rows, absent = [], []
            for p, name, far in squad:
                if p not in row:
                    absent.append(name)
                    continue
                v, j, n = [], code.get(p), 0
                for (i, eta, t20, balls, var), w, k, new in zip(fig, (worth[:4], worth[4:]), at, fresh):
                    if j in k:
                        e, W = eta[k[j], cell], w * PAR
                        v += [W @ (np.exp(e) - 1), np.sqrt((W ** 2) @ (np.exp(2 * e) * var[k[j], cell]))]
                        n += int(t20[k[j]])
                    else:
                        v += new
                rows.append([name or names.get(p, p), *[round(float(x) * 1e4, 2) for x in v], round(float(U.place([row[p]])[0]), 2), round(float(U.balls([row[p]])[0]), 1),
                             int(stumped.get(p, 0) > 0), int(far), n])
            men += len(rows)
            table[club.replace(' (India)', '')] = dict(R['comps'][c]['clubs'][SAME.get(club, club)], men=sorted(rows, key=lambda r: r[5]), absent=absent)
        out['comps'][c] = dict(scale=R['comps'][c]['scale'], home=R['comps'][c]['home'], names=NAMES[c], abroad=ABROAD[c], upto=str(M[M.comp == c].date.max()), clubs=table)
    out['keys'] = ['name', 'bat', 'batsd', 'bowl', 'bowlsd', 'place', 'balls', 'keeper', 'overseas', 'seen']
    write('men.json', out)
    subprocess.run(['node', str(ROOT / 'scripts' / 'selection_best.js')], check=True)               # adds each side's best eleven
    import number_pictures
    (ROOT / 'data' / 'home' / 'selection.svg').write_text(number_pictures.selection(), encoding='utf-8', newline='\n')
    print(men, 'men', last, f"{(OUT / 'men.json').stat().st_size / 1024:.0f} KB")


if __name__ == '__main__':
    {'rating': rating, 'weekly': weekly}[sys.argv[1]]()
