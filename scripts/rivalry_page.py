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
import player_links                                                                            # noqa: E402
import rivalry_model as M                                                                      # noqa: E402
from one_cricket import codes, phase                                                           # noqa: E402

ROOT, DEST, WORK, FMT = M.ROOT, M.DEST, M.WORK, M.FMT
SHARE = .8                                    # of a career that must be ball by ball for the balls to speak for it
LEAST = dict(TEST=(10, 600), ODI=(10, 300), T20=(120, 120))     # to be on the page: times out (T20: balls faced), balls bowled
MET = dict(TEST=30, ODI=24, T20=24)           # balls between two men for their record to be kept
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


def passed(f):
    """What the test allows: which counts use both men, and which add hand against kind."""
    c = json.loads((DEST / 'check.json').read_text(encoding='utf-8'))
    return {w: c[f'{FMT[f]} {w}']['passed'] for w in M.WHAT}


def fit(f):
    """Career ratings by the tested model, each count with the steps it passed. Where two men didn't beat the batter alone, the bowler is left out."""
    x, ids = pairs(f)
    hand, kind = M.men(ids)
    S, n, ok, out = json.loads((DEST / 'settings.json').read_text(encoding='utf-8')), len(ids), passed(f), {}
    c, size = M.codes_of(x, hand, kind), dict(bat=n, bowl=n, table=18, family=3 * n, side=3 * n)
    for what, k in (('wickets', 'w'), ('runs', 'r')):
        s = S[f'{FMT[f]} {what}']
        parts = ['bat'] + ['bowl'] * ok[what]['both'] + ['table', 'family', 'side'] * ok[what]['kind']
        pull = dict(bat=s['bat'], bowl=s['bowl'], table=30 if what == 'wickets' else 300, family=s['family'], side=s['side'])
        o, e = x['o' + k].astype(float), x['e' + k].astype(float)
        eff, lin = M.turns(o, e, [(c[p], size[p], pull[p]) for p in parts], 30)
        go = sum(q[c[p]] for q, p in zip(eff, parts))
        r = {p: q for p, q in zip(parts, eff)}
        r['level'] = float(np.log(o.sum() / (e * np.exp(go)).sum()) + np.log(e.sum() / o.sum()))
        # what each pair should have made, with their own meetings kept out of both men's ratings
        # the table's own average goes into the level, so that a cell says how a match-up differs from the usual mix. level: [hand or kind not on file, both known]
        shift = 0.
        if 'table' in r:
            mass = np.bincount(c['table'], lin, size['table'])[1:]
            shift = float((mass * r['table'][1:]).sum() / mass.sum())
            t, m = np.r_[0, r['table'][1:] - shift].reshape(3, 6), np.r_[0, mass].reshape(3, 6)
            for _ in range(20):                                              # what every left-hander, or every off-spinner, shares belongs to the man; only the meeting of the two stays
                for ax, key in ((1, 'hands'), (0, 'kinds')):
                    share = (t * m).sum(ax) / np.maximum(m.sum(ax), 1)
                    r[key] = r.get(key, 0) + share
                    t = np.where(m > 0, t - np.expand_dims(share, ax), 0)
            r['table'] = t.ravel()
            r['bat_all'], r['bowl_all'] = r['bat'] + r['hands'][hand], r['bowl'] + r['kinds'][kind]
        else:
            r['bat_all'] = r['bat']
            if 'bowl' in r:
                r['bowl_all'] = r['bowl']
        r['level'] = [r['level'], r['level'] + shift]
        r['lin'], r['saw'] = lin, {p: np.bincount(c[p], lin, size[p]) for p in parts}
        away = lin.copy()
        for p in ('bat', 'bowl'):
            if p in r:
                q, O, E = c[p], np.bincount(c[p], o, size[p]), r['saw'][p] / np.exp(r[p])
                own = lin / np.exp(r[p][q])
                away *= np.exp(np.log((O[q] - o + pull[p]) / (E[q] - own + pull[p])) - r[p][q])
        r.update(away=away, pull=pull, scatter=s['wide']['scatter'], wide=s['wide']['wide'], o=o)
        out[what] = r
    return x, ids, hand, kind, c, out


def held(f):
    """T20 runs: the ranges held too rarely in 2019-2026, so they are widened until they hold (the rule)."""
    hand, kind = M.men(np.load(WORK / 'cut2019.npz')['ids'])
    S, out = json.loads((DEST / 'settings.json').read_text(encoding='utf-8')), {}
    for what in M.WHAT:
        s = S[f'{FMT[f]} {what}']
        w = s['wide']['wide']
        if not passed(f)[what]['ranges']:
            y = M.yearly([(*M.read(c, f, what), s) for c in M.FINAL], hand, kind)
            while M.inside(y, what, s['wide']['scatter'], w) < .8 and w < 4:
                w = round(w + .1, 2)
        out[what] = w
    return out


def regress(y, X, w):
    A = np.stack([np.ones(len(y)), *X], 1)
    b = np.linalg.solve((A * w[:, None]).T @ A, (A * w[:, None]).T @ y)
    left = y - A @ b
    return b, float((w * left**2).sum() / w.sum())


def page():
    tie, names, hands, kinds, files, sides = people()
    told = {}
    for f, F in enumerate(FMT):
        x, ids, hand, kind, c, R = fit(f)
        wide = held(f)
        n, pid = len(ids), [tie.get(i, 'c:' + str(i)) for i in ids]
        short = short_names()
        z = np.load(WORK / 'all.npz')
        got = {}
        lo, hi = np.full(n, 9999), np.zeros(n, int)
        for k in ('i', 'j'):
            np.minimum.at(lo, x[k], x['y0']); np.maximum.at(hi, x[k], x['y1'])
        nb, nw = np.bincount(x['i'], x['n'], n), np.bincount(x['j'], x['n'], n)
        outs, wkts = np.bincount(x['i'], x['ow'], n), np.bincount(x['j'], x['ow'], n)

        # the widening chosen on pairs' years is mostly about luck, so a rating's own doubt is never narrowed by it: max(1, wide)
        def rate(part, q):
            """[wicket rate, its doubt, run rate, its doubt, and against each kind or hand] in logs, for man q."""
            row = []
            for what in M.WHAT:
                r, extra = R[what], {'bat': 'family', 'bowl': 'side'}[part]
                if part not in r:                      # left out by the test, but bowlers still differ: the spread the pull implies is doubt
                    row += [0., np.sqrt(r['scatter'] * max(1, wide[what]) / r['pull'][part]), 0., 0.]
                    continue
                v = r['scatter'] * max(1, wide[what]) / (r['saw'][part][q] + r['pull'][part])
                row += [r[part + '_all'][q], np.sqrt(v), *((r[extra][3 * q + 1], r[extra][3 * q + 2]) if extra in r else (0., 0.))]
            return row

        if f < 2:
            d, g, y0, y1, level = cards(f)
            at = {p: k for k, p in enumerate(d['player_ids'])}
            back = {}
            for q, p in enumerate(pid):
                if p in at:
                    back[at[p]] = q
            both_b = [(k, q) for k, q in back.items() if y0[k] >= 2003 and g['outs'][k] >= 40 and outs[q] >= SHARE * g['outs'][k]]
            both_w = [(k, q) for k, q in back.items() if y0[k] >= 2003 and g['ww'][k] >= 40 and nw[q] >= SHARE * g['wb'][k]]
            A = np.log((g['outs'] + PAST) / (g['xouts'] + PAST))
            P = np.log((g['known'] + 100) / (g['xruns'] + 100))
            Xw, Xr = np.log((g['ww'] + PAST) / (g['xw'] + PAST)), np.log((g['wr'] + 200) / (g['xr'] + 200))
            kb, qb, kw, qw = (np.array(v) for v in (*zip(*both_b), *zip(*both_w)))
            maps = dict(bw=regress(R['wickets']['bat_all'][qb], [A[kb], P[kb]], g['outs'][kb]), br=regress(R['runs']['bat_all'][qb], [A[kb], P[kb]], g['outs'][kb]),
                        bw0=regress(R['wickets']['bat_all'][qb], [A[kb]], g['outs'][kb]), br0=regress(R['runs']['bat_all'][qb], [A[kb]], g['outs'][kb]),
                        wr=regress(R['runs']['bowl_all'][qw], [Xr[kw]], g['ww'][kw]))
            if 'bowl' in R['wickets']:
                maps['ww'] = regress(R['wickets']['bowl_all'][qw], [Xw[kw]], g['ww'][kw])

            def doubt(what, part, events, miss):
                """What the tested model would doubt after that much cricket, and how far scorecards miss on top."""
                r = R[what]
                return float(np.sqrt(r['scatter'] * max(1, wide[what]) / (events + r['pull'][part]) + miss))

            told[F] = dict(both=[len(kb), len(kw)], miss={k: round(v[1]**.5, 3) for k, v in maps.items()}, slope={k: [round(float(t), 3) for t in v[0]] for k, v in maps.items()})

            def card(part, k):
                if part == 'bat':
                    seen = g['known'][k] >= .5 * g['runs'][k] and g['faced'][k] >= 200
                    V = [A[k], P[k]] if seen else [A[k]]
                    q, many = ('bw', 'br') if seen else ('bw0', 'br0'), (g['outs'][k], g['runs'][k])
                else:
                    V, q, many = None, ('ww', 'wr'), (g['ww'][k], g['wr'][k])
                row = []
                for key, what, events in zip(q, M.WHAT, many):
                    if key not in maps:
                        row += [0., float(np.sqrt(R[what]['scatter'] * max(1, wide[what]) / R[what]['pull'][part])), 0., 0.]
                        continue
                    b, v = maps[key]
                    z_ = V if part == 'bat' else [Xw[k] if key == 'ww' else Xr[k]]
                    row += [float(b[0] + np.dot(b[1:], z_)), doubt(what, part, events, v), 0., 0.]
                return row, (0 if part == 'bowl' or seen else 2)

        men, index, taken = [], {}, set()
        everyone = {p: (None, q) for q, p in enumerate(pid)}
        if f < 2:
            for p, k in at.items():
                everyone[p] = (k, everyone.get(p, (None, None))[1])
        need = LEAST[F]
        for p, (k, q) in everyone.items():
            parts = []
            for part, big in (('bat', need[0]), ('bowl', need[1])):
                a = 0 if q is None else (nb[q] if f == 2 else outs[q]) if part == 'bat' else nw[q]
                b = 0 if k is None else g['outs'][k] if part == 'bat' else g['wb'][k]
                if max(a, b) < big:
                    parts.append(0)
                elif a >= SHARE * b:
                    parts.append([*(int(round(1000 * v)) for v in rate(part, q)), 0])
                else:
                    row, src = card(part, k)
                    parts.append([*(int(round(1000 * v)) for v in row), max(1, src)])     # 1 from scorecards, 2 with his pace guessed
            if parts == [0, 0]:
                continue
            name, slug = files.get(p, (d['players'][k] if k is not None else short.get(ids[q], names.get(p) or p), 0))
            a, b = min([y0[k]] * (k is not None) + [lo[q]] * (q is not None)), max([y1[k]] * (k is not None) + [hi[q]] * (q is not None))
            h = hands.get(p) or (int(hand[q]) if q is not None else 0)
            w = (int(kind[q]) if q is not None else 0) or kinds.get(p, 0)
            if q is not None:
                index[q] = len(men)
            if not slug:                                                     # no page in The Player File: an address of his own, marked by the ~
                slug = '~' + player_links.slug_of(name)
                while slug in taken:
                    slug += '-2'
            taken.add(slug)
            men.append([name, slug, sides.get(slug, 0), int(a), int(b), h, w, *parts])
        # the year's level: wickets to bowlers and runs off the bat, a ball
        if f < 2:
            ys = sorted(level)
            on = [t for t in range(3, 27) if z['yn'][3 * t + f] > 0]
            fix = [sum(z['y' + k][3 * t + f] for t in on) / sum(z['yn'][3 * t + f] * level[2000 + t][u] for t in on) for u, k in enumerate('wr')]
            years = [[y, round(level[y][0] * fix[0], 6), round(level[y][1] * fix[1], 5)] for y in ys]
        else:
            years = [[2000 + t, round(float(z['yw'][3 * t + 2] / z['yn'][3 * t + 2]), 6), round(float(z['yr'][3 * t + 2] / z['yn'][3 * t + 2]), 5)] for t in range(6, 27)]
        met = defaultdict(list)
        for r in np.flatnonzero(x['n'] >= MET[F]):
            i, j = index.get(int(x['i'][r])), index.get(int(x['j'][r]))
            if i is not None and j is not None and men[i][7] and men[j][8]:
                met[i].append([j, int(x['n'][r]), int(x['or'][r]), int(x['ow'][r]), int(x['matches'][r]), int(x['y0'][r]), int(x['y1'][r]),
                               round(float(R['wickets']['away'][r]), 1), int(round(R['runs']['away'][r]))])
        out = dict(level={w: [round(v, 4) for v in R[w]['level']] for w in M.WHAT}, scatter={w: R[w]['scatter'] for w in M.WHAT}, wide=wide,
                   table={w: [[round(float(R[w]['table'][h * 6 + b]), 3) if 'table' in R[w] and b else 0 for b in range(6)] for h in range(3)] for w in M.WHAT}, least=MET[F], years=years, men=men)
        write(f'{F}.json', out, 'men')
        write(f'met-{F}.json', {str(k): v for k, v in met.items()})
        told.setdefault(F, {})['men'] = len(men)
        print(F, len(men), 'men', sum(map(len, met.values())), 'pairs', *((DEST / t).stat().st_size // 1024 for t in (f'{F}.json', f'met-{F}.json')), told[F], wide, flush=True)
    b = np.load(WORK / 'balls.npz')
    told['last'] = str(np.datetime64('2000-01-01') + int(b['day'].max()))
    (DEST / 'made.json').write_text(json.dumps(told, indent=1), encoding='utf-8')


FAMOUS = [('TEST', 'David Warner', 'Stuart Broad'), ('TEST', 'Virat Kohli', 'James Anderson'), ('ODI', 'Rohit Sharma', 'Trent Boult'), ('T20', 'Virat Kohli', 'Sandeep Sharma'),
          ('TEST', 'Cheteshwar Pujara', 'Nathan Lyon'), ('TEST', 'Joe Root', 'Pat Cummins'), ('TEST', 'Joe Root', 'Jasprit Bumrah'), ('TEST', 'Virat Kohli', 'Nathan Lyon')]


def upper(k, mu):
    """Chance of k or more when mu are expected."""
    from scipy.stats import poisson
    return poisson.sf(k - 1, mu)


def found():
    """data/rivalry/found.json. Told after the test and not part of it: the test itself is check.json."""
    out = {}
    # 1. What happened next. At each 1 January, 2011-2026: pairs where he had got him out at least 4 times and at least twice as often as the two records say.
    for f, F in enumerate(FMT):
        S = json.loads((DEST / 'settings.json').read_text(encoding='utf-8'))
        tell = {}
        for what, few, times in (('wickets', 4, 2.), ('runs', 100, 1.4)):
            s, rows = S[f'{F} {what}'], []
            for cut in (*M.CHOOSE, *M.FINAL):
                past, now = M.read(cut, f, what)
                z = np.load(WORK / f'cut{cut}.npz')
                hand, kind = M.men(z['ids'])
                n = len(hand)
                c, size = M.codes_of(past, hand, kind), dict(bat=n, bowl=n, table=18, family=3 * n, side=3 * n)
                pull = dict(bat=s['bat'], bowl=s['bowl'], table=30 if what == 'wickets' else 300, family=s['family'], side=s['side'])
                _, lin = M.turns(past['o'], past['e'], [(c[p], size[p], pull[p]) for p in size])
                u, inv = np.unique(past['i'].astype('int64') * n + past['j'], return_inverse=True)
                o, mu, nb = np.bincount(inv, past['o']), np.bincount(inv, lin), np.bincount(inv, past['n'])
                pick = (o >= few) & (o >= times * mu) if what == 'wickets' else (nb >= few) & (o >= times * mu)
                g = M.forecast(past, now, s, hand, kind, ('kind',))['kind']
                key = now['i'].astype('int64') * n + now['j']
                w, back = np.unique(key, return_inverse=True)
                no, ng, nn = np.bincount(back, now['o']), np.bincount(back, g), np.bincount(back, now['n'])
                at = np.minimum(np.searchsorted(u, w), len(u) - 1)
                on = (u[at] == w) & pick[at]
                rows += [(int(w[q]), o[at[q]], mu[at[q]], no[q], ng[q], nn[q]) for q in np.flatnonzero(on)]
            if len(rows) < 30:
                continue                                   # too few to say anything
            r = np.array(rows, float)
            men, inv = np.unique(r[:, 0], return_inverse=True)
            rng, sums = np.random.default_rng(1), np.stack([np.bincount(inv, r[:, k]) for k in (1, 2, 3, 4)], 1)
            draws = [sums[rng.integers(0, len(men), len(men))].sum(0) for _ in range(4000)]
            after = np.quantile([d[2] / d[3] for d in draws], [.025, .975])
            tell[what] = dict(pairs=len(men), balls=int(r[:, 5].sum()), before=round(float(r[:, 1].sum() / r[:, 2].sum()), 2), after=round(float(r[:, 3].sum() / r[:, 4].sum()), 2),
                              low=round(float(after[0]), 2), high=round(float(after[1]), 2), got=int(r[:, 3].sum()), due=round(float(r[:, 4].sum()), 1))
        out[F] = dict(next=tell)
        print(F, tell, flush=True)
    # 2. The famous ones, from the page's own files, and the unlikeliest of all in each format.
    famous = []
    for F in FMT:
        d, met = (json.loads((DEST / f'{t}{F}.json').read_text(encoding='utf-8')) for t in ('', 'met-'))
        rows = [(float(upper(r[3], max(r[7], .1))), d['men'][int(i)][0], d['men'][r[0]][0], r) for i, rs in met.items() for r in rs]
        rows.sort(key=lambda t: t[0])
        out[F]['top'] = [dict(bat=b, bowl=w, balls=r[1], runs=r[2], out=r[3], due=r[7], runs_due=r[8], years=r[5:7]) for p, b, w, r in rows[:8]]
        for g, b, w in FAMOUS:
            for p, b2, w2, r in rows:
                if (g, b, w) == (F, b2, w2):
                    famous.append(dict(fmt=F, bat=b, bowl=w, balls=r[1], runs=r[2], out=r[3], due=r[7], runs_due=r[8], years=r[5:7]))
    out['famous'], out['before_balls'] = famous, [shares('Mike Atherton', 'Glenn McGrath', 19)]
    write('found.json', out)
    print(json.dumps(out['famous'], indent=0), out['before_balls'], [out[F]['top'][:4] for F in FMT])


def shares(bat, bowl, books):
    """A pair from before ball-by-ball, by sharing out: in each Test, the times he was out to a bowler, by the share of the side's wickets that went to this one.
    books: how many times he really got him, which our scorecards don't say."""
    d = json.loads((ROOT / 'data/tests/hist_tests_box.json').read_text(encoding='utf-8'))
    bc, wc = {k: i for i, k in enumerate(d['bat_cols'])}, {k: i for i, k in enumerate(d['bowl_cols'])}
    who = lambda n: next(i for i, p in enumerate(d['players']) if p == n or plain(p) == plain(n))
    a, b = who(bat), who(bowl)
    due = tests = outs = balls = 0
    for r in d['bat']:
        if r[bc['p']] != a:
            continue
        side = [w for w in d['bowl'] if w[wc['m']] == r[bc['m']] and w[wc['o']] == r[bc['t']]]
        his = [w for w in side if w[wc['p']] == b]
        if his and r[bc['outs']]:
            all_, his_ = sum(w[wc['wkts']] for w in side), his[0][wc['wkts']]
            due += r[bc['outs']] * his_ / max(all_, 1)
            outs += r[bc['outs']]
            tests += 1
    return dict(bat=bat, bowl=bowl, tests=tests, outs=outs, books=books, due=round(due, 1))


def plain(n):
    return n.lower().replace('mike', 'michael').replace('.', '')


def short_names():
    """The name on most balls for each Cricsheet id."""
    import pandas as pd
    from every_ball import root
    out = {}
    for f in sorted((root() / 'every_ball').glob('*.parquet')):
        d = pd.read_parquet(f, columns=['striker_id', 'striker', 'bowler_id', 'bowler'])
        for a, b in (('striker_id', 'striker'), ('bowler_id', 'bowler')):
            q = d[[a, b]].drop_duplicates(a)
            out.update(zip(q[a], q[b]))
    return out


def write(name, d, lines=None):
    s = json.dumps(d, ensure_ascii=False, separators=(',', ':'), default=lambda v: v.item())
    if lines:
        s = s.replace(f'"{lines}":[[', f'"{lines}":[\n[').replace('],["', '],\n["')
    (DEST / name).write_text(s + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    {'balls': balls, 'page': page, 'found': lambda: found()}[sys.argv[1]]()
