"""The Rivalry Engine's page: every man's rating in each format, the real head-to-heads, and the famous ones. data/rivalry/TEST.json, ODI.json, T20.json, found.json

    python scripts/heavy.py --need 2.5 scripts/rivalry_page.py balls     # par over every ball, and each pair's record -> .refresh/rivalry/all.npz
    python scripts/heavy.py --need 1.5 scripts/rivalry_page.py page      # ratings and records for the page
    python scripts/heavy.py --need 1.5 scripts/rivalry_page.py found     # what became of the bunnies, and the famous ones

A man is measured over his whole career in that format against his own time, and set in the year the reader picks: a master of 1935 is put as far above
the ordinary Test batter of that year as he was above the ordinary one of his own. Whether ordinary men have got better can't be known (era_ladder.py).
Where our balls cover four fifths of his career his rating comes from balls, by the tested model (rivalry_model.py). Otherwise it comes from scorecards:
his average, and his pace where balls were written down, against the other men in the same matches. How far scorecards miss is measured on the men who
have both, and that miss is added to his range. Where nobody wrote down his balls his pace is a guess from men with his average, and the range says so."""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import rivalry_model as M                                                                      # noqa: E402
from one_cricket import codes, phase                                                           # noqa: E402

ROOT, DEST, WORK, FMT = M.ROOT, M.DEST, M.WORK, M.FMT
SHARE = .8                                    # of a career that must be ball by ball for the balls to speak for it
LEAST = dict(TEST=(10, 600), ODI=(10, 300), T20=(120, 120))     # to be on the page: times out (T20: balls faced), balls bowled
MET = dict(TEST=30, ODI=18, T20=12)           # balls between two men for their record to be kept
PAST = 5                                      # pull on scorecard rates, in outs or wickets


def balls():
    """Par knowing the format, competition, innings, over, how long he has been in, season and ground: not wickets down, so a tail-ender is rated as one."""
    d, ids = M.load()
    t = d['task']
    ob = np.where(t == 0, np.minimum(d['over'] // 10, 12), np.where(t == 1, d['over'] // 5, d['over'] // 2))
    d['c_sit'], d['c_bf'] = codes(d['fmt'], d['inn'], ob), codes(d['fmt'], np.digitize(d['bf'], [5, 15, 30, 60, 120]))
    d['c_phase'], d['c_venue'], d['c_came'] = codes(t, phase(d)), codes(t == 0, d['venue']), codes(d['fmt'])
    d['c_bat'], d['c_bowl'] = codes(t, d['bat']), codes(t, d['bowl'])
    n, pair = len(ids), None
    pair = d['fmt'].astype('int64') * n * n + d['bat'].astype('int64') * n + d['bowl']
    u, inv = np.unique(pair, return_inverse=True)
    out = dict(ids=ids, f=(u // (n * n)).astype('int8'), i=(u // n % n).astype('int32'), j=(u % n).astype('int32'), n=np.bincount(inv).astype('int32'))
    mt, _ = codes(inv.astype('int64'), d['match'])
    first = np.unique(mt, return_index=True)[1]
    out['matches'] = np.bincount(inv[first], minlength=len(u)).astype('int32')
    lo, hi = np.full(len(u), 9999, 'int16'), np.zeros(len(u), 'int16')
    np.minimum.at(lo, inv, d['year']); np.maximum.at(hi, inv, d['year'])
    out['y0'], out['y1'] = lo, hi
    for k in ('over', 'down', 'bf', 'inn', 'came', 'day', 'venue'):
        d.pop(k, None)
    yf = (d['year'].astype('int64') - 2000) * 3 + d['fmt']
    out['yn'] = np.bincount(yf, minlength=90)
    for k, y, big in (('w', d['wkt'].astype('float32'), False), ('r', d['runs'].astype('float32'), True)):
        e = M.par(d, 9999, y, big)
        out['o' + k], out['e' + k], out['y' + k] = np.bincount(inv, y).astype('float32'), np.bincount(inv, e).astype('float32'), np.bincount(yf, y, 90)
    np.savez(WORK / 'all.npz', **out)
    print(len(u), 'pairs')


def pairs(f):
    z = np.load(WORK / 'all.npz')
    on = z['f'] == f
    return {k: z[k][on] for k in ('i', 'j', 'n', 'matches', 'y0', 'y1', 'ow', 'ew', 'or', 'er')}, z['ids']


def ratings(f, kinds):
    """The tested model over whole careers. kinds: which counts take the kind-of-bowling step. For each count: base, and each part's effects and events."""
    x, ids = pairs(f)
    hand, kind = M.men(ids)
    S, n, out = json.loads((DEST / 'settings.json').read_text(encoding='utf-8')), len(ids), {}
    for what, k in (('wickets', 'w'), ('runs', 'r')):
        s, c = S[f'{FMT[f]} {what}'], M.codes_of(x, hand, kind)
        o, e = x['o' + k].astype(float), x['e' + k].astype(float)
        parts = ['bat', 'bowl'] + (['table', 'family', 'side'] if what in kinds else [])
        size, pull = dict(bat=n, bowl=n, table=18, family=3 * n, side=3 * n), dict(bat=s['bat'], bowl=s['bowl'], table=30 if what == 'wickets' else 300, family=s['family'], side=s['side'])
        eff, lin = M.turns(o, e, [(c[p], size[p], pull[p]) for p in parts], 30)
        mean = np.log(o.sum() / (e * np.exp(sum(q[c[p]] for q, p in zip(eff, parts)))).sum())       # the ordinary pair's level, so that all pairs together make what happened
        out[what] = dict(level=float(mean + np.log(e.sum() / o.sum())), lin=lin, pull=pull, set=s, **{p: q for p, q in zip(parts, eff)},
                         saw={p: np.bincount(c[p], lin, size[p]) for p in parts})
    return x, ids, hand, kind, out


def cards(f):
    """Scorecard rates for Tests since 1877 and ODIs since 1971. {id: figures}, and each year's wickets and runs a ball."""
    d = json.loads((ROOT / 'data' / ('tests/hist_tests_box.json' if f == 0 else 'white-ball/hist_odi_box.json')).read_text(encoding='utf-8'))
    bc, wc = {k: i for i, k in enumerate(d['bat_cols'])}, {k: i for i, k in enumerate(d['bowl_cols'])}
    year = [int(str(m[1])[:4]) for m in d['matches']]
    B, W, nm = d['bat'], d['bowl'], len(d['matches'])
    g = lambda rows, c, k: np.array([r[c[k]] or 0 for r in rows], float)
    bp, bm, wp, wm = (np.array([r[c[k]] for r in rows]) for rows, c, k in ((B, bc, 'p'), (B, bc, 'm'), (W, wc, 'p'), (W, wc, 'm')))
    runs, faced, outs, wb, wr, ww = g(B, bc, 'runs'), g(B, bc, 'balls'), g(B, bc, 'outs'), g(W, wc, 'balls'), g(W, wc, 'conc'), g(W, wc, 'wkts')
    tb, tr, tw = (np.bincount(wm, v, nm) for v in (wb, wr, ww))
    y = np.array(year)
    level = {}
    for a in range(y.min(), y.max() + 1):                                    # a year with little cricket borrows from those beside it
        for wide in range(0, 9):
            on = abs(y - a) <= wide
            if tb[on].sum() >= 20000:
                break
        level[a] = (tw[on].sum() / tb[on].sum(), tr[on].sum() / tb[on].sum())
    each, rate = np.array([level[a] for a in y]), {}
    # the others in his match, steadied by the year
    par = (g(B, bc, 'oR') + 5 * each[bm, 1] / each[bm, 0]) / (g(B, bc, 'oO') + 5)
    pace = (tr[bm] + 300 * each[bm, 1]) / (tb[bm] + 300)
    ow, orr = ((t[wm] - v + 300 * each[wm, q]) / (tb[wm] - wb + 300) for t, v, q in ((tw, ww, 0), (tr, wr, 1)))
    n = len(d['players'])
    known = faced > 0
    s = lambda p, v: np.bincount(p, v, n)
    fig = dict(outs=s(bp, outs), xouts=s(bp, runs / par), runs=s(bp, runs), known=s(bp, runs * known), faced=s(bp, faced), xruns=s(bp, faced * pace),
               wb=s(wp, wb), ww=s(wp, ww), xw=s(wp, wb * ow), wr=s(wp, wr), xr=s(wp, wb * orr))
    lo, hi = np.full(n, 9999), np.zeros(n, int)
    for p, m in ((bp, bm), (wp, wm)):
        np.minimum.at(lo, p, y[m]); np.maximum.at(hi, p, y[m])
    return d, fig, lo, hi, level


def people():
    """Our id for each Cricsheet id, and each id's name, hand, address in The Player File and side."""
    import pandas as pd
    P = pd.read_parquet(ROOT / '.refresh/selectors/people.parquet')
    tie = {c: p for c, p in zip(P.cs, P.pid) if isinstance(c, str)}
    hand = {p: 1 if 'left' in b.lower() else 2 for p, b in zip(P.pid, P.bats) if isinstance(b, str)}
    from ask_data import kind_of
    five = {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 4}
    kind = {p: five.get(kind_of(s), 0) for p, s in zip(P.pid, P['bowls']) if isinstance(s, str)}
    files = {}
    for f in (ROOT / 'data/player').glob('??.json'):
        for slug, r in json.loads(f.read_text(encoding='utf-8')).items():
            files[r['id']] = (r['n'], slug)
    side = {r[1]: r[2] for r in json.loads((ROOT / 'data/player/index.json').read_text(encoding='utf-8'))}
    return tie, dict(zip(P.pid, P.name)), hand, kind, files, side
