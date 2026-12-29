"""The Record Book: which cricket records were bound to happen, which were freaks, and which fall next? Uses scripts/records_gen.py.

THE RULES, committed on 28 December 2026 before any later date was opened. The design was chosen on Tests at the end of 1950, 1960, 1970, 1976 and
1986 and ODIs at the end of 1986. The later dates, looked at ONCE: the ten years after the end of 1996, 2006 and 2016 in Tests and ODIs, and after
2016 in T20Is and the IPL (one date each). Everything is refitted with matches up to the date only. A record "falls" if its number is beaten, by
anybody, the holder included; a level is not a fall. Records that can't be beaten (ten wickets in an innings) aren't asked.

A. The forecasts. Three rivals: how often the record fell in the last thirty years; matches to come over all matches; and an exponential tail through
   the best twenty men. The forecasts go on a page only if
   1. over all the questions the average log-loss is lower than each rival's;
   2. drawing the eight date-and-format blocks again, the lead over each rival is above nothing in at least 97.5% of 10,000 draws (the records of one
      date rest on the same few players, so the block is the unit, and there are only eight);
   3. leaving out any one block, it still leads each rival;
   4. how far the records went (pinball loss at 10%, 50% and 90%, on the log scale) is forecast better than by each rival;
   5. honest: the number that fell is between 0.75 and 1.33 of the number it said, and the 80% ranges held 65% to 95% of the time.
   Then a format is shown only if its own loss is below each rival's at its own dates.
B. The replays of all history (each format from its first match, 2,000 times). How freakish a record is gets shown only if the replays look like
   real cricket away from the record itself: the real tenth-best man on that list must lie between the 1st and 99th percentile of the replays' tenth
   best. A format is shown only if at least half its records pass.
Said in advance: the later years weren't wholly unseen. While the generator was being shaped, its replays of all history were set beside the real
records as they stand in 2026, and three things were changed (levels lean downwards, men rest in crowded years, a bowler's overs are limited in the
short game). No forecast from a later date, and no tenth-best man, had been looked at. T20I and IPL year totals for bowlers were already known to run high.
If A fails there are no forecasts; if both fail there is no page. Anything changed after this is listed in CHANGES.

    python scripts/heavy.py --need 1.5 scripts/records.py dev            # early dates only: what the design was chosen on
    python scripts/heavy.py --need 1.5 scripts/records.py block test 1996   # one later date, saved without a word printed
    python scripts/heavy.py --need 1.5 scripts/records.py final          # the verdict on A. Looked at ONCE
    python scripts/heavy.py --need 1.5 scripts/records.py history test   # B, one format
    python scripts/heavy.py --need 1.5 scripts/records.py now test       # today's forecast, one format
    python scripts/heavy.py --need 1 scripts/records.py page             # data/records/records.json
"""
import json
import sys
from pathlib import Path

import numpy as np

from records_gen import KEYS, Fit, data, forward, nth, real, replay

DEST = Path(__file__).resolve().parent.parent / 'data' / 'records'
YEARS = 10
DEV = dict(test=(1950, 1960, 1970, 1976, 1986), odi=(1986,))
ASK = dict(test=[k for k in KEYS], odi=[k for k in KEYS if k not in ('mruns', 'mwickets')], t20i=[k for k in KEYS if k not in ('mruns', 'mwickets', 'doubles')], ipl=[k for k in KEYS if k not in ('mruns', 'mwickets', 'doubles')])
CAP = dict(spell=10, mwickets=20)
SIMS = 1000
LATER = [(f, c) for f in ('test', 'odi') for c in (1996, 2006, 2016)] + [('t20i', 2016), ('ipl', 2016)]
WORK = DEST.parent.parent / '.refresh' / 'records'
CHANGES = []


def values(d, cut):
    """Every man's (or innings', or year's) number for each record, best first, one a man: what the extreme-value rival works from."""
    P = len(d.names)
    I, S = d.I[d.year[d.I[:, 1]] <= cut], d.S[d.year[d.S[:, 1]] <= cut]
    w, m, r, o = I[:, 0], I[:, 1], I[:, 3], I[:, 4]
    sw, sm, sv = S[:, 0], S[:, 1], S[:, 3]
    c = lambda a, v: np.bincount(a, v, P)
    def by(a, b, v):
        key, inv = np.unique(a * 10000 + b, return_inverse=True)
        return key // 10000, np.bincount(inv, v)
    runs, h = c(w, r), c(w, r >= 100)
    pm = np.unique(np.concatenate([w * 10000 + m, sw * 10000 + sm]))
    out = dict(runs=runs, hundreds=h, caps=np.bincount(pm // 10000, minlength=P), wickets=c(sw, sv), fifers=c(sw, sv >= 5), ducks=c(w, (r == 0) & (o > 0)), doubles=c(w, r >= 200),
               nohundred=np.where(h == 0, runs, 0), average=np.where(np.bincount(w, minlength=P) >= 20, runs / np.maximum(c(w, o), 1), 0))
    for k, (a, v) in dict(yruns=by(w, d.year[m], r), yhundreds=by(w, d.year[m], r >= 100), ywickets=by(sw, d.year[sm], sv), mruns=by(w, m, r), mwickets=by(sw, sm, sv), score=(w, r), spell=(sw, sv)).items():
        top = np.zeros(P)
        np.maximum.at(top, a, v)
        out[k] = top
    return {k: np.sort(v)[::-1] for k, v in out.items()}


def rivals(d, cut, keys):
    """Three simple forecasts of each record: chance it falls in ten years, and 10%, 50%, 90% points for where it stands then.
    own: how often it fell in the last thirty years. formula: matches to come over all matches (true of any record if standards don't change).
    tail: an exponential tail through the twenty best men, with new men arriving as fast as matches are played."""
    past = {y: real(d, y) for y in range(max(d.y0 + 2, cut - 30), cut + 1)}
    ys = sorted(past)
    n0 = (d.year <= cut).sum()
    n1 = ((d.year <= cut) & (d.year > cut - 5)).sum() * YEARS / 5
    best, out = values(d, cut), {}
    for k in keys:
        v = [past[y][k][0] for y in ys]
        fell = sum(b > a for a, b in zip(v, v[1:]))
        own = 1 - np.exp(-(fell + .5) / len(ys) * YEARS)
        rule = n1 / (n0 + n1)
        t = best[k][:20]
        sig = max((t[:-1] - t[-1]).mean(), .3)
        step = 1 if k != 'average' else 0
        need = 20 * n1 / n0
        tail = 1 - np.exp(-need * np.exp(-(v[-1] + step - t[-1]) / sig))
        at = lambda q: max(v[-1], t[-1] + sig * np.log(need / -np.log(q)))
        grow = [b / a for a, b in zip(v, v[1:]) if a > 0 and b > a] or [1.03]
        jump = float(np.exp(np.mean(np.log(grow))))
        far = lambda p: [v[-1] * (jump if p > 1 - q else 1) for q in (.1, .5, .9)]
        out[k] = dict(own=(own, far(own)), formula=(rule, far(rule)), tail=(tail, [at(q) for q in (.1, .5, .9)]))
    return out


def stand(fmt, cut, **kw):
    """One date: every record's forecast by the generator and the rivals, and what happened."""
    d = data(fmt)
    f = Fit(d, cut, **kw)
    now, B, who = forward(f, YEARS, SIMS)
    then = {k: (max(v[0], now[k]), v[1]) for k, v in real(d, cut + YEARS).items()}      # an average can slip back; the mark that was set stands
    ask = [k for k in ASK[fmt] if now[k] > 0 and now[k] < CAP.get(k, 9e9)]
    riv = rivals(d, cut, ask)
    rows = []
    for k in ask:
        p = (np.sum(B[k] > now[k] + 1e-9) + .5) / (SIMS + 1)
        rows.append(dict(fmt=fmt, cut=cut, key=k, now=round(now[k], 2), then=round(then[k][0], 2), fell=int(then[k][0] > now[k] + 1e-9),
                         gen=(float(p), [float(x) for x in np.percentile(B[k], (10, 50, 90))]), **{n: (float(v[0]), [float(x) for x in v[1]]) for n, v in riv[k].items()}))
    return rows


NAMES = ('gen', 'own', 'formula', 'tail')


def score(rows):
    """Log-loss on falling; and how far: the pinball loss at 10, 50 and 90% on the size of the rise, as a share of the record."""
    out = {}
    for n in NAMES:
        p, y = np.clip([r[n][0] for r in rows], .01, .99), np.array([r['fell'] for r in rows])
        ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
        far = np.array([sum(max(q * (np.log(r['then']) - np.log(x)), (q - 1) * (np.log(r['then']) - np.log(x))) for q, x in zip((.1, .5, .9), r[n][1])) for r in rows])
        out[n] = ll, far
    return out


def show(rows):
    s = score(rows)
    print(len(rows), 'fell', sum(r['fell'] for r in rows), '|', ' '.join(f"{n}: said {sum(r[n][0] for r in rows):.1f} loss {s[n][0].mean():.4f} far {100 * s[n][1].mean():.3f}" for n in NAMES),
          '| inside 80%:', round(np.mean([r['gen'][1][0] - 1e-9 <= r['then'] <= r['gen'][1][2] + 1e-9 for r in rows]), 2), flush=True)


def dev(*a):
    rows = []
    for fmt, cuts in DEV.items():
        for cut in cuts:
            if any(x.isdigit() for x in a) and str(cut) not in a:
                continue
            r = stand(fmt, cut)
            print(fmt, cut, end=' ')
            show(r)
            if 'v' in a:
                print('   ', ' '.join(f"{x['key']}:{x['now']:g}>{x['then']:g} {x['gen'][0]:.2f}" + ('*' if x['fell'] else '') for x in r))
            rows += r
    show(rows)


def block(fmt, cut):
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / f'{fmt}-{cut}.json').write_text(json.dumps(stand(fmt, int(cut))))


def judge(blocks):
    rows = [r for b in blocks for r in b]
    s, each = score(rows), [score(b) for b in blocks]
    g = np.random.default_rng(1)
    pick = g.integers(0, len(blocks), (10000, len(blocks)))
    size = np.array([len(b) for b in blocks])
    p80 = float(np.mean([r['gen'][1][0] - 1e-9 <= r['then'] <= r['gen'][1][2] + 1e-9 for r in rows]))
    said, fell = sum(r['gen'][0] for r in rows), sum(r['fell'] for r in rows)
    out = dict(n=len(rows), fell=fell, said=round(said, 1), inside=round(p80, 3), loss={n: round(float(s[n][0].mean()), 4) for n in NAMES}, far={n: round(float(100 * s[n][1].mean()), 3) for n in NAMES}, lead={}, without={})
    for n in NAMES[1:]:
        t = np.array([(e[n][0] - e['gen'][0]).sum() for e in each])
        b = t[pick].sum(1) / size[pick].sum(1)
        out['lead'][n] = [round(float(x), 4) for x in (t.sum() / size.sum(), *np.percentile(b, (2.5, 97.5)))]
        out['without'][n] = round(float(min((t.sum() - t[i]) / (size.sum() - size[i]) for i in range(len(t)))), 4)
    R = NAMES[1:]
    out['rules'] = [all(out['loss']['gen'] < out['loss'][n] for n in R), all(out['lead'][n][1] > 0 for n in R), all(out['without'][n] > 0 for n in R),
                    all(out['far']['gen'] < out['far'][n] for n in R), bool(.75 <= fell / said <= 1.33 and .65 <= p80 <= .95)]
    out['passed'] = all(out['rules'])
    return out


def final():
    B = {k: json.loads((WORK / f'{k[0]}-{k[1]}.json').read_text()) for k in LATER}
    out = judge(list(B.values()))
    out['formats'], out['blocks'] = {}, []
    for f in ('test', 'odi', 't20i', 'ipl'):
        rows = [r for k, b in B.items() if k[0] == f for r in b]
        s = score(rows)
        out['formats'][f] = dict(n=len(rows), fell=sum(r['fell'] for r in rows), said=round(sum(r['gen'][0] for r in rows), 1), loss={n: round(float(s[n][0].mean()), 4) for n in NAMES}, far={n: round(float(100 * s[n][1].mean()), 3) for n in NAMES})
        out['formats'][f]['shown'] = bool(out['passed'] and all(out['formats'][f]['loss']['gen'] < out['formats'][f]['loss'][n] for n in NAMES[1:]))
    for k, b in B.items():
        print(*k, end=' ')
        show(b)
        print('   ', ' '.join(f"{x['key']}:{x['now']:g}>{x['then']:g} {x['gen'][0]:.2f}" + ('*' if x['fell'] else '') for x in b))
    out['rows'] = [r for b in B.values() for r in b]
    DEST.mkdir(parents=True, exist_ok=True)
    (DEST / 'check.json').write_text(json.dumps(out, indent=None, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print({k: v for k, v in out.items() if k not in ('rows', 'blocks')})


def history(fmt, sims=2000, batch=100):
    d = data(fmt)
    f = Fit(d, d.y1)
    R, tens = real(d), {k: float(v[9]) for k, v in values(d, d.y1).items()}
    keys = [k for k in ASK[fmt]]
    floor = {k: tens[k] * .55 if k in keys else 9e9 for k in KEYS}
    books = []
    best, tenth = {k: [] for k in keys}, {k: [] for k in keys}
    for b in range(int(sims) // batch):
        B, who, kept, sides = replay(f, batch, 100 + b, floor)
        if b < 2:                                                                # some whole universes, for the page
            books += [{k: book(B[k][u], who[k][u], kept[k], u, sides, d) for k in keys} for u in range(batch)]
        for k in keys:
            best[k].append(B[k]), tenth[k].append(nth(kept[k], batch, 10))
    out = {}
    for k in keys:
        a, t = np.concatenate(best[k]), np.nan_to_num(np.concatenate(tenth[k]))
        lo, hi = np.percentile(t, (1, 99))
        out[k] = dict(value=R[k][0], who=d.show[R[k][1]], freak=round(float((np.sum(a >= R[k][0] - 1e-9) + .5) / (len(a) + 1)), 4), range=[round(float(x), 2) for x in np.percentile(a, (10, 50, 90))],
                      tenth=tens[k], tenth_range=[round(float(x), 2) for x in (lo, np.median(t), hi)], ok=bool(lo <= tens[k] <= hi))
        print(fmt, k, out[k], flush=True)
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / f'history-{fmt}.json').write_text(json.dumps(dict(records=out, books=books)))


def book(v, who, kept, u, sides, d):
    """[number, side, year he got there] for the best in one universe."""
    if who > -2:
        return None
    x = kept[(kept[:, 0] == u) & (kept[:, 1] == who)]
    return [round(float(v), 2), d.teams[int(sides[-2 - int(who)])], d.y0 + int(x[np.argmax(x[:, 2]), 3])] if len(x) else None


def steps(d):
    """How each record has gone, year-end by year-end: [year, number, who]."""
    out = {k: [] for k in KEYS}
    for y in range(d.y0 + 1, d.y1 + 1):
        for k, (v, p) in real(d, y).items():
            slips = k in ('average', 'nohundred')                                # these can come down while a man is still playing
            if v > 0 and (not out[k] or v > out[k][-1][1] + 1e-9 or slips and round(v, 2) != out[k][-1][1]):
                out[k].append([y, round(v, 2), p])
    return out


def now(fmt, sims=3000):
    """From the end of 2026 to the ends of 2030, 2035 and 2040. One seed, so the three are the same futures cut off at different years."""
    d = data(fmt)
    f = Fit(d, d.y1)
    out = {}
    for end in (2030, 2035, 2040):
        parts = [forward(f, end - d.y1, 500, 50 + i) for i in range(int(sims) // 500)]
        was = parts[0][0]
        for k in ASK[fmt]:
            if was[k] >= CAP.get(k, 9e9):
                continue
            v, w = np.concatenate([p[1][k] for p in parts]), np.concatenate([p[2][k] for p in parts])
            fell = v > was[k] + 1e-9
            ids, n = np.unique(w[fell & (w >= 0)], return_counts=True)
            o = np.argsort(-n)[:4]
            out.setdefault(k, {})[end] = dict(p=round(float((fell.sum() + .5) / (len(v) + 1)), 3), range=[round(float(x), 2) for x in np.percentile(v, (10, 50, 90))],
                                              men=[[int(ids[i]), round(float(n[i] / len(v)), 3)] for i in o if n[i] / len(v) >= .005], new=round(float((fell & (w < -1)).mean()), 3))
    WORK.mkdir(parents=True, exist_ok=True)
    (WORK / f'now-{fmt}.json').write_text(json.dumps(out))
    for k, v in out.items():
        print(fmt, k, [v[e]['p'] for e in v], v[2035]['range'], [(d.show[i], p) for i, p in v[2040]['men'][:3]], 'new', v[2040]['new'], flush=True)


def agree(d=None):
    """Career Forecasts follows each man more closely and was tested on him, so nobody gets a better chance of a career run record here than there.
    What a man loses comes off the chance the record falls, and a range can't go past a record that is likelier than not to stand. The replays'
    own figure stays in `own`. Safe to run again:  python scripts/records.py agree"""
    given = d is None
    d = json.loads((DEST / 'records.json').read_text(encoding='utf-8')) if given else d
    read = lambda f: json.loads((DEST.parent / 'careers' / f'{f}.json').read_text(encoding='utf-8'))
    box = json.loads((DEST.parent / 'tests' / 'hist_tests_careers.json').read_text(encoding='utf-8'))['rows']['all']
    caps = next(x for x in d['formats']['test']['records'] if x['key'] == 'caps')
    at = {k: box['cols'].index(k) for k in ('name', 'tests')}
    caps['played'] = max(m[at['tests']] for m in box['data'] if m[at['name']] == caps['who'])                # with the Tests he neither batted nor bowled in
    world = {r[0]: r for r in read('records')['records'] if r[1] == 'World'}
    for fmt, r in world.items():
        row = next(x for x in d['formats'][fmt]['records'] if x['key'] == 'runs')
        row['theirs'] = {m[0]: m[1] for m in r[6]}
        had = {m[0]: m[5][-1] for m in read(fmt)['men']}
        most = lambda who: row['theirs'].get(who, .004 if 4 * had.get(who, 0) >= row['value'] else 1)            # they name every man with a quarter of the record and a chance of .005
        for n in row['next']:
            own = n.setdefault('own', dict(p=n['p'], range=n['range'], men=n['men']))
            n['men'] = [[who, min(p, most(who))] for who, p in own['men']]
            n['p'] = round(own['p'] - sum(p - q[1] for (_, p), q in zip(own['men'], n['men'])), 3)
            n['range'] = [row['value'] if n['p'] < 1 - q else v for q, v in zip((.1, .5, .9), own['range'])]
    if given:
        (DEST / 'records.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    return d


# Our files hold 23 of Afghanistan's 117 or so T20Is against full members, and in these the missing ones settle who is first, or may: Rashid Khan had 197 wickets by
# October 2026, Virat Kohli's one T20I hundred came against Afghanistan, the top two averages are a tenth of a run apart, two men are within three matches of the top, and Arshdeep Singh passed our best year in 2026.
UNSURE = {'t20i': ('wickets', 'nohundred', 'average', 'caps', 'ywickets')}


def settled(d=None):
    """Takes the records our files can't settle off the page. Safe to run again:  python scripts/records.py settled"""
    given = d is None
    d = json.loads((DEST / 'records.json').read_text(encoding='utf-8')) if given else d
    for fmt, gone in UNSURE.items():
        f = d['formats'][fmt]
        keep = [i for i, k in enumerate(f['booked']) if k not in gone]
        f.update(records=[r for r in f['records'] if r['key'] not in gone], books=[[b[i] for i in keep] for b in f['books']], booked=[f['booked'][i] for i in keep])
    if given:
        (DEST / 'records.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    return d


def page():
    """data/records/records.json, all the page needs. Career run odds man by man are Career Forecasts' own."""
    check = json.loads((DEST / 'check.json').read_text(encoding='utf-8'))
    theirs = {r[0]: {m[0]: m[1] for m in r[6]} for r in json.loads((DEST.parent / 'careers' / 'records.json').read_text(encoding='utf-8'))['records'] if r[1] == 'World'}
    t20 = data('t20i')
    full = dict(zip(t20.names, t20.show))
    out = dict(end=[2030, 2035, 2040], formats={})
    for fmt in ('test', 'odi', 't20i', 'ipl'):
        d = data(fmt)
        name = (lambda i: full.get(d.names[i], d.names[i])) if fmt == 'ipl' else (lambda i: d.show[i])
        h, fc = (json.loads((WORK / f'{x}-{fmt}.json').read_text()) for x in ('history', 'now'))
        good = sum(v['ok'] for v in h['records'].values()) >= len(h['records']) / 2
        rows, gone = [], steps(d)
        for k, v in h['records'].items():
            row = dict(key=k, value=round(v['value'], 2), who=name(real(d)[k][1]), steps=[[y, x, name(i)] for y, x, i in gone[k]])
            if v['ok'] and good:
                row.update(freak=v['freak'], range=v['range'])
            else:
                row['off'] = [v['tenth'], v['tenth_range'][1]]                   # the real tenth-best man, and the replays'
            if k in fc and check['formats'][fmt]['shown']:
                row['next'] = [dict(p=c['p'], range=c['range'], men=[[name(i), p] for i, p in c['men']], new=c['new']) for c in fc[k].values()]
            if k == 'runs' and fmt in theirs:
                row['theirs'] = theirs[fmt]
            rows.append(row)
        ok = [x['key'] for x in rows if 'freak' in x]
        out['formats'][fmt] = dict(first=d.y0, matches=len(d.year), records=rows, books=[[b[k] for k in ok] for b in h['books']], booked=ok)
    m = json.loads((DEST.parent / 'tests' / 'hist_tests_box.json').read_text(encoding='utf-8'))
    out['last'] = max(str(r[0])[:10] for r in m['matches'])
    agree(out)
    settled(out)
    (DEST / 'records.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print({f: (len(v['records']), len(v['booked'])) for f, v in out['formats'].items()}, out['last'], theirs)


if __name__ == '__main__':
    dict(dev=dev, block=block, final=final, history=history, now=now, page=page, agree=agree, settled=settled)[sys.argv[1]](*sys.argv[2:])
