"""One set of Test odds for every page: The Long Game's, knowing what a captain's declaration says about the time left, and starting from The Ledger's.

    python scripts/heavy.py --need 1.5 scripts/one_clock.py raw 2005 2026     # .refresh/clock/raw_<year>.parquet, once
    python scripts/heavy.py --need 1.5 scripts/one_clock.py practice          # 2009-2016, where it was built
    python scripts/heavy.py --need 1.5 scripts/one_clock.py final             # 2017-2026, once
    python scripts/heavy.py --need 1.5 scripts/one_clock.py freeze            # data/long-game/{clock,check,frozen}.json: what was learnt and found, once
    python scripts/heavy.py scripts/one_clock.py start                        # every Monday: data/long-game/start.json, The Ledger's odds for new Tests

WHY. At one moment of one Test the site gave two answers: up to 73 points apart at a declaration (The Captain's Call learns how much time was left from
the declaration itself, The Long Game doesn't) and 7 apart at the start (The Ledger's odds, which Beat the Model uses, against The Long Game's).

THE MODEL, on top of long_model.py's:
  1. the start. Before the first ball the odds ARE The Ledger's, fixed on the first day of the quarter. What they say beyond The Long Game's own
     fades as overs are bowled, at a rate learnt from other years, from 2017 earlier ones only (one for the winner, one for the draw).
  2. the time. After a third innings is declared, the overs left are read as The Captain's Call reads them (captain_model.Seen): from the lead, the
     plain clock and earlier declarations. In every later over the overs bowled since come off, and that play goes on is taken into account.
  3. such chases. Defeat and draw after a declaration are put right by earlier years, as captain_judge.chase does, fading with the overs bowled.
  4. the end of a chase is the race of long_chase.py, untouched.
The pitch so far, the men left and the state of the match are The Long Game's. Every year is read from earlier years only.
At a moment before a declaration nobody watching knows it is coming, so the odds then use the plain clock. The Captain's Call prices closing at that
moment knowing when he did close; that is a different question, and the two meet at the first ball after it.

THE RULE, written on 29 December 2026 before any of this was scored.
WHAT HAS BEEN SEEN. No Tests are untouched. 2009-2016 built both old models. 2017-2026 were opened for The Long Game (twice, with the race), for The
Captain's Call (twice, after a mistake) and, from 2021, for The Ledger. So 2017-2026 is not a fresh look at the parts, only at the parts put together:
nobody has scored that. Choices are made on 2009-2016, the design is committed, and then 2017-2026 is opened once. Only Tests from 2027 can be new.
Ranges are from drawing whole Tests again. Log-loss of win, draw, defeat. It PASSES if on 2017-2026:
  1. The Long Game's job: over by over, each Test counting once, it is no worse than The Long Game's published odds on the average, and it
     passes all four of long_game.py's own rules.
  2. The Captain's Call's job: at third-innings declarations it is no worse than The Captain's Call's published odds on the average, and it passes
     that page's rule 1 for them (a to d in captain_test.py).
  3. Clearly better than the worse one where both speak: at those declarations it beats whichever old model did worse, with a 95% range above none.
  4. Draws. At overs 45, 135, 225, 315 and 405 (days 1 to 5), and at the middle over of each of the four innings, the share drawn less the mean chance given
     has a 99% range that includes none. Where there are 200 Tests or more the gap is also 5 points or less.
  5. At the first ball it is The Ledger's, to a tenth of a point, wherever The Ledger has odds.
If any fails, the pages keep their odds and today's notes, and this is written up in the README.

CHOICES, all on 2009-2016 and before 2017-2026 was opened (29 December 2026).
- Steps 1 and 3 first learnt from earlier years only, 2005 on. In 2009 that is four thin years, and declarations did worse (0.519) than The Captain's
  Call's (0.493), which while building learns from every other building year. Given the same years the new odds do 0.487. From 2017 only earlier years are used.
- The chase's correction fades to a third in 400 overs; 15, 40 and 100 were tried and did a little worse.
- In practice it passes 2, 3 and 5. It fails 1 and 4 on calibration: 2009-2016 had fewer draws, and more wins batting first, than earlier Tests gave reason to
  expect. The Long Game failed there too. The Ledger's start costs about 0.008 on the first day, since it doesn't know who bats first.
"""
import json
import sys

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

import long_game as L
import long_model as Q

OUT = L.HERE.parent / '.refresh' / 'clock'
DEST = L.HERE.parent / 'data' / 'long-game'
FADE, BENT = np.log([120., 120.]), 400.                    # overs for the start's extra word to fall to a third, before any learning; the same for a chase's correction
ODDS = ['a', 'd', 'b']
logit = lambda p: np.log(p / (1 - p))
expit = lambda x: 1 / (1 + np.exp(-x))


# ---------------------------------------------------------------- 1. the start
def ledger(upto='2026Q4'):
    """{(day, side, other side): their odds (win, draw, defeat)} for every Test The Ledger's method can price, fixed on the first day of its quarter."""
    import ledger_model as M
    from beat_data import kept
    from sides import odds
    X, (H, states, _, cut) = M.replay('TEST', upto)
    X['i'] = [i for _, i in kept(M, 'TEST', H, states, cut)]
    date, out = H.m.date.astype(str).str[:10].to_numpy(), {}
    for q in sorted(X.q[X.year >= 2001].unique()):
        now = X[X.q == q]
        c, _ = M.scales('TEST', X.dropna(subset='res').reset_index(drop=True), q)
        for i, p in zip(now.i, odds(c, now.d.to_numpy(), now[['d0', 'd1']].to_numpy())):
            a, b = (H.teams[x[i]].split('|')[1] for x in (H.a, H.b))
            out[date[i], a, b], out[date[i], b, a] = p, p[::-1]
    return out


# ---------------------------------------------------------------- 2. the time
def left(seen, lead, clock, gone):
    """captain_model.Seen after `gone` more overs of play: ten equally likely numbers of overs left, none of them already used up."""
    mu, s = seen.row(lead, clock) @ seen.b[:-1] - gone, np.exp(seen.b[-1])
    lo = np.minimum(norm.cdf(-mu / s), 1 - 1e-9)[:, None]
    return np.clip(mu[:, None] + s * norm.ppf(lo + (1 - lo) * (np.arange(10) + .5) / 10), .5, Q.LAST - 1)


def after(o, m, seen, clock, s):
    """For states s: which are in the innings after a declared third, and the overs left there. Also the lead declared at and the overs since."""
    import captain_model as C
    c = o[(o.inn == 2) & o['last'] & ~o.over_match & o.mid.isin(s.mid)]
    c = c[C.closed(c)]
    c = c.assign(lead=c['lead'] + c.r, t=c.t + 1).set_index('mid')
    i = ((s.inn == 3) & s.mid.isin(c.index)).to_numpy()
    x = s.mid[i]
    at, lead = x.map(c.t).to_numpy(), x.map(c['lead']).to_numpy(float)
    gone = np.maximum(s.t.to_numpy()[i] - at, 0)
    T = left(seen, lead, clock.left(x.map(m.set_index('mid').country).to_numpy(), at).mean(1), gone) if i.any() else np.zeros((0, 10))
    return i, T, lead, gone


def raw(o, m, y):
    """long_model.year's table with the overs left, and the odds read at them, put right after declarations."""
    import captain_model as C
    f = OUT / f'raw_{y}.parquet'
    if not f.exists():
        s, past = L.raw_year(o, m, y).reset_index(drop=True), m[m.date.str[:4].astype(int) < y]
        M = Q.Overs(o, past, y)
        i, T, lead, gone = after(o, m, C.Seen(o, past, M.clock), M.clock, s)
        s['said'], s['gone'] = np.nan, 0.
        s.loc[i, 'said'], s.loc[i, 'gone'] = lead, gone
        if i.any():
            x = s[i]
            P = np.stack([Q.ask([C.chases(M, p)] * 4, x, T, M.shift(x)) for p in Q.SCALE], 1)
            for a in range(3):
                for b in range(3):
                    s.loc[i, f'w{a}{b}'], s.loc[i, f'd{a}{b}'] = P[:, a, b].T
            s.loc[i, 'rest'] = T.mean(1)
        s.to_parquet(f)
        print(y, int(i.sum()), 'overs after a declaration', flush=True)
    return pd.read_parquet(f)


# ---------------------------------------------------------------- 3. the last steps
def bend(b, P, s):
    """Chases after a declaration: the chasers' win and the draw put right, less so as overs go by."""
    said = s.said.notna().to_numpy()
    f, x = np.where(said, np.exp(-s.gone.to_numpy() / BENT), 0), (np.nan_to_num(s.said.to_numpy(), nan=300.) - 300) / 100
    k = np.exp((b[1] + b[2] * x) * f)
    first = s.side.to_numpy() == 0                          # the chasers batted first
    Z = np.stack([P[:, 0] * np.where(first, k, 1), P[:, 1] * np.exp(b[0] * f), P[:, 2] * np.where(first, 1, k)], 1)
    return Z / Z.sum(1, keepdims=True)


def pull(P):
    """Odds (first, draw, second) as two free numbers: the first side against the second, and the draw against the rest."""
    return np.stack([np.log(P[..., 0].clip(1e-6) / P[..., 2].clip(1e-6)), logit(P[..., 1].clip(1e-6, 1 - 1e-6))], -1)


def back(x):
    w, d = expit(x[..., 0]), expit(x[..., 1])
    return np.stack([(1 - d) * w, d, (1 - d) * (1 - w)], -1)


def start(v, P, s, was, pre):
    """The Ledger's word at the first ball, fading. was: this model's own odds then; pre: The Ledger's (missing: no change)."""
    t = s.t.to_numpy()[:, None]
    g = np.exp(-t / np.exp(v))
    ok = ~np.isnan(pre[:, 0])
    move = np.where(ok[:, None], pull(np.where(ok[:, None], pre, 1 / 3)) - pull(was), 0)
    return back(pull(P) + g * move)


def settle(s, P, was, pre):
    """The five numbers of steps 1 and 3, from other years' states and the odds they were given."""
    end, r = s.end.to_numpy(), np.arange(len(s))
    k = (s.said.notna() & (s.gone == 0)).to_numpy()
    sb, Pb = s[k], P[k]
    f = lambda b: -np.log(bend(b, Pb, sb)[np.arange(len(sb)), end[k]].clip(1e-4)).sum() + .5 * (b @ b) / .75 ** 2
    b = minimize(f, np.zeros(3), method='BFGS').x if k.any() else np.zeros(3)
    i = (s.t % 4 == 1).to_numpy()
    s, P, was, pre, end = s[i], bend(b, P, s)[i], was[i], pre[i], end[i]
    wt = 1 / s.groupby('mid').t.transform('size').to_numpy()
    f = lambda v: -(wt * np.log(start(v, P, s, was, pre)[np.arange(len(s)), end].clip(1e-3))).sum() + .5 * ((v - FADE) ** 2).sum()
    return np.r_[b, minimize(f, FADE, method='Nelder-Mead').x]


def forecast(o, m, years, first=2005):
    """Every state of the years asked, with the new odds, each year from earlier ones."""
    R = pd.concat([raw(o, m, y) for y in range(first, max(years) + 1)], ignore_index=True)
    ry, x = R.date.str[:4].astype(int).to_numpy(), m.set_index('mid')
    E = ledger()
    pre = {k: E.get((d, a, b), (np.nan,) * 3) for k, d, a, b in zip(x.index, x.date, x['first'], x.other)}
    pre = np.array([pre[k] for k in R.mid], float)
    base, was, out, settled, ts, t = np.zeros((len(R), 3)), np.zeros((len(R), 3)), [], {}, {}, None
    for y in range(first, max(years) + 1):
        i = ry == y
        t = Q.learn(R[ry < y], y, t) if y >= 2009 else Q.START
        ts[y], base[i] = t, Q.odds(t, Q.ready(R[i]))
        s0 = R.mid[i].to_numpy()
        zero = {k: p for k, p, n in zip(s0, base[i], R.t[i]) if n == 0}
        was[i] = [zero[k] for k in s0]
    for y in years:
        i, by = ry == y, (ry >= 2009) & ((ry < y) if y >= 2017 else (ry < 2017) & (ry != y))      # as captain_judge.chase: while building, every other building year
        v = settle(R[by], base[by], was[by], pre[by])
        s = R[i].reset_index(drop=True)
        s[ODDS] = start(v[3:], bend(v[:3], base[i], s), s, was[i], pre[i])
        s[['pa', 'pd', 'pb']] = pre[i]
        out.append(s)
        settled[y] = dict(odds=ts[y].round(5).tolist(), last=v.round(4).tolist())
        print(y, v.round(2).tolist(), flush=True)
    return pd.concat(out, ignore_index=True), settled


# ---------------------------------------------------------------- the marks
def judge(s, old, k):
    """The rule. s: new odds. old: The Long Game's published ones, the same states. k: The Captain's Call's declarations (captain_judge.calls)."""
    import captain_test as T
    y, r1 = s.end.to_numpy(), lambda v, n=4: [round(float(x), n) for x in v]
    out, new = {}, s[ODDS].to_numpy()
    gain = L.loss(old, y) - L.loss(new, y)
    day = s.t.to_numpy() // L.DAY
    out['long'] = dict(old=round(float(L.per_match(s, L.loss(old, y)).mean()), 4), new=round(float(L.per_match(s, L.loss(new, y)).mean()), 4), ahead=r1(L.span(L.per_match(s, gain))),
                       days=[r1(L.span(L.per_match(s, gain, day == d))) for d in range(5)], innings=[r1(L.span(L.per_match(s, gain, (s.inn == p).to_numpy()))) for p in range(4)])
    # declarations: the first over after
    f = s[(s.said.notna()) & (s.gone == 0)].drop(columns='year').reset_index()
    f = f.merge(k[['mid', 'dw', 'dd', 'like', 'won', 'drew', 'year']], on='mid')
    i = f['index'].to_numpy()
    flip = lambda P: np.where((f.side == 0).to_numpy()[:, None], P[:, ::-1], P)                    # as the side that declared sees it
    P = dict(new=flip(new[i]), long=flip(old[i]), captain=f[['dw', 'dd']].assign(l=1 - f.dw - f.dd).to_numpy())
    e = np.where(f.end == 1, 1, np.where(f.won == 100, 0, 2))
    mark = {n: L.loss(p, e) for n, p in P.items()}
    worse = max(('long', 'captain'), key=lambda n: mark[n].mean())
    out['declared'] = dict(n=len(f), loss={n: round(float(v.mean()), 4) for n, v in mark.items()}, worse=worse, ahead={n: r1(L.span(mark[n] - mark['new'])) for n in ('long', 'captain')},
                           said={n: r1(100 * p.mean(0), 1) for n, p in P.items()}, was=r1(100 * np.bincount(e, minlength=3) / len(e), 1), apart=round(float(100 * np.abs(P['long'] - P['captain']).max()), 1))
    j = (f['like'] >= 10).to_numpy()
    x = f[j].reset_index(drop=True)
    out['declared']['right'] = T.right(x, P['new'][j, 0], P['new'][j, 1], T.shares(k, x), True)
    # draws
    mid = s.groupby(['mid', 'inn']).cumcount(ascending=False) == s.groupby(['mid', 'inn']).t.transform('size') // 2
    out['draws'] = {}
    for name, i in [*((f'day {d + 1}', s.t == 45 + 90 * d) for d in range(5)), *((f'innings {p + 1}', mid & (s.inn == p)) for p in range(4))]:
        i = i.to_numpy()
        c = L.span(100 * ((y[i] == 1) - new[i, 1]), 99)
        out['draws'][name] = dict(n=int(i.sum()), said=round(100 * float(new[i, 1].mean()), 1), was=round(100 * float((y[i] == 1).mean()), 1), gap=r1(c, 2), old=round(100 * float(old[i, 1].mean()), 1))
    z = s[(s.t == 0) & s.pa.notna()]
    out['start'] = dict(tests=int((s.t == 0).sum()), priced=len(z), apart=round(float(100 * np.abs(z[ODDS].to_numpy() - z[['pa', 'pd', 'pb']].to_numpy()).max()), 3))
    return out


def rules(out, four):
    d, dr = out['declared'], out['draws'].values()
    return {"1 The Long Game's job": out['long']['ahead'][0] >= 0 and four, "2 The Captain's Call's job": d['ahead']['captain'][0] >= 0 and d['right']['passed'], '3 clearly better than the worse one': d['ahead'][d['worse']][1] > 0,
            '4 draws by day and innings': all(v['gap'][1] <= 0 <= v['gap'][2] and (v['n'] < 200 or abs(v['gap'][0]) <= 5) for v in dr), '5 starts as The Ledger does': out['start']['apart'] <= .1}


def main(look):
    import captain_judge as J
    from great_tests import finish, read as every_ball
    o, m = L.read()
    years = L.BUILD if look == 'practice' else L.FINAL
    s, settled = forecast(o, m, years)
    s['year'] = s.date.str[:4].astype(int)
    s = finish(s, balls=every_ball())
    old = pd.read_parquet(L.OUT / f'chase_{look}.parquet').set_index(['mid', 'inn', 'over'])[ODDS].reindex(pd.MultiIndex.from_frame(s[['mid', 'inn', 'over']])).to_numpy()
    assert not np.isnan(old).any()
    kk, g, f, _ = J.years(2009, max(years))
    c, _ = J.price(J.like(kk), g, f)
    c = J.calls(c)
    c = c[c.inn == 2]
    out = judge(s, old, c)
    _, R = L.forecast(o, m, years)                          # the rivals of long_game.py's rules
    four = L.judge(s, {**R, 'model': s[ODDS].to_numpy()})
    out['four'] = dict(rules=four['rules'], calibration=four['calibration'], loss=four['loss'])
    out['rules'] = {k: bool(v) for k, v in rules(out, four['passed']).items()}
    out['passed'] = all(out['rules'].values())
    s[['mid', 'date', 'inn', 'over', 't', 'end', *ODDS]].to_parquet(OUT / f'{look}.parquet')
    (OUT / f'{look}.json').write_text(json.dumps(dict(out, settled=settled), indent=1))
    print(json.dumps({k: v for k, v in out.items() if k != 'four'}, indent=None), '\n', out['four']['rules'])


# ---------------------------------------------------------------- for the pages
def known():
    return json.loads((DEST / 'clock.json').read_text(encoding='utf-8'))


def save(f, x, **k):
    (DEST / f).write_text(json.dumps(x, ensure_ascii=False, **k) + '\n', encoding='utf-8', newline='\n')


def openings():
    """Adds to start.json the odds each new Test began with: from the file The Ledger froze for its quarter, or by the same method before the first of those.
    [first side, draw, second side], or null where The Ledger didn't know a side. What is there never changes."""
    import ledger_model as M
    f = DEST / 'start.json'
    had = json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}
    m, old = pd.read_parquet(L.OUT / 'matches.parquet').sort_values(['date', 'mid']), None
    for k, d, a, b, land in zip(m.mid, m.date, m['first'], m.other, m.country):
        if k in had:
            continue
        frozen = L.HERE.parent / 'data' / 'ledger' / 'frozen' / f'{M.quarter(d)}-matches.json'
        if frozen.exists():
            F = json.loads(frozen.read_text(encoding='utf-8'))['groups']['TEST']
            z = M.leads('TEST', F, a, b, land)
            p = M.chance(F['scale'], z[0], z[2]) if z else None
        else:
            old = ledger() if old is None else old
            p = old.get((d, a, b))
        had[k] = None if p is None else [round(float(v), 4) for v in p]
    save('start.json', had, separators=(',', ':'))
    print(len(had), 'Tests,', sum(v is None for v in had.values()), 'The Ledger had no odds for')


def value(o, m, M, b, now, y):
    """The odds for any moments of year y (columns as long_page.value asks), M read by long_page.fitted. At the start of an over they are the ones that were judged."""
    import captain_model as C
    when, c = m.date.str[:4].astype(int), known()
    c = c['years'][str(min(y, max(map(int, c['years']))))] if y >= 2009 else c['before']
    past = m[when < y] if y >= 2009 else m[(when >= 2009) & (when < 2017)]
    T, more = M.clock.left(b.mid.map(now.country).to_numpy(), b.t.to_numpy()), M.shift(b)
    i, Ti, lead, gone = after(o, m, C.Seen(o, past, M.clock), M.clock, b)
    odds = np.zeros((len(b), 3, 3, 2))
    for j, pitch in enumerate(Q.SCALE):                      # one grid in memory at a time
        odds[:, j] = Q.ask(Q.backwards(M, pitch), b, T, more)
        if i.any():
            odds[i, j] = Q.ask([C.chases(M, pitch)] * 4, b[i], Ti, more[i])
    for a in range(3):
        for e in range(3):
            b[f'w{a}{e}'], b[f'd{a}{e}'] = odds[:, a, e].T
    b['rest'], b['unit'], b['edge'] = T.mean(1), M.edge, b.mid.map(now.edge).to_numpy()
    b['said'], b['gone'] = np.nan, 0.
    b.loc[i, 'rest'], b.loc[i, 'said'], b.loc[i, 'gone'] = Ti.mean(1), lead, gone
    b['ground_rpw'], b['ground_speed'] = M.ground(now, b.mid)
    P = Q.odds(np.array(c['odds']), Q.ready(b))
    zero = {k: p for k, p, t in zip(b.mid, P, b.t) if t == 0}
    at = json.loads((DEST / 'start.json').read_text(encoding='utf-8'))
    pre = {k: at.get(k) or (np.nan,) * 3 for k in now.index}
    v = np.array(c['last'])
    return start(v[3:], bend(v[:3], P, b), b, np.array([zero[k] for k in b.mid]), np.array([pre[k] for k in b.mid], float))


def freeze():
    """What the test settled and found, kept so that no later run learns or judges again."""
    o, m = L.read()
    full = {k: json.loads((OUT / f'{k}.json').read_text()) for k in ('practice', 'final')}
    assert full['final']['passed']
    years = {y: v for k in full for y, v in full[k].pop('settled').items()}
    y = max(map(int, years)) + 1                              # the year after the test, learnt the same way from all before it
    R = pd.concat([raw(o, m, k) for k in range(2005, y)], ignore_index=True)
    ry, x, E = R.date.str[:4].astype(int).to_numpy(), m.set_index('mid'), ledger()
    pre = {k: E.get((d, a, b), (np.nan,) * 3) for k, d, a, b in zip(x.index, x.date, x['first'], x.other)}
    pre = np.array([pre[k] for k in R.mid], float)
    base = np.zeros((len(R), 3))
    for k in range(2009, y):
        base[ry == k] = Q.odds(np.array(years[str(k)]['odds']), Q.ready(R[ry == k]))
    zero = {k: p for k, p, t in zip(R.mid, base, R.t) if t == 0}
    was = np.array([zero[k] for k in R.mid])
    def both(t, on):
        return dict(odds=t.round(5).tolist(), last=settle(R[on], base[on], was[on], pre[on]).round(4).tolist())
    years[str(y)] = both(Q.learn(R, y, np.array(years[str(y - 1)]['odds'])), ry >= 2009)
    built = (ry >= 2009) & (ry < 2017)
    before = both(Q.learn(R[built], 2017), built)
    save('clock.json', dict(note='Written once by one_clock.py freeze. years: what each year is read with; before: for the years before 2009. practice and final: the rule, on the building years and the one look.',
                            learnt_to=str(o.date.max()), years=years, before=before, **full), indent=1)
    c = json.loads((DEST / 'check.json').read_text(encoding='utf-8'))
    if 'before_clock' not in c:                               # the page's figures, for the odds it now shows
        c['before_clock'] = {k: c[k] for k in ('final', 'build')}
    for k, name, ys in (('build', 'practice', L.BUILD), ('final', 'final', L.FINAL)):
        s, r = L.forecast(o, m, ys)
        new = pd.read_parquet(OUT / f'{name}.parquet').set_index(['mid', 'inn', 'over'])[ODDS]
        c[k] = dict(L.judge(s, {**r, 'model': new.reindex(pd.MultiIndex.from_frame(s[['mid', 'inn', 'over']])).to_numpy()}), years=[min(ys), max(ys)])
    save('check.json', c, indent=1)
    import long_page as P
    f, s = json.loads((DEST / 'frozen.json').read_text(encoding='utf-8')), pd.read_parquet(OUT / 'final.parquet')
    g = s.groupby('mid')
    end, low = g.end.first(), {k: g[k].min() <= .05 for k in 'ab'}
    f['fell'] = [int(low['a'].sum() + low['b'].sum()), int(((end == 0) & low['a']).sum() + ((end == 2) & low['b']).sum())]
    f['honest'] = P.honest(s)
    save('frozen.json', f, separators=(',', ':'))


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == 'raw':
        o, m = L.read()
        for y in range(int(sys.argv[2]), int(sys.argv[3]) + 1):
            raw(o, m, y)
    elif sys.argv[1] in ('start', 'freeze'):
        openings() if sys.argv[1] == 'start' else freeze()
    else:
        main(sys.argv[1])
