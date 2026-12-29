"""Away From Home: the findings and the forecasts for its page.

    python scripts/heavy.py scripts/away_page.py         # after away_model.py judge -> data/away/{page,check,men}.json

By hand, after new Tests or ODIs: odds_data.py, away_data.py, this. The choices and the check stay as they are.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import away_model as M  # noqa: E402

ROOT = M.ROOT
OUT = ROOT / 'data' / 'away'
KINDS = ['TEST_bat', 'TEST_bowl', 'ODI_bat', 'ODI_bowl']
NOW = 10                                       # years that make "these days" in the country table
RECENT = 730                                   # a man is offered if he played in the format in the last two years


def ratio(e, K, who, n=2000, seed=2):
    """Real over expected, in %, with 95% range from whole tours drawn again; and the draws."""
    c = pd.factorize(who)[0]
    a, b = np.bincount(c, e), np.bincount(c, K)
    rng = np.random.default_rng(seed)
    w = np.array([np.bincount(rng.integers(0, len(a), len(a)), minlength=len(a)) for _ in range(n)])
    s = (w @ a) / np.maximum(w @ b, 1e-9)
    return 100 * (e.sum() / K.sum() - 1), 100 * (s - 1)


def finding(t, e, m):
    """e: runs over what was forecast. Good for the page only if the range leaves out 0 and even and odd years agree."""
    e, K, y, who = e[m], t.K.to_numpy(float)[m], t.y.to_numpy()[m], t.tour.to_numpy()[m]
    if K.sum() < 1 or len(set(who)) < 8: return None
    x, s = ratio(e, K, who)
    lo, hi = np.percentile(s, [2.5, 97.5])
    half = [e[y % 2 == k].sum() / max(K[y % 2 == k].sum(), 1e-9) - 1 for k in (0, 1)]
    p = 2 * min((s >= 0).mean(), (s <= 0).mean())
    return dict(x=round(float(x), 1), lo=round(float(lo), 1), hi=round(float(hi), 1), wk=int(K.sum()), tours=len(set(who)), p=max(p, 1 / len(s)), agree=bool(half[0] * half[1] > 0), sure=bool(lo * hi > 0 and half[0] * half[1] > 0))


def gap_by_time(d, fmt, only=None):
    """Visitors' average over the home side's in the same matches, each innings against par, in %: by ten years, and its change every ten years."""
    x = d[(d['where'] != 'neutral') & (d.y >= M.START[fmt])]
    tour = x[x['where'] == 'away'].drop_duplicates('mk').set_index('mk').tour
    x = x.assign(e=x.R / x.p, t=x.mk.map(tour), a=(x['where'] == 'away').astype(int)).dropna(subset=['t'])
    if only: x = x[x['at'] == only]
    g = x.groupby(['t', 'a'])[['e', 'K']].sum().unstack(fill_value=0)
    y = x.groupby('t').y.min().to_numpy()
    E, K = g['e'].to_numpy(), g['K'].to_numpy()

    def slope(w):
        dec = np.unique(y // 5)
        s = np.array([((w[q] @ E[q, 1]) / max(w[q] @ K[q, 1], 1) + 1e-9) / ((w[q] @ E[q, 0]) / max(w[q] @ K[q, 0], 1) + 1e-9) for q in (y // 5 == k for k in dec)])
        v = np.array([w[y // 5 == k] @ K[y // 5 == k].min(1) for k in dec])
        ok = (v > 30) & (s > .2) & (s < 5)
        if ok.sum() < 3: return np.nan
        z, v, h = np.log(s[ok]), v[ok], dec[ok] / 2
        h = h - np.average(h, weights=v)
        return 100 * (v * h * z).sum() / (v * h * h).sum()
    one = np.ones(len(y))
    rng = np.random.default_rng(3)
    s = [slope(np.bincount(rng.integers(0, len(y), len(y)), minlength=len(y)).astype(float)) for _ in range(1000)]
    half = [slope(one * (y % 2 == k)) for k in (0, 1)]
    lo, hi = np.nanpercentile(s, [2.5, 97.5])
    dec = []
    for k in range(M.START[fmt] // 10, y.max() // 10 + 1):
        q = np.flatnonzero(y // 10 == k)
        if K[q].min(1).sum() < 100: dec.append([k * 10, None, None, None]); continue
        f = lambda i: 100 * ((E[i, 1].sum() / K[i, 1].sum()) / (E[i, 0].sum() / K[i, 0].sum()) - 1)
        b = [f(rng.choice(q, len(q))) for _ in range(1000)]
        dec.append([k * 10, *[round(float(v), 1) for v in (f(q), *np.percentile(b, [2.5, 97.5]))]])
    if not np.isfinite(lo + hi): return None
    return dict(tens=dec, slope=round(float(slope(one)), 1), lo=round(float(lo), 1), hi=round(float(hi), 1), sure=bool(lo * hi > 0 and half[0] * half[1] > 0))


def main():
    names = json.loads((ROOT / '.refresh' / 'odds' / 'men.json').read_text(encoding='utf-8'))
    check = json.loads((M.IN / 'check.json').read_text())
    page, men = dict(last='', kinds={}), {}
    for kind in KINDS:
        fmt, role = kind.split('_')
        o, c = M.OPT[kind], check[kind]
        d, t, recs = M.prepare(fmt, role)
        t['role_bat'] = role == 'bat'
        B = M.bases(t, recs, o)
        mu = M.forecast(t, B['b2'], c['kept'], o)
        on = (t.y >= M.START[fmt]).to_numpy()
        e, late = t.R.to_numpy(float) / B['b2'], on & (t.y >= t.y.max() - NOW).to_numpy()
        ec = t.R.to_numpy(float) / M.forecast(t, B['b2'], ['country'], o)
        lands = [x for x in sorted(set(t['at'])) if (t['at'] == x).sum() > 0]
        k = dict(through=d.date.max(), tours=int(on.sum()), men=int(t.pid[on].nunique()), sides=int(t.tour[on].nunique()))
        k['countries'] = {x: dict(all=finding(t, e, on & (t['at'] == x).to_numpy()), now=finding(t, e, late & (t['at'] == x).to_numpy())) for x in lands}
        k['countries'] = {x: v for x, v in k['countries'].items() if v['all'] and v['all']['wk'] >= 150}
        # journeys: beyond the country itself
        J = []
        for (a, b), g in t[on].groupby(['team', 'at']):
            q = on & ((t.team == a) & (t['at'] == b)).to_numpy()
            f = finding(t, ec, q)
            if f and f['wk'] >= 150: J.append(dict(who=a, to=b, **f))
        J.sort(key=lambda r: r['p'])
        last = max([i for i, r in enumerate(J) if r['p'] <= .1 * (i + 1) / len(J)], default=-1)
        for i, r in enumerate(J): r['sure'] = i <= last and r['agree']
        k['journeys'] = J
        been = t.been.to_numpy()
        k['again'] = [finding(t, ec, on & q) for q in (been == 0, been == 1, been >= 2)]
        first = finding(t, ec, on & (t.away == 0).to_numpy())
        k['new'] = first
        # the trap: what men sent back did on the tour before, and what the plain averages say
        k['raw'] = [round(float(t.R[on & q].sum() / t.K[on & q].sum()), 2) for q in (been == 0, been == 1, been >= 2)]
        s = t[on].sort_values('start')
        nxt = s.groupby(['pid', 'at']).tour.shift(-1).notna()
        w = s[(s.been == 0) & (s.y < s.y.max() - 8)]
        k['sent'] = [[round(float(100 * (ec[w.index[n]] .sum() / w.K[n].sum() - 1)), 1), int(n.sum())] for n in (nxt[w.index].to_numpy(), ~nxt[w.index].to_numpy())]
        if role == 'bat': k['time'] = gap_by_time(d, fmt); k['timeby'] = {x: g for x in k['countries'] if (g := gap_by_time(d, fmt, x))}
        page['kinds'][kind] = k
        print('\n', kind, {x: k[x] for x in ('through', 'tours', 'men', 'sides', 'raw', 'sent')})
        for x, v in k['countries'].items(): print('  ', x, *[(f['x'], f['lo'], f['hi'], f['wk'], f['sure']) if f else None for f in v.values()])
        print('  journeys', len(J), [(r['who'], r['to'], r['x'], r['lo'], r['hi'], r['wk']) for r in J if r['sure']])
        print('  again', *[f and (f['x'], f['lo'], f['hi'], f['sure']) for f in [*k['again'], first]])
        if role == 'bat':
            print('  time', k['time'])
            print('  ', {x: (v['slope'], v['lo'], v['hi'], v['sure']) for x, v in k['timeby'].items()})
        # forecasts for the next tour
        parts = [p for p in c['kept'] if p != 'own']
        P = M.pars(d)
        y = max(P)
        X = pd.Timestamp(d.date.max()) + pd.Timedelta(days=1)
        rows, rr = [], []
        for pid, g in d.groupby('pid', sort=False):
            if (X - pd.Timestamp(g.date.iloc[-1])).days > RECENT or len(g) < (10 if role == 'bat' else 1) or (role == 'bowl' and g.balls.sum() < 1000): continue
            pl = g.pl.to_numpy()[-10:]
            if role == 'bat' and np.median(pl) > 6: continue
            for x in k['countries']:
                if x != g.team.iloc[-1] and x != 'United Arab Emirates':
                    rows.append(dict(pid=pid, team=g.team.iloc[-1], at=x, start=str(X.date()), end='Z', tour=10 ** 6 + len(rows), R=0, K=0, n=0, balls=0, y=y, par=np.mean(P[y][0][pl]), gap=P[y][1][1], been=0, away=1, role_bat=role == 'bat'))
                    rr.append((g.R.to_numpy() / g.p.to_numpy(), g.K.to_numpy(), g.f.to_numpy(), 0, 0))
        u = pd.concat([t, pd.DataFrame(rows)], ignore_index=True)
        u.attrs.update(t.attrs)
        # y is next year, so the parts learn from every tour on file
        BB = M.bases(u, recs + rr, o)
        out = M.forecast(u, BB['b2'], parts, o)[len(t):]
        flat = BB['b2'][len(t):]
        q, _ = M.spread(t, mu, role, '9999')
        k['spread'] = q
        for r, v, f in zip(rows, out, flat):
            m = men.setdefault(r['pid'], dict(n=names.get(r['pid'], r['pid']), t=r['team'], k={}))
            m['k'].setdefault(kind, {'any': round(float(f), 1), 'to': {}, 'was': []})['to'][r['at']] = round(float(v), 1)
        for i in np.flatnonzero(on):
            r = t.iloc[i]
            if r.pid in men and kind in men[r.pid]['k']: men[r.pid]['k'][kind]['was'].append([r['at'], int(r.y), int(r.R), int(r.K), int(r.n if role == 'bat' else r.balls), round(float(mu[i]), 1)])
        page['kinds'][kind]['now'] = {x: round(float(np.mean([v / f for r, v, f in zip(rows, out, flat) if r['at'] == x]) * 100 - 100), 1) for x in k['countries'] if x != 'United Arab Emirates'}
        print('  now', page['kinds'][kind]['now'], 'men', len(set(r['pid'] for r in rows)), 'spread', np.round([z or [0, 0, 0] for z in q], 2).tolist())
    page['last'] = max(k['through'] for k in page['kinds'].values())
    OUT.mkdir(exist_ok=True)
    dump = lambda n, x: (OUT / n).write_text(json.dumps(x, ensure_ascii=False, allow_nan=False, separators=(',', ':')), encoding='utf-8')
    dump('page.json', page), dump('check.json', check), dump('men.json', sorted(men.values(), key=lambda m: m['n']))
    print({f.name: f.stat().st_size for f in OUT.iterdir()}, len(men))


if __name__ == '__main__':
    main()
