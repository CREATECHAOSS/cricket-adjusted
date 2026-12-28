"""How every ground plays, once the players are allowed for.

    python scripts/heavy.py --need 2 scripts/grounds.py read        # stage 1: .refresh/grounds/seen.parquet, about a minute

Stage 1 goes through the matches in date order. Before each match it says what these batters and bowlers would make of each other on an ordinary
ground, from matches already played; afterwards it learns from what happened. Nothing later than a match touches what is expected of it.

Stage 2 (`Trait`) takes one leaning of a match, say how much better spin did than pace against what was expected, and splits it into the
country, the ground, the ground's drift, and luck. Matches are in date order, so one Cholesky factor gives the forecast of each from those before.
"""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from scipy.linalg import cholesky, solve_triangular

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / '.refresh' / 'grounds'
DATA = ROOT / 'data' / 'grounds'
LIFE = 730.0                                      # days for the common level to half forget
KEEP = {'TEST': (400, 12), 'ODI': (300, 12), 'T20': (250, 12)}           # runs and wickets of an average player added to each record
WHOLE = {'TEST': 0, 'ODI': 299, 'T20': 119}       # balls in a full innings, give or take one
AGE = 1500.0                                      # days for a player's record to half count
WHAT = ('r', 'w', 'four')
CUT = {'TEST': 2, 'ODI': 1, 'T20': 1}             # stretches of an innings that are the new ball


def slices(g, d):
    """The parts of a match that are compared with each other."""
    new = d['part'] < CUT[g]
    s = {'all': np.ones(len(new), bool), 'spin': d['spin'] == 1, 'pace': d['spin'] == 0, 'new': new, 'old': ~new, 'i0': d['inn'] == 0, 'i1': d['inn'] == 1}
    if g == 'TEST':
        s.update(early=d['age'] <= 1, late=d['age'] >= 3, i2=d['inn'] == 2, i3=d['inn'] == 3)
    return s


def read(group, m, b, comp_level=False):
    m = m[m.group == group].sort_values(['date', 'mid']).reset_index(drop=True)
    order = pd.Series(np.arange(len(m)), index=m.comp + m.mid)
    b = b[b.group == group]
    at = order.reindex(b.comp.astype(str) + b.mid.astype(str)).to_numpy()
    b = b[~np.isnan(at)]
    at = at[~np.isnan(at)].astype(int)
    o = np.argsort(at, kind='stable')
    b, at = b.iloc[o], at[o]
    d = {k: b[k].to_numpy() for k in ('inn', 'part', 'age', 'spin', 'n', *WHAT)}
    ppl = pd.Index(pd.unique(pd.concat([b.striker_id.astype(str), b.bowler_id.astype(str)])))
    bat, bowl = ppl.get_indexer(b.striker_id.astype(str)), ppl.get_indexer(b.bowler_id.astype(str))
    lo, hi = np.searchsorted(at, np.arange(len(m))), np.searchsorted(at, np.arange(len(m)), side='right')
    day = pd.to_datetime(m.date).to_numpy().astype('datetime64[D]').astype(int)
    P, k = len(ppl), len(WHAT)
    cell_n = np.full((4, 6, 2), 50.0)                                    # by innings, stretch and kind of bowling: balls, and what came of them
    cell_y = cell_n[..., None] * np.array([.6 if group == 'TEST' else 1.0, .02, .07])
    act, exp = np.zeros((2, P, k)), np.zeros((2, P, k))                  # batters, bowlers: what they made and what was expected
    seen = np.zeros((2, P))
    add = np.array([KEEP[group][0], KEEP[group][1], KEEP[group][0] / 8.0])
    gnd = {}
    out, last = [], day[0]
    for j in range(len(m)):
        a, z = lo[j], hi[j]
        if a == z:
            continue
        s = slice(a, z)
        f = .5 ** ((day[j] - last) / LIFE)
        last = day[j]
        cell_n *= f
        cell_y *= f
        kind = (d['spin'][s] == 1).astype(int)
        i, q, n = d['inn'][s], d['part'][s], d['n'][s].astype(float)
        base = cell_y[i, q, kind] / cell_n[i, q, kind][:, None]
        rate = []
        for side, who in ((0, bat[s]), (1, bowl[s])):
            u = np.unique(who)
            g = .5 ** ((day[j] - seen[side, u]) / AGE)
            act[side, u] *= g[:, None]
            exp[side, u] *= g[:, None]
            seen[side, u] = day[j]
            rate.append(((act[side, who] + add) / (exp[side, who] + add)))
        y = np.stack([d[w][s] for w in WHAT], 1).astype(float)
        plain = n[:, None] * base
        want = plain * rate[0] * rate[1]
        row = {'j': j}
        for name, on in slices(group, {k2: d[k2][s] for k2 in ('inn', 'part', 'age', 'spin')}).items():
            for c, w in enumerate(WHAT):
                row[f'{name}_{w}'], row[f'{name}_{w}_e'], row[f'{name}_{w}_p'] = y[on, c].sum(), want[on, c].sum(), plain[on, c].sum()
        row['balls'] = n.sum()
        first = i == 0
        row['whole'] = bool(n[first].sum() >= WHOLE[group] or d['w'][s][first].sum() >= 10)
        out.append(row)
        # what the ground has been worth so far, held near nothing, so that a player isn't praised for the pitch
        G = gnd.setdefault(m.ground[j], np.zeros((2, k)))
        ease = (G[0] + 20 * add / 10) / (G[1] + 20 * add / 10)
        for side, who in ((0, bat[s]), (1, bowl[s])):
            np.add.at(act[side], who, y)
            np.add.at(exp[side], who, plain * rate[1 - side] * ease)
        G[0] += y.sum(0)
        G[1] += want.sum(0)
        np.add.at(cell_n, (i, q, kind), n)
        np.add.at(cell_y, (i, q, kind), y)
    return m.join(pd.DataFrame(out).set_index('j'), how='inner').reset_index(drop=True)


# ---------------------------------------------------------------------------------------------------------------- stage 2
def part(s, name, w, players=True):
    """What came of a slice of each match against what was expected, and how much was expected."""
    e = s[f'{name}_{w}_e' if players else f'{name}_{w}_p'].to_numpy(float)
    return s[f'{name}_{w}'].to_numpy(float) / np.maximum(e, 1e-9), e


# trait: (what it says, the slices whose ratio or difference it is, what is counted, the least that must be expected in each slice)
TRAITS = {
    'runs': ('runs a ball', ('all',), 'r', 30), 'wickets': ('wickets a ball', ('all',), 'w', 1.5), 'fours': ('boundaries a ball', ('all',), 'four', 4),
    'spinw': ("spin's wickets against pace's", ('spin', 'pace'), 'w', .8), 'spinr': ("spin's runs against pace's", ('spin', 'pace'), 'r', 12),
    'neww': ("the new ball's wickets against the old's", ('new', 'old'), 'w', .8), 'newr': ("the new ball's runs against the old's", ('new', 'old'), 'r', 12),
    'latew': ('wickets late in the match against early', ('late', 'early'), 'w', 1.5), 'later': ('runs late in the match against early', ('late', 'early'), 'r', 30),
    'secondr': ("the second innings' runs against the first's", ('i1', 'i0'), 'r', 30), 'secondw': ("the second innings' wickets against the first's", ('i1', 'i0'), 'w', 1.5)}


def lean(s, trait, players=True):
    """One number a match and its weight: 1/weight is the luck in it, in units of the trait's own scatter. The going rate of the time is taken off."""
    if trait in ('first', 'home'):
        e = s[f'{trait}_e'].to_numpy(float) if players else np.full(len(s), .5)
        y, v, ok = s[f'{trait}_y'].to_numpy(float) - e, 4 * e * (1 - e), s[f'{trait}_y'].notna().to_numpy()
    elif trait in BOTH:
        _, sl, lr, lw = BOTH[trait]
        got = [(part(s, k, 'r', players), part(s, k, 'w', players)) for k in sl]
        ok = np.all([(r[1] >= lr) & (w[1] >= lw) for r, w in got], axis=0)
        one = [r[0] - w[0] for r, w in got]
        y, v = one[0] - (one[1] if len(got) == 2 else 0.0), sum(1 / np.maximum(w[1], 1e-9) for _, w in got)
    else:
        _, sl, w, least = TRAITS[trait]
        got = [part(s, k, w, players) for k in sl]
        ok = np.all([e >= least for _, e in got], axis=0)
        y = got[0][0] - (got[1][0] if len(got) == 2 else 1.0)
        v = sum(1 / np.maximum(e, 1e-9) for _, e in got)
    x = s.loc[ok, ['date', 'mid', 'group', 'comp', 'ground', 'country']].copy()
    x['day'] = pd.to_datetime(x.date).to_numpy().astype('datetime64[D]').astype(int)
    x['y'], x['v'] = y[ok], v[ok]
    x['at'] = np.flatnonzero(ok)
    # the going rate: every earlier match in the group, half forgotten in two years
    n = t = 0.0
    going, last = np.zeros(len(x)), None
    for i, (d, q, u) in enumerate(zip(x.day, x.y, x.v)):
        f = 1.0 if last is None else .5 ** ((d - last) / LIFE)
        n, t, last = n * f, t * f, d
        going[i] = t / (n + 1e-9) if n > 0 else 0.0
        n, t = n + 1 / u, t + q / u
    x['going'] = going
    x['z'] = x.y - going
    return x.reset_index(drop=True)


def leans(s, trait, players=True):
    """The same for every format that has it, in one table in date order."""
    q = [lean(s[s.group == g].reset_index(drop=True), trait, players) for g in ('TEST', 'ODI', 'T20') if g == 'TEST' or not trait.startswith('late')]
    return pd.concat(q, ignore_index=True).sort_values(['date', 'mid'], kind='stable').reset_index(drop=True)


def at_home(m):
    """The side playing at home, or ''. Countries at home in their own country; league sides at the ground they use most that season."""
    out = np.where(m.t0 == m.country, m.t0, np.where(m.t1 == m.country, m.t1, ''))
    club = ~m.comp.isin(['TEST', 'ODI', 'T20I']).to_numpy()
    q = m[club]
    long = pd.concat([pd.DataFrame({'comp': q.comp, 'year': q.date.str[:4], 'side': q[t], 'ground': q.ground}) for t in ('t0', 't1')])
    most = long.groupby(['comp', 'year', 'side']).ground.agg(lambda g: g.value_counts().index[0] if (g.value_counts().iloc[0] >= .3 * len(g)) else '')
    use = [[most.get((c, d[:4], t), '') == g for c, d, t, g in zip(q.comp, q.date, q[t], q.ground)] for t in ('t0', 't1')]
    use = np.array(use, bool)
    out[club] = np.where(use[0] & ~use[1], q.t0, np.where(use[1] & ~use[0], q.t1, ''))
    return out


ELO = {'TEST': (32, 100), 'ODI': (24, 75), 'T20': (16, 25)}                 # points moved by a win, points for being at home; chosen before 2022


def results(m, elo=ELO):
    """For each finished match, the first side to bat's and the home side's result, less what the two sides' form led you to expect."""
    m = m.copy()
    m['home'] = at_home(m)
    other = np.where(m.toss == m.t0, m.t1, m.t0)
    m['first'] = np.where(m.chose == 'bat', m.toss, other)
    rate, won, exp = {}, np.full(len(m), np.nan), np.full(len(m), np.nan)
    for i, (g, c, a, b, h, w, r) in enumerate(zip(m.group, m.comp, m.t0, m.t1, m.home, m.winner, m.result)):
        s = 1.0 if w == a else 0.0 if w == b else .5 if r in ('draw', 'tie') else None
        if s is None:
            continue
        kind = c if g == 'T20' else g
        K, edge = elo[g]
        x, y = rate.get((kind, a), 0.0), rate.get((kind, b), 0.0)
        p = 1 / (1 + 10 ** (-(x - y + edge * ((h == a) - (h == b) if h else 0)) / 400))
        won[i], exp[i] = s, p
        rate[kind, a], rate[kind, b] = x + K * (s - p), y - K * (s - p)
    flip = (m['first'] == m.t1).to_numpy()
    m['first_y'], m['first_e'] = np.where(flip, 1 - won, won), np.where(flip, 1 - exp, exp)
    flip = (m.home == m.t1).to_numpy()
    m['home_y'], m['home_e'] = (np.where(m.home == '', np.nan, np.where(flip, 1 - v, v)) for v in (won, exp))
    return m


# runs a wicket, the way people talk about a pitch: what the runs say less what the wickets say
BOTH = {'bat': ('runs a wicket', ('all',), 30, 1.5), 'spin': ("spin's runs a wicket against pace's", ('spin', 'pace'), 12, .8),
        'new': ("the new ball's runs a wicket against the old's", ('new', 'old'), 12, .8), 'late': ('runs a wicket late in the match against early', ('late', 'early'), 30, 1.5),
        'second': ("the second innings' runs a wicket against the first's", ('i1', 'i0'), 30, 1.5)}
TRAITS |= {k: v[:2] for k, v in BOTH.items()}
TRAITS |= {'first': ('winning after batting first',), 'home': ('the home side winning',)}


SD = ('country', 'ground', 'drift')


def same(x):
    """What the forecasts need to know about every pair of matches in one country: same ground, how long apart, same format."""
    out = []
    for _, i in x.groupby('country', sort=False).indices.items():
        q = x.iloc[i]
        gap = np.abs(np.subtract.outer(q.day.to_numpy(), q.day.to_numpy())).astype('float32') / 365.25
        f = q.group.map(GROUP).to_numpy()
        out.append({'i': i, 'f': f, 'gap': gap, 'here': q.ground.to_numpy()[:, None] == q.ground.to_numpy()[None, :], 'fmt': f[:, None] == f[None, :],
                    'z': q.z.to_numpy(), 'v': q.v.to_numpy()})
    return out


GROUP = {'TEST': 0, 'ODI': 1, 'T20': 2}


def cov(p, q, gap, here, fmt, h):
    """How alike matches are. p and q say which format each row and column is. h: for each format the sds of the country, of the ground for good and
    of its drift; the drift's length in years; and how far one format speaks for another."""
    share = np.where(fmt, 1.0, h['share'])
    sd = {k: np.array([h[g][k] for g in GROUP]) for k in SD}
    two = lambda k: sd[k][p][:, None] * sd[k][q][None, :]                 # noqa: E731
    return share * (two('country') * (.5 + .5 * np.exp(-gap / 15)) + here * (two('ground') + two('drift') * np.exp(-gap / h['years'])))


def noise(p, v, h):
    luck, match = (np.array([h[g][k] for g in GROUP]) for k in ('luck', 'match'))
    return luck[p] ** 2 * v + match[p] ** 2


def ahead(blocks, h, n=0):
    """Each match's forecast from the matches before it, its variance, and the log likelihood, country by country."""
    mean, var, ll = np.zeros(n), np.zeros(n), 0.0
    for c in blocks:
        K = cov(c['f'], c['f'], c['gap'], c['here'], c['fmt'], h)
        K[np.diag_indices_from(K)] += noise(c['f'], c['v'], h)
        L = cholesky(K, lower=True, overwrite_a=True, check_finite=False)
        e, d = solve_triangular(L, c['z'], lower=True, check_finite=False), np.diag(L)
        if n:
            mean[c['i']], var[c['i']] = c['z'] - e * d, d ** 2
        ll += -.5 * (e ** 2).sum() - np.log(d).sum()
    return (mean, var, ll) if n else ll


def climb(score, h, ladders, rounds=3):
    best = score(h)
    for _ in range(rounds):
        before = best
        for name, step in ladders:
            for f in step:
                t = name(h, f)
                got = score(t)
                if got > best + .05:
                    h, best = t, got
        if best - before < .3:
            break
    return h, best


def tune(x):
    """Settings by likelihood: each format alone, then all together from two starting points, one of which lets the formats speak for each other."""
    H = {'years': 5.0, 'share': 0.0} | {g: {k: 0.0 for k in SD} | {'luck': 1.0, 'match': 0.0} for g in GROUP}
    ladders, free = {}, {}
    for g in GROUP:
        q = x[x.group == g].reset_index(drop=True)
        if not len(q):
            continue
        sd, luck = np.sqrt(np.average(q.z ** 2, weights=1 / q.v)), np.sqrt(np.mean(q.z ** 2 / q.v))
        one = lambda k, g=g, sd=sd: (lambda h, f: h | {g: h[g] | {k: h[g][k] * f if h[g][k] else .15 * sd * f}})          # noqa: E731
        each = lambda ks, g=g: (lambda h, f: h | {g: h[g] | {k: h[g][k] * f for k in ks}})                                 # noqa: E731
        ladders[g] = [(each(SD), (.5, 2)), *((one(k), (0, .6, 1.6)) for k in SD), (one('match'), (0, .6, 1.6)), (one('luck'), (.9, 1.1))]
        H, _ = climb(lambda h, q=same(q): ahead(q, h), H | {g: {'country': .2 * sd, 'ground': .2 * sd, 'drift': .2 * sd, 'luck': .85 * luck, 'match': .2 * sd}}, ladders[g])
        free[g] = {k: max(H[g][k], .12 * sd) for k in SD}
    blocks = same(x)
    both = [(lambda h, f: h | {'share': f}, (0, .3, .6, .85, .95)), (lambda h, f: h | {'years': h['years'] * f}, (.4, 2.5))]
    near = [step for g in ladders for step in ladders[g]]
    got = [climb(lambda h: ahead(blocks, h), H, both, 2), climb(lambda h: ahead(blocks, h), H | {'share': .8} | {g: H[g] | free[g] for g in free}, near + both, 2)]
    return max(got, key=lambda r: r[1])


# ---------------------------------------------------------------------------------------------------------------- the check
START, SPLIT = '2010', '2022'                     # forecasts are marked from START; settings use nothing from SPLIT on
RIVALS = ('nothing', 'country', 'ground', 'plain')


def running(x, key, prior):
    """The simple way: the average of every earlier match with the same key, held toward nothing by `prior` ordinary matches."""
    w = 1 / x.v.to_numpy()
    w = w / np.median(w)
    n, t, out = {}, {}, np.zeros(len(x))
    for i, (k, q, u) in enumerate(zip(x[key], x.z, w)):
        out[i] = t.get(k, 0.0) / (n.get(k, 0.0) + prior + 1e-9)
        n[k], t[k] = n.get(k, 0.0) + u, t.get(k, 0.0) + q * u
    return out


def simple(x, raw, early):
    """The three averages to beat. How far the first two are held toward nothing is chosen on the early matches, to give them their best chance;
    the plain one is the ground's average with nobody allowed for and nothing held back."""
    w, z, out = 1 / x.v.to_numpy(), x.z.to_numpy(), {'nothing': np.zeros(len(x))}
    for key in ('country', 'ground'):
        runs = [running(x, key, k) for k in (0, 1, 2, 4, 8, 16, 32, 64, 128)]
        out[key] = min(runs, key=lambda p: np.average((z - p)[early] ** 2, weights=w[early]))
    out['plain'] = running(raw, 'ground', 0)
    return out


def judge(x, mean, rivals, on, seed=1):
    """How much of the match-to-match scatter the ground model takes away beyond each rival, in hundredths, with 95% ranges from redrawing grounds."""
    w, z = 1 / x.v.to_numpy()[on], x.z.to_numpy()[on]
    all_ = (w * z ** 2).sum()
    code, _ = pd.factorize(x.ground[on])
    k = code.max() + 1
    draw = np.random.default_rng(seed).multinomial(k, np.ones(k) / k, 2000)
    out = {'n': int(on.sum()), 'model': round(100 * (1 - (w * (z - mean[on]) ** 2).sum() / all_), 2)}
    for r, p in rivals.items():
        gain = w * ((z - p[on]) ** 2 - (z - mean[on]) ** 2)
        g, a = (np.bincount(code, q, k) for q in (gain, w * z ** 2))
        lo, hi = np.percentile(100 * draw @ g / (draw @ a), [2.5, 97.5])
        out[r] = [round(100 * gain.sum() / all_, 2), round(lo, 2), round(hi, 2)]
    return out


def passed(new, long):
    """THE RULE, fixed before the newest matches were looked at. A leaning counts as belonging to grounds in a format only if the model's
    forecasts beat all four rivals on the matches from 2022 on (which chose none of the settings), beat all four over every match from 2010 on,
    and over those the gain on saying nothing about the ground is clear of zero (its whole 95% range)."""
    return bool(all(new[r][0] > 0 for r in RIVALS) and all(long[r][0] > 0 for r in RIVALS) and long['nothing'][1] > 0)


def settings():
    s = pd.read_parquet(DIR / 'seen.parquet')
    s = s[s.date < SPLIT].reset_index(drop=True)
    out = {}
    for t in TRAITS:
        out[t], _ = tune(leans(s, t))
        print(t, json.dumps(out[t]), flush=True)
        (DIR / 'settings.json').write_text(json.dumps(out))
    for t in out:
        out[t] = json.loads(json.dumps(out[t]), parse_float=lambda v: round(float(v), 5))
    DATA.mkdir(exist_ok=True)
    (DATA / 'settings.json').write_text(json.dumps(out, indent=0) + '\n')


def check(upto=None):
    """The rule for totals is the same: the least miss of the five on both spans, and the gain on saying nothing clear of zero over the long one."""
    s = pd.read_parquet(DIR / 'seen.parquet')
    if upto:
        s = s[s.date < upto].reset_index(drop=True)
    h, out = json.loads((DATA / 'settings.json').read_text()), {}
    for t in TRAITS:
        x = leans(s, t)
        mean = ahead(same(x), h[t], len(x))[0]
        raw = x.drop(columns='z').merge(leans(s, t, False)[['group', 'mid', 'z']], on=['group', 'mid'], how='left').fillna({'z': 0.0})
        for g in GROUP:
            k = (x.group == g).to_numpy()
            if not k.any():
                continue
            q, r = x[k].reset_index(drop=True), raw[k].reset_index(drop=True)
            on, new = (q.date >= START).to_numpy(), (q.date >= SPLIT).to_numpy()
            rivals = simple(q, r, (q.date >= START).to_numpy() & ~new)
            long = judge(q, mean[k], rivals, on)
            row = {'says': TRAITS[t][0], 'long': long} | ({'new': judge(q, mean[k], rivals, new)} if new.any() else {})
            row['passed'] = bool(new.any()) and passed(row['new'], long)
            out[f'{t}.{g}'] = row
            show = lambda c: f"{c['model']:6} over " + ' '.join(f'{r} {c[r][0]:6} ({c[r][1]}, {c[r][2]})' for r in RIVALS)           # noqa: E731
            print(f"{t:8}{g:5}{'PASS' if row['passed'] else 'fail'} " + (f"new {row['new']['n']}: {show(row['new'])} | " if new.any() else '') + f"long {long['n']}: {show(long)}", flush=True)
    return {'leanings': out, 'totals': totals(s, h)}


def past(key, val, day, life=1e9, fill=None):
    """Average of the earlier values with the same key, older ones fading if `life` (days) is short; `fill` where there are none."""
    n, t, seen, out = {}, {}, {}, np.zeros(len(val))
    for i, (k, v, d) in enumerate(zip(key, val, day)):
        f = .5 ** ((d - seen.get(k, d)) / life)
        n[k], t[k], seen[k] = n.get(k, 0.0) * f, t.get(k, 0.0) * f, d
        out[i] = t[k] / n[k] if n[k] > 0 else v if fill is None else fill[i]
        n[k], t[k] = n[k] + 1, t[k] + v
    return out


def totals(s, h):
    """What a reader would check: the first innings' total in ODIs and T20s (whole innings only, no rain), and runs a wicket in a Test. Five
    forecasts of each, scored by how far out they are on average. Who bowled how much is taken as known, the same for all but the plain one."""
    out = {}
    s = s.reset_index(drop=True)
    for t in ('runs', 'wickets'):
        x = leans(s, t)
        s = s.merge(x[['group', 'mid']].assign(**{t: ahead(same(x), h[t], len(x))[0]}), on=['group', 'mid'], how='left').fillna({t: 0.0})
    for g in GROUP:
        q = s[s.group == g]
        if g != 'TEST':
            q = q[~q.rain & q.whole & (q.i0_r >= 20)]
        q = q.reset_index(drop=True)
        day = pd.to_datetime(q.date).to_numpy().astype('datetime64[D]').astype(int)
        if g == 'TEST':
            y, who = (q.all_r + 30) / (q.all_w + 1), np.log(q.all_r_e / q.all_r_p * q.all_w_p / q.all_w_e).to_numpy()
            tilt = (q.runs - q.wickets).to_numpy()
        else:
            y, who, tilt = q.i0_r.astype(float), np.log(q.i0_r_e / q.i0_r_p).to_numpy(), q.runs.to_numpy()
        y = y.to_numpy()
        one = np.zeros(len(q))
        go = past(one, y, day, LIFE)
        who = who - past(one, who, day, LIFE)
        on, new = (q.date >= START).to_numpy(), (q.date >= SPLIT).to_numpy()
        early = on & ~new
        a = np.linalg.lstsq(who[early, None], np.log(y / go)[early], rcond=None)[0][0]
        base = go * np.exp(a * who)
        c = np.linalg.lstsq(np.stack([who, tilt], 1)[early], np.log(y / go)[early], rcond=None)[0]
        miss = lambda p, k: float(np.abs(y - p)[k].mean())                                                                 # noqa: E731,B023
        r = q.assign(z=y / base - 1, v=1.0)
        tries = {key: min((base * (1 + running(r, key, k)) for k in (1, 2, 4, 8, 16, 32, 64, 128)), key=lambda p: miss(p, early)) for key in ('country', 'ground')}     # noqa: B023
        ways = {'model': go * np.exp(c[0] * who + c[1] * tilt), 'nothing': base, **tries, 'plain': past(q.ground, y, day, fill=go)}
        code, _ = pd.factorize(q.ground)
        k = code.max() + 1
        draw = np.random.default_rng(1).multinomial(k, np.ones(k) / k, 2000)
        row = {'coef': [round(float(v), 3) for v in c]}
        for name, w in (('new', new), ('long', on)):
            if not w.any():
                continue
            row[name] = {'n': int(w.sum()), 'going': round(float(y[w].mean()), 2), **{n: [round(miss(p, w), 3)] for n, p in ways.items()}}
            for n, p in ways.items():
                gain = np.bincount(code[w], (np.abs(y - p) - np.abs(y - ways['model']))[w], k)
                row[name][n] += [round(float(v), 3) for v in np.percentile(draw @ gain / np.maximum(draw @ np.bincount(code[w], minlength=k), 1), [2.5, 97.5])]
        row['passed'] = bool('new' in row and all(row[z]['model'][0] < row[z][r][0] for z in ('new', 'long') for r in RIVALS) and row['long']['nothing'][1] > 0)
        out[g] = row
        print('totals', g, json.dumps(row), flush=True)
    return out


def main():
    step = sys.argv[1] if len(sys.argv) > 1 else ''
    if step == 'read':
        m, b = pd.read_parquet(DIR / 'match.parquet'), pd.read_parquet(DIR / 'ball.parquet')
        m = results(m)
        pd.concat([read(g, m, b) for g in GROUP], ignore_index=True).to_parquet(DIR / 'seen.parquet')
    elif step == 'settings':
        settings()
    elif step == 'rehearse':                      # the check on the early matches only
        check(SPLIT)
    elif step == 'check':
        (DATA / 'check.json').write_text(json.dumps(check(), indent=0) + '\n')


if __name__ == '__main__':
    main()
