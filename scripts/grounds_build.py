"""The Ground Report's figures: data/grounds/grounds.json, from the settled model in scripts/grounds.py.

    python scripts/heavy.py --need 2 scripts/grounds_build.py        # after grounds_data.py, `grounds.py read` and wins_data.py tests odis (full names)

Every figure here looks back with all the matches in hand; the forecasts that were put to the test (data/grounds/check.json) used only earlier ones.
A leaning is shown in a format only if it passed there. Figures are in tenths of a percent over or under an ordinary ground of the same time with
the same players; ranges hold nine of every ten answers.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.linalg import cho_solve, cholesky

sys.path.insert(0, str(Path(__file__).resolve().parent))
from grounds import DATA, DIR, GROUP, ROOT, cov, lean, leans, noise, same  # noqa: E402

NINE = 1.645
LEAST = 5                                         # matches in a format before a ground is listed
SHOW = ('runs', 'fours', 'bat', 'spinw', 'spinr', 'newr')
RECENT, BEFORE = 4, 2018                          # seasons that count as now, and the year before which counts as then
HALF = {'TEST': 5, 'ODI': 8, 'T20': 15}           # matches in each half of a ground's life before it joins the test of what lasts
LASTS = ('runs', 'fours', 'spinw', 'late', 'second', 'first', 'home')
MEN = {'TEST': ((2500, 0), (4000, 0)), 'ODI': ((1500, 35), (1500, 40)), 'T20': ((1000, 35), (1000, 40))}      # balls, and dismissals or wickets, to be listed


class After:
    """What is known of one leaning once every match is in: any mix of grounds, formats and days, with how sure it is."""

    def __init__(self, s, trait, h):
        self.h, self.x, self.of = h, leans(s, trait), {}
        for c, i in self.x.groupby('country', sort=False).indices.items():
            q = self.x.iloc[i].reset_index(drop=True)
            b = same(q)[0]
            K = cov(b['f'], b['f'], b['gap'], b['here'], b['fmt'], h).astype(float)
            pure = K.copy()
            K[np.diag_indices_from(K)] += noise(b['f'], b['v'], h)
            L = cholesky(K, lower=True, check_finite=False)
            self.of[c] = (q, b['f'], L, cho_solve((L, True), b['z']), pure)

    def at(self, country, ground, group, days):
        """The leaning on each of these days, and the covariance between them. ground may be None: the country alone."""
        q, f, L, a, _ = self.of[country]
        d, g = np.asarray(days, float), np.full(len(days), GROUP[group])
        here = np.repeat((q.ground.to_numpy() == ground)[None], len(d), 0)
        k = cov(g, f, np.abs(d[:, None] - q.day.to_numpy()[None]) / 365.25, here, g[:, None] == f[None], self.h)
        own = cov(g, g, np.abs(d[:, None] - d[None]) / 365.25, np.full((len(d), len(d)), ground is not None), np.ones((len(d), len(d)), bool), self.h)
        return k @ a, own - k @ cho_solve((L, True), k.T)

    def men(self, group, line):
        """For each man: how much easier than ordinary his grounds were, ball for ball, and how sure that is."""
        top, var = 0.0, 0.0
        for q, f, L, a, pure in self.of.values():
            row = pd.Series(np.arange(len(q)), index=q.mid)[(q.group == group).to_numpy()]
            l = line[line.mid.isin(row.index)]
            if not len(l):
                continue
            W = np.zeros((line.man.max() + 1, len(q)))
            np.add.at(W, (l.man.to_numpy(), row.loc[l.mid].to_numpy()), l.n.to_numpy(float))
            top = top + W @ (pure @ a)
            WK = W @ pure
            var = var + (WK * W).sum(1) - (WK * cho_solve((L, True), WK.T).T).sum(1)
        n = line.groupby('man').n.sum().reindex(range(line.man.max() + 1), fill_value=0).to_numpy()
        return top / np.maximum(n, 1), np.sqrt(np.maximum(var, 0)) / np.maximum(n, 1)


def tenth(v):
    return int(round(1000 * float(v)))


def day(d):
    return int(np.datetime64(d, 'D').astype(int))


def ground_rows(s, posts, ok):
    out = []
    for (country, gid), q in s.groupby(['country', 'ground'], sort=False):
        fs = {}
        for g in GROUP:
            m = q[q.group == g]
            if len(m) < LEAST:
                continue
            first, last = m.date.min(), m.date.max()
            y0, y1 = int(first[:4]), int(last[:4])
            f = {'n': len(m), 'y': [y0, y1], 'v': {}}
            for t in SHOW:
                if f'{t}.{g}' not in ok:
                    continue
                days = [min(max(day(f'{y}-07-01'), day(first)), day(last)) for y in range(y0, y1 + 1)] + [day(last)]
                v, C = posts[t].at(country, gid, g, days)
                sd = np.sqrt(np.maximum(np.diag(C), 0))
                r = {'now': [tenth(v[-1]), tenth(NINE * sd[-1])]}
                if t in ('runs', 'fours'):
                    r['path'] = [[tenth(a), tenth(NINE * b)] for a, b in zip(v[:-1], sd)]
                    ys = np.arange(y0, y1 + 1)
                    played = np.isin(ys, m.date.str[:4].astype(int))
                    late, early = played & (ys > THIS - RECENT), played & (ys < BEFORE)
                    if t == 'runs' and late.sum() >= 2 and early.sum() >= 2:
                        w = np.r_[late / late.sum() - early / early.sum(), 0]
                        r['change'] = [tenth(w @ v), tenth(NINE * np.sqrt(w @ C @ w))]
                f['v'][t] = r
            raw = RAW[g]
            z = raw[raw.ground == gid]
            f['raw'] = tenth(np.average(z.z, weights=1 / z.v))
            fs[g] = f
        if fs:
            out.append({'id': slug(gid), 'name': q['name'].iloc[0], 'town': q.town.iloc[0], 'country': country, 'f': fs})
    return out


def slug(s):
    return '-'.join(''.join(c if c.isalnum() else ' ' for c in s.lower().replace("'", '')).split())


def lasting(s):
    """For each idea and format: every ground's first half of matches against its second half, players or sides allowed for."""
    out = {}
    for t in LASTS:
        for g in GROUP:
            if t == 'late' and g != 'TEST':
                continue
            x = lean(s[s.group == g].reset_index(drop=True), t)
            pts = []
            for gid, q in x.groupby('ground', sort=False):
                k = len(q) // 2
                if k < HALF[g]:
                    continue
                a, b = q.iloc[:k], q.iloc[k:]
                z = 'y' if t == 'home' else 'z'
                pts.append([slug(gid), len(q), tenth(np.average(a[z], weights=1 / a.v)), tenth(np.average(b[z], weights=1 / b.v))])
            p = np.array([r[1:] for r in pts], float)
            w = p[:, 0]
            c = np.cov(p[:, 1], p[:, 2], aweights=w)
            draw = np.random.default_rng(1).integers(0, len(p), (2000, len(p)))
            rs = [np.cov(p[i, 1], p[i, 2], aweights=w[i]) for i in draw]
            rs = [q[0, 1] / np.sqrt(q[0, 0] * q[1, 1]) for q in rs]
            out[f'{t}.{g}'] = {'r': [round(float(c[0, 1] / np.sqrt(c[0, 0] * c[1, 1])), 2), *(round(float(v), 2) for v in np.percentile(rs, [2.5, 97.5]))], 'pts': pts}
    return out


def men(s, posts, ok):
    line = pd.read_parquet(DIR / 'line.parquet')
    names, link, full = json.loads((DIR / 'names.json').read_text(encoding='utf-8')), {}, {}
    for f in ('ODI', 'TEST'):
        link |= json.loads((ROOT / '.refresh' / 'wins' / f'link_{f}.json').read_text(encoding='utf-8'))
        full |= json.loads((ROOT / '.refresh' / 'wins' / f'names_{f}.json').read_text(encoding='utf-8'))
    label = s.drop_duplicates('ground').set_index('ground').name
    out = {}
    for g in GROUP:
        where = s[s.group == g].set_index('mid').ground
        for job in (0, 1):
            x = line[(line.group == g) & (line.job == job)].copy()
            x['mid'], x['id'] = x.mid.astype(str), x.id.astype(str)
            x = x[x.mid.isin(where.index)]
            tot = x.groupby('id')[['n', 'r', 'w']].sum()
            tot = tot[(tot.n >= MEN[g][job][0]) & (tot.w >= max(MEN[g][job][1], 1))]
            x = x[x.id.isin(tot.index)]
            x['man'] = tot.index.get_indexer(x.id)
            pace, psd = posts['runs'].men(g, x)
            bat = posts['bat'].men(g, x) if f'bat.{g}' in ok else None
            x['ground'] = where.loc[x.mid].to_numpy()
            most = x.groupby(['man', 'ground']).n.sum().reset_index().sort_values('n').drop_duplicates('man', keep='last').set_index('man')
            rows = []
            for i, (pid, t) in enumerate(tot.iterrows()):
                c = link.get(f'c:{pid}', f'c:{pid}')
                rate = (100 if job == 0 else 6) * t.r / t.n
                row = [full.get(c) or names.get(pid, pid), int(x.mid[x.man == i].nunique()), round(rate, 2), round(rate / (1 + pace[i]), 2), round(rate * NINE * psd[i], 2)]
                if bat:
                    a = t.r / t.w
                    row += [round(a, 2), round(a / (1 + bat[0][i]), 2), round(a * NINE * bat[1][i], 2)]
                rows.append(row + [label[most.ground[i]], round(100 * most.n[i] / t.n)])
            out[f'{g}.{"bowl" if job else "bat"}'] = rows
    return out


def rates(s):
    """What an ordinary match of each format brings now: runs a ball, boundaries a ball, and for T20s a first innings' total."""
    out = {}
    new = s[s.date > str(np.datetime64(s.date.max(), 'D') - 730)]
    for g in GROUP:
        q = new[new.group == g]
        out[g] = {'n': int((s.group == g).sum()), 'rpo': round(float(6 * q.all_r.sum() / q.balls.sum()), 3), 'fours': round(float(q.all_four.sum() / q.balls.sum()), 4),
                  'first': s.date[s.group == g].min(), 'last': s.date[s.group == g].max()}
        w = lean(s[s.group == g].reset_index(drop=True), 'first', False)
        out[g]['batfirst'] = round(float(.5 + w.y.mean()), 3)
        w = lean(s[s.group == g].reset_index(drop=True), 'home', False)
        out[g]['athome'] = round(float(.5 + w.y.mean()), 3)
    q = new[(new.group == 'T20') & ~new.rain & new.whole]
    out['T20']['total'] = round(float(q.i0_r.mean()), 1)
    return out


def main():
    global THIS, RAW
    s = pd.read_parquet(DIR / 'seen.parquet')
    THIS = int(s.date.max()[:4])
    RAW = {g: lean(s[s.group == g].reset_index(drop=True), 'runs', False) for g in GROUP}
    h, check = (json.loads((DATA / f'{k}.json').read_text()) for k in ('settings', 'check'))
    ok = {k for k, v in check['leanings'].items() if v['passed']}
    posts = {t: After(s, t, h[t]) for t in SHOW}
    rows = ground_rows(s, posts, ok)
    ids = [r['id'] for r in rows]
    assert len(ids) == len(set(ids)), 'two grounds share a link'
    countries = {}
    for c in sorted({r['country'] for r in rows}):
        q = s[s.country == c]
        countries[c] = {g: [tenth(v[0]), tenth(NINE * np.sqrt(C[0, 0]))] for g in GROUP if (q.group == g).sum() >= LEAST
                        for v, C in [posts['runs'].at(c, None, g, [day(q.date[q.group == g].max())])]}
    last = lasting(s)
    out = {'meta': {'last': s.date.max(), 'grounds': len(rows), 'matches': len(s), 'recent': THIS - RECENT + 1, 'before': BEFORE, 'rates': rates(s), 'pull': check['totals']['T20']['coef'][1],
                    'miss': check['totals']['T20']['new']['model'][0], 'men': {g: [list(a), list(b)] for g, (a, b) in MEN.items()}},
           'grounds': rows, 'countries': countries, 'lasts': last}
    names = {slug(g): [n, t] for g, n, t in s.drop_duplicates('ground')[['ground', 'name', 'town']].itertuples(index=False)}
    out['others'] = {k: names[k] for v in last.values() for k, *_ in v['pts'] if k not in ids}
    (DATA / 'grounds.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    (DATA / 'men.json').write_text(json.dumps(men(s, posts, ok), ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    for k, v in last.items():
        print(k, len(v['pts']), v['r'])


if __name__ == '__main__':
    main()
