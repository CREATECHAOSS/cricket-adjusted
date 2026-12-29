"""The batting order's ball model and its positions: every fall of a wicket in a full T20 first innings, read by a model of earlier years.

    python scripts/heavy.py --need 2 scripts/order_fit.py 2019 2026      # .refresh/order/<year>.json, a few minutes

The model has the form of the Draft's engine (draft_profiles.py), refitted here because that one is built for one season: the log of each ending's chance adds
up from factors, each of them what was seen over what the others expected, pulled to nothing where there is little to go on.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wins_data  # noqa: E402
from every_ball import GROUPS, root  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / '.refresh' / 'order'
RUNS = np.array([0, 1, 2, 3, 4, 6, 0])
K, PHASES, FINE, SET, RATES = 7, [6, 15], [6, 11, 15, 17, 19], [5, 15, 30], [5, 6.5, 8, 9.5, 11, 13, 16]
SPOTS = [3.5, 5.5, 7.5, 9.5]                                                       # kinds of batter by where he usually bats; one more for a man with no record
PULL = dict(comp=20, ground=60, kind=20, man=80, manph=200, bowler=80, cell=5)    # events of an average man added to every record; the men's were set on balls of 2018 to 2021
FADE, SINCE = 4., 2012                                                            # years for a ball to count half in the model of a later year
cut = lambda c, x: np.searchsorted(c, x, side='right')


def balls():
    cols = 'comp mid date venue inn bat bowl over legal striker_id non_id bowler_id runs extras wide nb kind out target_runs target_overs overs'.split()
    parts = []
    for c in GROUPS['T20']:
        d = pd.read_parquet(root() / 'every_ball' / f'{c}.parquet', columns=cols, filters=[('date', '>=', str(SINCE))])
        d = d[d.inn < 2]
        d['comp'] = c
        for k in ('mid', 'venue', 'bat', 'bowl', 'striker_id', 'non_id', 'bowler_id', 'kind', 'out', 'comp'):
            d[k] = d[k].astype('category')
        parts.append(d)
    for k in ('mid', 'venue', 'bat', 'bowl', 'striker_id', 'non_id', 'bowler_id', 'kind', 'out', 'comp'):
        u = pd.api.types.union_categoricals([p[k] for p in parts], sort_categories=True).categories
        for p in parts:
            p[k] = p[k].cat.set_categories(u)
    d = pd.concat(parts, ignore_index=True)
    d['year'], d['day'] = d.date.str[:4].astype('int16'), pd.to_datetime(d.date.str[:10])
    d['g'] = d.groupby(['comp', 'mid'], observed=True, sort=False).ngroup().astype('int32')
    d['i'] = d.g * 2 + d.inn.astype('int32')
    k = d.groupby('i', sort=False)
    d['tot'], d['W'] = (d.runs + d.extras).astype('int16'), (d.kind.astype(str).to_numpy() != '')
    d['fair'] = ~(d.wide | d.nb)
    d['score'], d['down'], d['bowled'] = k.tot.cumsum() - d.tot, k.W.cumsum() - d.W, k.fair.cumsum() - d.fair
    d['seen'] = d.groupby(['i', 'striker_id'], observed=True, sort=False).fair.cumsum() - d.fair
    return d.drop(columns=['date', 'legal'])


def usual_place(d):
    """Where each man had usually come in, before each match: the mean of his earlier places, the recent ones counting more. NaN with no record."""
    a = d.drop_duplicates(['i', 'striker_id'])[['i', 'g', 'day', 'striker_id']].rename(columns=dict(striker_id='p'))
    b = d.drop_duplicates(['i', 'non_id'])[['i', 'g', 'day', 'non_id']].rename(columns=dict(non_id='p'))
    a['o'], b['o'] = a.index * 2, b.index * 2 + 1
    x = pd.concat([a, b]).sort_values('o').drop_duplicates(['i', 'p'])
    x['place'] = x.groupby('i').cumcount() + 1
    return x[['i', 'g', 'day', 'p', 'place']]


class Model:
    """One year's model, from every ball before it."""

    def __init__(self, d, usual, year):
        t = d[(d.year < year) & ~d.wide].copy()
        wt = (.5 ** ((year - 1 - t.year) / FADE)).to_numpy(np.float32)
        out = t.kind.astype(str).to_numpy()
        ro = np.isin(out, ['run out', 'retired out', 'obstructing the field', 'timed out', 'handled the ball'])
        y = np.where(t.W & ~ro, 6, np.select([t.runs == j for j in (0, 1, 2, 3)], [0, 1, 2, 3], np.where(t.runs >= 6, 5, 4)))
        ph, fine, inn = cut(PHASES, t.over), cut(FINE, t.over), t.inn.to_numpy()
        left = np.maximum(120 - t.bowled.to_numpy(), 1)
        rate = np.where(inn == 0, 0, 1 + fine * 8 + cut(RATES, 6 * np.maximum(t.target_runs.fillna(160).to_numpy() - t.score.to_numpy(), 1) / left))
        self.usual = usual
        kind = self.kind(t.striker_id.cat.codes.to_numpy())
        cy = t.comp.cat.codes.to_numpy() * 100 + (t.year.to_numpy() - 2000)
        self.comps, cy = np.unique(cy, return_inverse=True)
        NM, NV = len(t.striker_id.cat.categories), len(t.venue.cat.categories)
        s, b = t.striker_id.cat.codes.to_numpy(), t.bowler_id.cat.codes.to_numpy()
        F = dict(over=(inn * 20 + t.over.clip(0, 19).to_numpy(), 40, 'cell'), wk=(fine * 10 + t.down.clip(0, 9).to_numpy(), 60, 'cell'), set=(cut(SET, t.seen) * 3 + ph, 12, 'cell'),
                 rate=(rate, 49, 'cell'), comp=(cy, len(self.comps), 'comp'), ground=(t.venue.cat.codes.to_numpy(), NV, 'ground'), kind=(kind * 3 + ph, 15, 'kind'),
                 man=(s, NM, 'man'), manph=(s * 3 + ph, 3 * NM, 'manph'), bowler=(b, len(t.bowler_id.cat.categories), 'bowler'))
        n = np.array([wt[y == j].sum() for j in range(K)], float)
        self.base = np.log(n / n.sum())
        self.f = {k: np.zeros((size, K), np.float32) for k, (_, size, _) in F.items()}
        E = np.tile(self.base.astype(np.float32), (len(t), 1))
        obs = {k: np.stack([np.bincount(ix[y == j], wt[y == j], size) for j in range(K)], 1) for k, (ix, size, _) in F.items()}
        for r in range(7):
            for k, (ix, size, pull) in F.items():
                p = np.exp(E)
                p /= p.sum(1, keepdims=True)
                p *= wt[:, None]
                ex = np.stack([np.bincount(ix, p[:, j], size) for j in range(K)], 1)
                old = self.f[k]
                g = PULL[pull] * np.array([1, 1, .3, .05, .4, .3, .25])                  # rarer endings need fewer events to be as sure
                base = ex / np.exp(old)                                          # what the other factors expect without this one
                new = np.log((obs[k] + g) / (base + g)).astype(np.float32)
                E += (new - old)[ix]
                self.f[k] = new
        ro_t, wt_ = ro.astype(float), wt
        self.runout = np.bincount(fine, ro_t * wt_, 6) / np.bincount(fine, wt_, 6)
        w = d[(d.year < year) & (d.year >= year - 3)]
        self.wide = np.bincount(cut(PHASES, w.over), w.wide, 3) / np.bincount(cut(PHASES, w.over), ~w.wide, 3)
        self.wideruns = float(w.tot[w.wide].mean())
        self.bye = float((w.tot - w.runs)[~w.wide].mean())
        self.year = year

    def kind(self, codes):
        u = self.usual[codes]
        return np.where(np.isnan(u), 4, cut(SPOTS[:3], np.nan_to_num(u)))

    def level(self, comp):
        """The league's own scoring in its latest season on file."""
        i = np.flatnonzero(self.comps // 100 == comp)
        return self.f['comp'][i[-1]] if len(i) else np.zeros(K)

    def batter(self, code):
        k = int(self.kind(np.array([code]))[0])
        return self.f['kind'][3 * k:3 * k + 3] + self.f['man'][code] + self.f['manph'][3 * code:3 * code + 3]

    def tables(self):
        over = self.base + self.f['over'][:20] + self.f['rate'][0]
        T = over[:, None] + self.f['wk'].reshape(6, 10, K)[cut(FINE, np.arange(20))]        # over x wickets down x ending
        S = self.f['set'].reshape(4, 3, K)
        r = lambda a: np.round(np.asarray(a, float), 4).tolist()
        return dict(T=r(T), S=r(S), wide=r(self.wide), wideRuns=round(self.wideruns, 3), bye=round(self.bye, 4), runOut=r(self.runout), width=[5, 10, 15, 0])


def places_before(x, years):
    """Each man's usual place before the first of January: the mean of his places so far, a two-year-old one counting half."""
    n = x.p.cat.categories.size
    out = {}
    for y in years:
        z = x[x.day.dt.year < y]
        w = .5 ** ((pd.Timestamp(f'{y}-01-01') - z.day).dt.days / 730).to_numpy()
        c = z.p.cat.codes.to_numpy()
        a, b = np.bincount(c, w * z.place, n), np.bincount(c, w, n)
        out[y] = np.where(b > 0, a / np.maximum(b, 1e-9), np.nan)
    return out


def elevens(d):
    """The men named for each side, by Cricsheet's own numbers."""
    link = wins_data.linked()
    back = {}
    for c, k in link.items():
        back.setdefault(k, c)
    x = pd.read_parquet(ROOT / '.refresh' / 'sides' / 'T20_xi.parquet', columns=['mk', 'side', 'pid'])
    x['p'] = x.pid.map(lambda p: back.get(p, p)).str[2:]
    m = pd.read_parquet(ROOT / '.refresh' / 'sides' / 'T20_match.parquet', columns=['mk', 't0', 't1'])
    x = x.merge(m, on='mk')
    x['team'] = np.where(x.side == 0, x.t0, x.t1)
    return x.groupby([x.mk.str[2:], 'team']).p.apply(list).to_dict(), {p[2:]: k for p, k in link.items()}


def positions(d, x, model, xi, link, year):
    t = d[(d.year == year) & (d.inn == 0)]
    cats, vcat = list(d.striker_id.cat.categories), d.venue.cat.categories
    code = {p: i for i, p in enumerate(cats)}
    u, out, skipped = model.usual, [], 0
    bow = {}                                                                     # usual share of the bowling
    for i, g in t.groupby('i', sort=False):
        a = g.iloc[0]
        n = int(g.fair.sum())
        if a.overs != 20 or (n < 120 and g.W.sum() < 10) or n > 122:
            continue
        men, other = xi.get((str(a.mid), a.bat)), xi.get((str(a.mid), a.bowl))
        if not men or not other:
            skipped += 1
            continue
        came = list(dict.fromkeys(q for pair in zip(g.striker_id, g.non_id) for q in pair))
        men = list(dict.fromkeys([*came, *men]))
        if any(p not in code for p in men):
            men = [p for p in men if p in code or p in came]
        bc = [model.bcode[p] for p in other if p in model.bcode]
        w = np.array([model.share[c] for c in bc]) if bc else np.zeros(0)
        att = (w[:, None] * model.f['bowler'][bc]).sum(0) / w.sum() if w.sum() > 0 else np.zeros(K)
        env = model.level(d.comp.cat.categories.get_loc(a.comp)) + model.f['ground'][vcat.get_loc(a.venue)] + att
        place = {p: (u[code[p]] if p in code and not np.isnan(u[code[p]]) else (9. if p in model.bcode and model.share[model.bcode[p]] > .1 else 8.)) for p in men}
        total = int(g.tot.sum())
        rows = g[['W', 'striker_id', 'non_id', 'fair', 'bowled', 'score', 'tot', 'down', 'seen']]
        W = np.flatnonzero(rows.W.to_numpy())
        S, N = g.striker_id.astype(str).to_numpy(), g.non_id.astype(str).to_numpy()
        fair, bowled, score, tot, down = (rows[k].to_numpy() for k in ('fair', 'bowled', 'score', 'tot', 'down'))
        falls = []
        for j in W:
            if j + 1 >= len(S) or down[j + 1] > 8:
                continue
            before, pair = set(S[:j + 1]) | set(N[:j + 1]), [S[j + 1], N[j + 1]]
            new = [p for p in pair if p not in before]
            if len(new) != 1:
                continue
            old = pair[1 - pair.index(new[0])]
            wait = [p for p in men if p not in before]
            if len(wait) < 2:
                continue
            b = int(bowled[j] + fair[j])
            if b >= 118:
                continue
            falls.append([b, int(down[j + 1]), men.index(old), int(((S[:j + 1] == old) & fair[:j + 1]).sum()), int(S[j + 1] == new[0]), men.index(new[0]), sorted((men.index(p) for p in wait), key=lambda q: (place[men[q]], q)),
                          total - int(score[j] + tot[j])])
        if falls:
            zero = np.zeros((3, K))
            out.append(dict(g=str(a.mid), c=str(a.comp), day=str(a.day)[:10], bat=str(a.bat), env=np.round(env, 4).tolist(), men=men, place=[round(float(place[p]), 2) for p in men],
                            f=[np.round(model.batter(code[p]) if p in code else zero + model.f['kind'][12:15], 3).tolist() for p in men], falls=falls))
    print(year, len(out), 'innings,', sum(len(o['falls']) for o in out), 'falls;', skipped, 'without elevens', flush=True)
    return out


def main(a, b):
    WORK.mkdir(parents=True, exist_ok=True)
    d = balls()
    x = usual_place(d)
    for k in ('p',):
        x[k] = pd.Categorical(x[k].astype(str), categories=d.striker_id.cat.categories)
    print(len(d), 'balls', flush=True)
    xi, link = elevens(d)
    usual = places_before(x[x.p.notna()], range(a, b + 1))
    for y in range(a, b + 1):
        m = Model(d, usual[y], y)
        t = d[(d.year < y) & (d.year >= y - 3)]
        c = t.bowler_id.cat.codes.to_numpy()
        n = len(t.bowler_id.cat.categories)
        balls_, games = np.bincount(c, t.fair, n), np.bincount(t.drop_duplicates(['g', 'bowler_id']).bowler_id.cat.codes, minlength=n)
        m.share = balls_ / np.maximum(games, 1) / 24
        m.bcode = {p: i for i, p in enumerate(t.bowler_id.cat.categories)}
        (WORK / f'{y}.json').write_text(json.dumps(dict(tables=m.tables(), innings=positions(d, x, m, xi, link, y))), encoding='utf-8')


if __name__ == '__main__':
    main(*map(int, sys.argv[1:3]))
