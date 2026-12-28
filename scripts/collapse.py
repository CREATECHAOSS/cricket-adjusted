"""The Collapse: does one wicket bring another?

    for g in TEST ODI T20: python scripts/heavy.py --need 2 scripts/settle_data.py $g .refresh/collapse && python scripts/heavy.py --need 2 scripts/collapse_data.py $g
    python scripts/heavy.py --need 2 scripts/collapse.py try TEST        # fitted before 2016, tried on 2016-2021. As often as you like
    python scripts/heavy.py --need 2 scripts/collapse.py planted TEST    # made-up innings with known panic, hidden hard days and hidden hard spells
    python scripts/heavy.py --need 2 scripts/collapse.py tally TEST      # collapses in real innings and in luck's copies
    python scripts/heavy.py --need 2 scripts/collapse.py final TEST      # 2022-2026, and for TEST the sides on 2006-2024. Looked at ONCE

THE RULES, committed on 28 December 2026 before 2022-2026 (balls) or 2006-2024 (sides) was looked at.
1. ONE BRINGS TWO, each format by itself. The base knows the batter and how settled he is, the bowler, the over, wickets down, ground, pitch, the rate
   needed, and how the innings and this bowler have gone so far. Fitted before 2022. The wicket that brought the striker in is not counted: a new man is new.
   PANIC needs all three: (a) contagion with one fade (36 balls in Tests, 18 in ODIs, 9 in T20s) raises the log likelihood of 2022-2026 ball by ball,
   chance of luck below .05 shared over the three formats by Holm's method, with a positive weight; (b) wickets in the first 30 (18, 6) balls after a
   wicket are above the number expected, against all other balls, 95% range clear of nothing; (c) the weight after a run-out, which says nothing about the
   pitch or the bowler, is at least half the weight after a bowler's wicket. (a) and (b) without (c) is a SHARED CAUSE, not panic.
   NO SUCH THING: the top of the range in (b) is below +10%. Planted panic is read about a third too low, so this rules out a true rise of about 15% or
   more. That is one extra wicket for about every 12 that fall in a Test. If the whole range is below nothing: THE OPPOSITE.
   Anything else: CAN'T TELL.
2. SIDES (Tests). A side's collapses (five wickets for 30 runs or fewer) against what luck gives its batters, over the ten years before, must improve the
   forecast of which innings of 2006-2024 hold one, 95% range clear of nothing: (a) over its batters alone, (b) over its batters and its own general level.
   (a) and (b): some sides are collapsers. (a) alone: weak sides collapse because they are weak. Neither: no tendency carries.
3. The page is built if Tests get a clear answer in 1 (panic, shared cause, no such thing or the opposite). Every format is shown with its own verdict.
Said in advance, from 2016-2021: no gain in any format, about +2% in Tests, less than nothing in white-ball cricket; sides carried (a) and not (b).
"""
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settle_model as S  # noqa: E402
from collapse_data import FADES, STEPS, WORK  # noqa: E402

DEST = Path(__file__).resolve().parent.parent / 'data' / 'collapse'


def read(g):
    d, f = S.read(WORK, g), np.load(WORK / f'fell_{g}.npz')
    d.update({k: f[k] for k in f.files})
    return d


def slow(d, rate):
    """What a hard day or a bowler on top looks like: wickets in this innings so far, and this bowler's, against what was expected. These last; panic doesn't."""
    return np.column_stack([d['today'], np.log((d['top'] + 1.5) / (d['his'] * rate + 1.5)), np.log1p(d['his'] / 24.), d['pos'] < 60]).astype('float32')


class Base:
    """Every ball's chance of a wicket with no contagion in it: Getting In's model, and the slow signs of a hard day."""

    def __init__(self, d, g):
        self.g, self.m, self.rate = g, S.Model(d, g, 'shared'), d['out'].mean()
        self.own = self.m.own(d)
        X = self.columns(d)
        self.beta = S.newton(X, d['out'].astype('float32'), self.m.weight(d), self.own, beta=np.r_[self.m.beta, np.zeros(4)], rounds=5)

    def columns(self, d):
        return np.column_stack([S.context(d, self.g), S.settling(d, self.g), slow(d, self.rate)])

    def log(self, d):
        return np.clip(self.columns(d) @ self.beta.astype('float32') + self.m.own(d), -12, -.05)


def score(y, z):
    return y * z - np.exp(z)


def drawn(m, *v, n=2000, seed=5):
    """Sums of each v over whole matches drawn again."""
    _, k = np.unique(m, return_inverse=True)
    t = np.stack([np.bincount(k, x) for x in v], 1)
    r = np.random.default_rng(seed).poisson(1, (n, len(t))).astype('float32')
    return t.sum(0), r @ t


def gain(d, z0, z1):
    """Log-likelihood gained per 100 innings, with a 95% range and the chance it is no gain at all."""
    s, r = drawn(d['m'], score(d['out'], z1) - score(d['out'], z0))
    k = 100 / len(np.unique(d['i']))
    return [round(float(x), 3) for x in (s[0] * k, *np.percentile(r[:, 0] * k, [2.5, 97.5]), (r[:, 0] <= 0).mean())]


def rise(d, z, on):
    """Wickets on these balls against the number expected, in % over, with a 95% range."""
    p = np.exp(z)
    s, r = drawn(d['m'], d['out'] * on, p * on, d['out'] * ~on, p * ~on)
    f = lambda a: 100 * ((a[..., 0] / a[..., 1]) / (a[..., 2] / a[..., 3]) - 1)
    return [round(float(x), 2) for x in (f(s), *np.percentile(f(r), [2.5, 97.5]), s[0])]


def excite(d, g, how):
    """how: 'all' (one number a fade), or 'cause' (after a run-out, after this bowler's wicket, after another bowler's)."""
    f = FADES[g]
    if how == 'cause':
        return np.column_stack([d[f'{a}{f[1]}'] for a in ('run', 'same', 'other')])
    cols = [d[f'run{x}'] + d[f'same{x}'] + d[f'other{x}'] for x in (f if how == 'all' else [f[how]])]
    return np.column_stack(cols)


def contagion(a, za, b, zb, g, how, ridge=3.):
    """The base's log chance kept, contagion fitted on top of it before the cut, and its forecast after."""
    X = lambda d: np.column_stack([np.ones(len(d['t']), 'float32'), excite(d, g, how)])
    w = np.ones(len(za), 'float32')
    k = S.newton(X(a), a['out'].astype('float32'), w, za, ridge, beta=np.zeros(X(a).shape[1]))
    return zb + X(b) @ k.astype('float32'), k


def attempt(g, cut, stop):
    d = read(g)
    a, b = S.cut(d, d['year'] < cut), S.cut(d, (d['year'] >= cut) & (d['year'] < stop))
    people = d['people']
    del d
    a['people'] = b['people'] = people
    B = Base(a, g)
    za, zb = B.log(a), B.log(b)
    y = b['out']
    c = np.log(a['out'].sum() / np.exp(za).sum())
    out = dict(balls=len(y), innings=len(np.unique(b['i'])), wickets=int(y.sum()), expected=round(float(np.exp(zb + c).sum())), slow=dict(zip(('innings so far', 'this bowler', 'his spell', 'first ten overs'), B.beta[-4:].round(3).tolist())))
    za, zb = za + c, zb + c
    for how in (0, 1, 2, 'all', 'cause'):
        z, k = contagion(a, za, b, zb, g, how)
        out[f'gain {how}'] = gain(b, zb, z), k[1:].round(3).tolist()
    e, lo = STEPS[g], 0
    for hi in e:
        on = (b['last'] > lo) & (b['last'] <= hi) if lo else b['last'] <= hi
        on_a = (a['last'] > lo) & (a['last'] <= hi) if lo else a['last'] <= hi
        out[f'balls {lo}-{hi} after'] = rise(b, zb, on), rise(a, za, on_a)
        lo = hi
    near = b['last'] <= e[1]
    out['near'] = rise(b, zb, b['last'] <= NEAR[g])
    out['near before the cut'] = rise(a, za, a['last'] <= NEAR[g])
    for n, on in (('set man', near & (b['t'] >= {'TEST': 30, 'ODI': 20, 'T20': 10}[g])), ('new man', near & (b['t'] < 10))):
        out[n] = rise(b, zb, on)
    return out


# ------------------------------------------------------------------------------------------------------------- innings from luck alone
SWAP = {'TEST': .2, 'ODI': .4, 'T20': .42}                                   # how often the other man faces the next ball


class Copies:
    """Plays innings again ball by ball: the same order, the same bowlers over by over, every wicket drawn from the base and nothing else.
    panic: planted contagion, (extra log chance just after a wicket, balls it lasts). day: planted spread of hidden hard days, the same for a whole innings.
    spell: planted spread of hidden hard spells, drawn afresh every 60 balls: a shared cause that comes and goes."""

    def __init__(self, B, d, which):
        g = self.g = B.g
        self.B, n = B, len(which)
        lab = np.full(d['i'].max() + 1, -1)
        lab[which] = np.arange(n)
        self.full = {'TEST': 1300, 'ODI': 312, 'T20': 128}[g]                    # with room for the no-balls
        r = np.flatnonzero((lab[d['i']] >= 0) & (d['pos'] <= self.full))
        i, pos = lab[d['i'][r]], d['pos'][r].astype(int)
        self.n, self.len = n, np.bincount(i, minlength=n)
        end = np.lexsort((pos, i))
        r, i, pos = r[end], i[end], pos[end]
        first = np.r_[0, np.cumsum(self.len)[:-1]]
        # what doesn't depend on who is in or how long: over, bowler, ground, pitch, innings, the rate needed
        q = S.cut(d, r)
        X = S.context(q, g)
        nc = X.shape[1]
        slots = 1 + len(S.OVERS[g]) - 1
        self.who = slice(slots, slots + 10)
        downs = slice(slots + 10, slots + 13)
        keep = np.ones(nc, bool)
        keep[self.who] = keep[downs] = False
        b = B.beta
        fixed = X[:, keep] @ b[:nc][keep]
        T = self.full
        at = np.arange(T)[None] < self.len[:, None]
        self.fixed, self.bowler = np.zeros((n, T), 'float32'), np.zeros((n, T), 'int32')
        self.fixed[i, pos - 1], self.bowler[i, pos - 1] = fixed, q['bowler']
        # an innings that luck makes longer goes on with the last overs it had
        last = self.len - 1
        for t in range(1, T):
            late = t > last
            back = np.maximum(last - (t - last - 1) % 60, 0)
            self.fixed[late, t], self.bowler[late, t] = self.fixed[late, back[late]], self.bowler[late, back[late]]
        self.slot = np.r_[0, [0 if k == 4 else b[slots + (k - 1 if k < 4 else k - 2)] for k in range(1, 12)]]
        self.down = b[downs]
        # the men, in the order they came; the ones who never got in are average for their place
        self.men = np.zeros((n, 12), 'float32')
        own = B.m.own(q)
        self.men[i, q['slot']] = own
        self.settle, self.slowb = b[nc:-4], b[-4:]
        t = np.arange(1400)
        z = [S.settling(dict(t=t, slot=np.full(1400, k)), g) @ self.settle for k in range(12)]
        self.curve = np.stack(z)
        over = {'TEST': T, 'ODI': 300, 'T20': 120}[g]
        self.stop = np.where(np.bincount(i, q['out'], n) < 9.5, self.len, np.maximum(over, self.len))

    def play(self, times, seed=1, panic=None, day=0., spell=0., keep=False):
        rng, n, T = np.random.default_rng(seed), self.n * times, self.full
        idx = np.tile(np.arange(self.n), times)
        a = np.arange(n)
        fell = np.full((n, 10), np.nan, 'float32')
        out, on, partner = np.zeros(n, int), np.full(n, 1), np.full(n, 2)
        t, tp = np.zeros(n, int), np.zeros(n, int)
        alive, hot, W, E = np.ones(n, bool), np.zeros(n), np.zeros(n), np.zeros(n)
        mine, minep = np.zeros(n, int), np.zeros(n, int)                     # when the wicket that brought each man in fell (0: he opened)
        hidden, sp = rng.normal(0, day, n) - day ** 2 / 2, np.zeros(n)
        rate, rows = self.B.rate, []
        # each innings's bowlers numbered 0..; what they have done so far
        _, code = np.unique(self.bowler + (np.arange(self.n)[:, None] * 100000), return_inverse=True)
        code = code.reshape(self.bowler.shape)
        code = code - code.min(1)[:, None]
        code = np.minimum(code, 14)
        w, h = np.zeros((n, 15)), np.zeros((n, 15))
        for p in range(T):
            alive &= (out < 10) & (p < self.stop[idx])
            if not alive.any():
                break
            c = code[idx, p]
            if spell and p % 60 == 0:
                sp = rng.normal(0, spell, n) - spell ** 2 / 2
            wk, hk = w[a, c], h[a, c]
            slow_ = self.slowb[0] * np.log((W + 4) / (E + 4)) + self.slowb[1] * np.log((wk + 1.5) / (hk * rate + 1.5)) + self.slowb[2] * np.log1p(hk / 24) + self.slowb[3] * (p + 1 < 60)
            z = self.fixed[idx, p] + self.men[idx, on] + self.slot[on] + self.curve[on, np.minimum(t, 1399)] + self.down[0] * out / 5 + self.down[1] * (out >= 7) + self.down[2] * (out >= 9) + slow_
            true = z + hidden + sp
            if panic:
                true = true + panic[0] * (hot - (mine > 0) * np.exp(-(p - mine) / panic[1]))      # his own coming in is not contagion, as in the tables
            chance = np.exp(np.minimum(true, -.05))
            hit = alive & (rng.random(n) < chance)
            if keep:
                rows.append((a[alive], p + 1, z[alive], hit[alive], out[alive], mine[alive], t[alive]))
            E += alive * np.exp(np.minimum(z - slow_, -.05))
            h[a, c] += alive
            t += alive
            if panic:
                hot *= np.exp(-1 / panic[1])
            k = np.flatnonzero(hit)
            if len(k):
                fell[k, out[k]] = p + 1
                out[k] += 1
                W[k] += 1
                w[k, c[k]] += 1
                on[k] = np.minimum(out[k] + 2, 11)
                t[k] = 0
                mine[k] = p + 1
                hot[k] += 1
            swap = alive & (rng.random(n) < SWAP[self.g])
            on, partner = np.where(swap, partner, on), np.where(swap, on, partner)
            t, tp = np.where(swap, tp, t), np.where(swap, t, tp)
            mine, minep = np.where(swap, minep, mine), np.where(swap, mine, minep)
        return (fell, rows, idx) if keep else (fell, idx)


def worst(fell, k):
    """Fewest balls in which k wickets went."""
    x = fell[:, k - 1:] - fell[:, :11 - k]
    return np.nanmin(np.where(np.isnan(x), 1e9, x), 1)


NEAR = {'TEST': 30, 'ODI': 18, 'T20': 6}                                   # balls after a wicket in which another is said to follow
FEW = {'TEST': (5, 60), 'ODI': (5, 36), 'T20': (4, 12)}                    # a collapse on the ball files: this many wickets in this many balls


def fall_balls(d, which):
    """Balls at which each wicket of the real innings fell."""
    lab = np.full(d['i'].max() + 1, -1)
    lab[which] = np.arange(len(which))
    i = lab[d['i']]
    F = np.full((len(which), 10), np.nan)
    up = np.flatnonzero((np.diff(d['before'].astype(int)) > 0) & (np.diff(d['i']) == 0))
    for r in up:                                                            # two may go on one ball of the table (a run-out off a wide)
        if i[r] >= 0:
            F[i[r], d['before'][r]:d['before'][r + 1]] = d['pos'][r]
    end = np.flatnonzero(np.r_[np.diff(d['i']) != 0, True] & (d['out'] == 1))
    end = end[(i[end] >= 0) & (d['before'][end] < 10)]
    F[i[end], d['before'][end]] = d['pos'][end]
    return F


def halves(g, cut, stop):
    d = read(g)
    a, b = S.cut(d, d['year'] < cut), S.cut(d, (d['year'] >= cut) & (d['year'] < stop))
    a['people'] = b['people'] = d['people']
    del d
    B = Base(a, g)
    B.beta[0] += np.log(a['out'].sum() / np.exp(B.log(a)).sum())
    return B, b


def planted(g, cut, stop):
    """Innings with a known truth. What does the count of wickets just after a wicket say?"""
    B, b = halves(g, cut, stop)
    which = np.unique(b['i'])
    which = np.random.default_rng(0).choice(which, min(len(which), 850), replace=False)
    C = Copies(B, b, which)
    for name, kw in (('nothing', {}), ('panic +20%', dict(panic=(np.log(1.2), NEAR[g]))), ('panic +10%', dict(panic=(np.log(1.1), NEAR[g]))), ('hard days .2', dict(day=.2)), ('hard spells .25', dict(spell=.25))):
        got = []
        for seed in range(3):
            fell, rows, _ = C.play(1, seed, keep=True, **kw)
            a, z, y, own = (np.concatenate([r[k] for r in rows]) for k in (0, 2, 3, 5))
            pos = np.repeat([r[1] for r in rows], [len(r[0]) for r in rows])
            ago = np.full(len(a), np.inf)
            for j in range(10):
                f = fell[a, j]
                ok = (f < pos) & (f != own)
                ago = np.where(ok, np.minimum(ago, pos - f), ago)
            got.append(rise(dict(m=a, out=y.astype(float)), z, ago <= NEAR[g])[:3])
        print(g, name, np.mean(got, 0).round(1), 'each', [round(x[0], 1) for x in got], 'wickets an innings', round(y.sum() / len(which), 2))


def tally(g, cut, stop, times=20):
    """Collapses in the real innings and in luck's copies of them."""
    B, b = halves(g, cut, stop)
    which = np.unique(b['i'])
    C, F = Copies(B, b, which), fall_balls(b, which)
    fell = np.stack([C.play(1, s)[0] for s in range(times)])
    print(g, 'innings', len(which), 'wickets an innings: real', np.isfinite(F).sum(1).mean().round(2), 'luck', np.isfinite(fell).sum(2).mean().round(2), 'bowled out: real', np.isfinite(F[:, 9]).mean().round(3), 'luck', np.isfinite(fell[:, :, 9]).mean().round(3))
    k, n = FEW[g]
    for m in (n // 2, n, 2 * n):
        r, q = (worst(F, k) <= m).sum(), [(worst(x, k) <= m).sum() for x in fell]
        print('  ', k, 'wickets in', m, 'balls: real', r, 'luck', np.mean(q).round(1), np.percentile(q, [2.5, 97.5]))


def verdict(x):
    """Rule 1 for one format, but for Holm's share, which needs all three."""
    (g, k), near, (_, (run, same, other)) = x['gain 1'], x['near'], x['gain cause']
    a, b = g[3] < .05 / 3 and k[0] > 0, near[1] > 0
    if a and b:
        return 'panic' if run >= .5 * (same + other) / 2 else 'shared cause'
    return 'the opposite' if near[2] < 0 else 'no such thing' if near[2] < 10 else "can't tell"


def final(g):
    DEST.mkdir(exist_ok=True)
    f = DEST / 'check.json'
    all_ = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    if g in all_:
        sys.exit('Already looked at.')
    all_[g] = attempt(g, 2022, 2027)
    all_[g]['verdict'] = verdict(all_[g])
    if g == 'TEST':
        from collapse_cards import carry
        all_['sides'] = carry((1877, 2005), (1950, 2005), (2006, 2024))
    f.write_text(json.dumps(all_, indent=1) + '\n', encoding='utf-8', newline='\n')
    for k, v in {**all_[g], **({'sides': all_['sides']} if g == 'TEST' else {})}.items():
        print(k, json.dumps(v))


if __name__ == '__main__':
    if sys.argv[1] == 'final':
        final(sys.argv[2])
    elif sys.argv[1] in ('planted', 'tally'):
        globals()[sys.argv[1]](sys.argv[2], 2016, 2022)
    elif sys.argv[1] == 'try':
        for k, v in attempt(sys.argv[2], 2016, 2022).items():
            print(k, json.dumps(v))
