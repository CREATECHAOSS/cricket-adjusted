"""The Collapse page's files, after the look (THE RULES are in collapse.py). Run by hand.

    python scripts/heavy.py --need 1.8 scripts/collapse_page.py balls TEST     # also ODI, T20: .refresh/collapse/page_<fmt>.json
    python scripts/collapse_page.py cards                                      # sides and the unlikeliest Tests since 1877. Light
    python scripts/collapse_page.py join                                       # writes data/collapse/{page,innings}.json
"""
import json
import sys

import numpy as np
import pandas as pd

import collapse as C
import collapse_cards as K
from every_ball import GROUPS, root

SHOW, KS = 14, range(4, 11)
FIRST, THEN = (200, 1000), (40, 10000)          # innings looked at and copies of each: a wide first sift, then fresh copies of the few left


def odds(real, luck):
    """How unlikely each real collapse is. real: (innings, ks) fewest runs or balls for each number of wickets; luck: (copies, innings, ks).
    The steepest of the seven readings is judged against the steepest of the same seven in every copy, so choosing the worst isn't a cheat."""
    n = len(luck)
    out, best = np.zeros(len(real)), np.zeros(len(real), int)
    for i in range(len(real)):
        x = luck[:, i]
        srt = np.sort(x, 0)
        own = np.stack([np.searchsorted(srt[:, j], x[:, j], 'right') for j in range(x.shape[1])], 1) / n
        his = np.array([np.searchsorted(srt[:, j], real[i, j], 'right') for j in range(x.shape[1])]) / n
        best[i] = np.argmin(np.where(real[i] < 1e8, his, 9))
        out[i] = ((own.min(1) <= his[best[i]]).sum() + 1) / (n + 1)
    return out, best


def runs(F):
    """Fewest runs or balls for 4, 5 ... 10 wickets, last axis."""
    F = F.astype('float32')
    return np.stack([np.nan_to_num(np.nanmin(np.where(np.isnan(g := F[..., k - 1:] - F[..., :11 - k]), 1e9, g), -1), nan=1e9) for k in KS], -1)


def balls(g):
    d = C.read(g)
    B = C.Base(d, g)
    B.beta[0] += np.log(d['out'].sum() / np.exp(B.log(d)).sum())
    I = pd.read_parquet(C.WORK / f'innings_{g}.parquet')
    every = np.unique(d['i'])
    F = C.fall_balls(d, every)
    W = runs(F)
    rank = np.stack([np.searchsorted(np.sort(W[:, j]), W[:, j], 'right') / (W[:, j] < 1e8).mean() for j in range(W.shape[1])], 1)
    rank[W > 1e8] = 9
    pick = every[np.argsort(rank.min(1), kind='stable')[:FIRST[0]]]
    for step, (_, n) in enumerate((FIRST, THEN)):
        P = C.Copies(B, d, pick)
        few = 250 if step == 0 else 1000
        fell = np.concatenate([P.play(few, 100 * step + s)[0].reshape(few, len(pick), 10).astype('float32') for s in range(n // few)])
        o, best = odds(W[np.searchsorted(every, pick)], runs(fell))
        if step == 0:
            pick = pick[np.argsort(o, kind='stable')[:THEN[0]]]
    print(g, 'sifted; the last kept is 1 in', round(1 / np.sort(o)[SHOW - 1]), 'files from', I.date.min())
    keep = np.argsort(o, kind='stable')[:SHOW]
    mids = I.loc[pick[keep], 'mid'].tolist()
    raw = pd.concat([pd.read_parquet(root() / 'every_ball' / f'{c}.parquet', filters=[('mid', 'in', mids)]) for c in GROUPS[g]])
    z, out = np.exp(B.log(d)), []
    for j in keep:
        i, r = pick[j], I.loc[pick[j]]
        x = raw[(raw.mid == r.mid) & (raw.inn == r.inn) & (raw.comp == r.comp)].sort_values(['over', 'ball'], kind='stable')
        total = (x.runs + x.extras).cumsum()
        gone = (x.kind != '') & ~x.kind.str.startswith('retired')
        at = (~x.wide).cumsum()
        k = d['i'] == i
        q = np.argsort(d['pos'][k], kind='stable')
        n = KS[best[j]]
        f = F[np.searchsorted(every, i)]
        a = int(np.nanargmin(f[n - 1:] - f[:11 - n]))
        falls = [[int(b), int(t), w, how] for b, t, w, how in zip(at[gone], total[gone], x.out[gone], x.kind[gone])]
        out.append(dict(fmt=g, comp=r.comp, date=str(r.date)[:10], side=r.bat, opp=x.bowl.iloc[0], venue=x.venue.iloc[0], inn=int(r.inn), total=int(total.iloc[-1]), odds=float(o[j]), n=n, first=a,
                        balls=int(f[a + n - 1] - f[a]), runs=falls[a + n - 1][1] - falls[a][1], falls=falls, chance=[int(round(1000 * v)) for v in z[k][q]],
                        luck=[[int(v) for v in c[~np.isnan(c)]] for c in fell[:100, j]]))
        print(g, out[-1]['date'], r.bat, 'v', out[-1]['opp'], n, 'for', out[-1]['runs'], 'in', out[-1]['balls'], 'balls; all', out[-1]['total'], '1 in', round(1 / o[j]))
    (C.WORK / f'page_{g}.json').write_text(json.dumps(out), encoding='utf-8')
    # real against luck on the years nobody had opened, from the model fitted before them
    del d, z, B
    B, b = C.halves(g, 2022, 2027)
    which = np.unique(b['i'])
    P, f = C.Copies(B, b, which), C.fall_balls(b, which)
    k, n = C.FEW[g]
    t = dict(innings=len(which), wickets=k, balls=n, real=int((C.worst(f, k) <= n).sum()))
    level = float(b['out'].sum() / np.exp(B.log(b)).sum())          # wickets fell a little faster in these years than in those the model was fitted on
    for name, up in (('as fitted', 0), ('level', np.log(level))):
        P.fixed += up
        q = [int((C.worst(P.play(1, s)[0], k) <= n).sum()) for s in range(200 if g != 'T20' else 40)]
        t[name] = [round(float(np.mean(q)), 1), *[round(float(v)) for v in np.percentile(q, [2.5, 97.5])]]
    t['faster'] = round(100 * level - 100, 1)
    t['last'] = str(I.date.max())[:10]
    print(t)
    (C.WORK / f'tally_{g}.json').write_text(json.dumps(t))


def cards():
    R, I = K.load('test')
    par = K.fit_on(R, I, (1877, 2024))
    F, Q = K.grid(R, I)
    S = np.concatenate([K.steepest(K.copies(Q, I, *par, 50, s)) <= K.RUNS for s in range(20)])
    got = K.steepest(F) <= K.RUNS
    I['decade'] = I.year // 10 * 10
    sides = []
    for (side, ten), k in I.groupby(['side', 'decade']).indices.items():
        if len(k) >= 20:
            q = S[:, k].sum(1)
            sides.append([side, int(ten), len(k), int(got[k].sum()), round(float(q.mean()), 1), *[int(v) for v in np.percentile(q, [2.5, 97.5])], round(float(min(1, 2 * min((q >= got[k].sum()).mean(), (q <= got[k].sum()).mean()))), 3)])
    q = S.sum(1)
    out = dict(innings=len(I), first=int(I.year.min()), last=str(I.date.max().date()), real=int(got.sum()), luck=round(float(q.mean()), 1), range=[int(v) for v in np.percentile(q, [2.5, 97.5])], sides=sides)
    later = I.year.between(2006, 2024).to_numpy()
    early = K.fit_on(R, I, (1877, 2005))
    q = np.concatenate([(K.steepest(K.copies(Q[np.repeat(later, 10)], I[later].reset_index(drop=True), *early, 100, s)) <= K.RUNS).sum(1) for s in range(20)])
    out['later'] = dict(innings=int(later.sum()), real=int(got[later].sum()), luck=round(float(q.mean()), 1), range=[int(v) for v in np.percentile(q, [2.5, 97.5])], hist=np.histogram(q, np.arange(440, 631, 10))[0].tolist())
    W = runs(F)
    few = np.concatenate([runs(K.copies(Q, I, *par, 50, 900 + s)) for s in range(8)])
    p = np.where(W < 1e8, (few <= W).mean(0), 9).min(1)
    pick = np.sort(np.argsort(p)[:200])
    k = np.zeros(len(I), bool); k[pick] = True
    J, q = I[k].reset_index(drop=True), Q[np.repeat(k, 10)]
    o, best = odds(W[pick], np.concatenate([runs(K.copies(q, J, *par, 5000, 50 + s)) for s in range(6)]))
    top = np.argsort(o)[:12]
    J2, q2 = J.iloc[top].reset_index(drop=True), pd.concat([q.iloc[10 * t:10 * t + 10] for t in top])
    o2, best = odds(W[pick[top]], np.concatenate([runs(K.copies(q2, J2, *par, 50000, 500 + s)) for s in range(8)]))
    out['worst'] = []
    for j in np.argsort(o2):
        r, n = J2.iloc[j], KS[best[j]]
        f = F[pick[top[j]]]
        a = int(np.nanargmin(f[n - 1:] - f[:11 - n]))
        out['worst'].append([str(r.date.date()), r.side, r.opp, int(r.total), int(r.down), n, int(f[a + n - 1] - f[a]), int(f[a]), a + 1, int(f[a + n - 1]), a + n, float(f'{o2[j]:.3g}')])
        print(out['worst'][-1], '1 in', round(1 / o2[j]))
    print({k: v for k, v in out.items() if k not in ('worst', 'sides')})
    print('side-decades', len(sides), 'under .05:', [s for s in sides if s[-1] < .05], '\\n', [s for s in sides if s[0] in ('England', 'Pakistan')])
    (C.WORK / 'cards.json').write_text(json.dumps(out), encoding='utf-8')


def picture(page):
    """data/home/collapse.svg: luck's counts as bars, the real count as a line."""
    h = page['later']['hist']
    at = [(i, n) for i, n in enumerate(h) if n]
    lo, w = at[0][0], 760 / (at[-1][0] - at[0][0] + 1)
    bars = ''.join(f'<rect x="{100 + (i - lo) * w + 3:.1f}" y="{450 - 300 * n / max(h):.1f}" width="{w - 6:.1f}" height="{300 * n / max(h):.1f}" rx="4" fill="#3b4f82"/>' for i, n in at)
    x = 100 + (page['later']['real'] - 440 - 10 * lo) / 10 * w
    (C.DEST.parent / 'home' / 'collapse.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs>'
        f'<rect width="960" height="540" fill="url(#g)"/>{bars}<path d="M{x:.0f} 112V450" stroke="#ffc24b" stroke-width="7"/><text x="{x:.0f}" y="92" font-size="28" fill="#ffc24b" text-anchor="middle">Really happened</text><text x="100" y="494" font-size="28" fill="#b9c6e4">Collapses, by luck alone</text></svg>\n', encoding='utf-8', newline='\n')


def join():
    page = json.loads((C.WORK / 'cards.json').read_text(encoding='utf-8'))
    page['tally'] = {g: json.loads((C.WORK / f'tally_{g}.json').read_text()) for g in GROUPS}
    page['through'] = min(json.loads((C.WORK / f'tally_{g}.json').read_text())['last'] for g in GROUPS)
    picture(page)
    show = sum((json.loads((C.WORK / f'page_{g}.json').read_text(encoding='utf-8')) for g in GROUPS), [])
    for g, t in page['tally'].items():          # innings rarer than 1 in 1,000, and how many luck gives. Every list above runs past that
        t['files'] = len(pd.read_parquet(C.WORK / f'innings_{g}.parquet'))
        t['rare'] = sum(c['odds'] <= .001 for c in show if c['fmt'] == g)
    show = [c for c in show if c['odds'] < 1 / 200]
    for name, v in (('page', page), ('innings', show)):
        (C.DEST / f'{name}.json').write_text(json.dumps(v, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
        print(name, (C.DEST / f'{name}.json').stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    globals()[sys.argv[1]](*sys.argv[2:])
