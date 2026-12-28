"""The Captain's Call: are the odds of the road not taken good enough to say what a decision cost, and what do they say?

    python scripts/heavy.py --need 1.5 scripts/captain_test.py practice       # 2009-2016, where everything was built
    python scripts/heavy.py --need 1.5 scripts/captain_test.py final          # 2017-2026, looked at once -> data/captains-call/check.json

THE RULE, written on 28 December 2026, before any decision of 2017-2026 was read this way.
WHAT WAS SEEN BEFORE. The Long Game was judged on the same Tests of 2017-2026, over by over, and passed; nobody has looked at how it did at
declarations or follow-ons there. Building used 2009-2016 only. There the plain odds failed at declarations: they expected too few draws (the
captain knew how much time was left and the files don't say) and gave the side that declared about a 5% chance of defeat, when none of 113
lost. Both were put right with earlier years alone (captain_model.py, Seen; captain_judge.py, chase). Nothing is touched after this.

In practice (2009-2016, the building years): third-innings declarations and follow-ons asked passed 1; first-innings declarations and follow-ons
not asked did better than their odds and failed; 2 couldn't tell for the third innings (net 0.4 points, -0.2 to 1.2).

Points: a win 100, a draw 50, a defeat 0. Ranges are 95%, from drawing whole Tests again. "Supported": at least ten other Tests saw a
declaration in the same innings within 75 runs of the lead and 40 overs of the time left. Nothing else is priced or shown a cost.

1. ARE THE ODDS RIGHT where captains did choose? For each kind of decision on its own (third-innings declarations; first-innings
   declarations; follow-ons asked; follow-ons not asked), on 2017-2026:
     a. what the sides went on to score differs from the odds by 5 points or less, with a range that includes none
     b. the same for how often they won and how often they drew: ranges include none
     c. log-loss of win, draw and defeat beats the plain shares of the same decision in earlier years, on the average
     d. spread: the slope of winning on the odds given is 1 within a 99% range (declarations only: follow-ons are too few)
   A kind that fails gets no cost on the page. Second-innings declarations have too few like them and aren't priced at all.
   The follow-on needs both of its kinds to pass before the two roads are compared.
2. ARE CAPTAINS TOO CAUTIOUS? net = points lost by batting on past the best moment, less points lost by closing before it, a declaration.
   The choice is judged by a model of half the Tests and priced by the other half. In every redraw the correction to chases is learnt again
   too, so the range has the odds' own error in it. Captains are "too cautious" if the range on 2017-2026 is above none and the average
   stays above none when: there were 15 overs less left; 15 more; batting on brought 15% more runs; a draw is worth a third of a win. "Too bold" the
   other way round. Otherwise: can't tell. First-innings declarations are judged the same way, on their own.
   The follow-on, the same: points lost by the road taken where the other was better, for those asked and those not.
3. DO CAPTAINS DIFFER? Every supported third-innings declaration since 2001 with a captain's name on file (to March 2024). For captains with six or more, the
   mean net of their odd and of their even ones; they differ if the correlation beats 95% of 2,000 shuffles of declarations among captains
   within the same five years. If not, no captain is ranked.
4. THE TOSS. Each country's lean is what sides batting first there have done beyond their ratings in earlier Tests, pulled to none by 20
   Tests' worth. Do captains who went with the ground's lean do better than those who went against it, beyond their ratings? Said only if the range is clear of
   none on 2009-2026. (Myth Lab has already asked whether winning the toss or batting first helps: it couldn't tell.)
What passes is published; what fails is written up as failed.

WHAT HAPPENED, 28 December 2026.
- The look was taken, and then a mistake was found: innings that ended because a man couldn't bat (India's 36 at Adelaide) were taken for declarations, nine of 265 in
  the third innings. They were removed with Cricsheet's own mark and the same rule was run again. Both runs are in check.json (`first_run`).
- First-innings declarations passed 1 and came out "too bold" in 2, and that is WITHDRAWN. The odds almost never say "close" in a first innings, so the
  verdict was settled before any captain chose. The rule should have asked for that, and didn't.
- The follow-on's range in `better` is only from drawing Tests again. With the odds' own error in it, as the rule asks for declarations, it takes in none (`gap`).
"""
import json
import sys
import zipfile

import numpy as np
import pandas as pd

import captain_judge as J
import captain_model as C
import long_game as L
from every_ball import root

DEST = L.HERE.parent / 'data' / 'captains-call'
r1 = lambda x, n=2: [round(float(v), n) for v in x]


def right(x, w, d, rival, slope):
    """Rule 1 for decisions x (won, drew, year): w, d the odds of a win and a draw for the side that chose; rival: earlier shares (win, draw, defeat)."""
    w, d = np.asarray(w, float), np.asarray(d, float)
    won, drew = (x.won == 100).to_numpy() * 1., x.drew.to_numpy()
    p = np.stack([w, d, 1 - w - d], 1).clip(1e-3)
    i = np.where(drew == 1, 1, np.where(won == 1, 0, 2))
    r = np.arange(len(x))
    out = dict(n=len(x), said=r1([100 * w.mean(), 100 * d.mean(), 100 * (1 - w - d).mean()], 1), was=r1([100 * won.mean(), 100 * drew.mean(), 100 * (1 - won - drew).mean()], 1),
               points=r1(L.span(100 * (won + drew / 2 - w - d / 2))), win=r1(L.span(100 * (won - w))), draw=r1(L.span(100 * (drew - d))),
               ahead=r1(L.span(np.log(p[r, i]) - np.log(rival.clip(1e-3)[r, i])), 3))
    ok = dict(a=abs(out['points'][0]) <= 5 and out['points'][1] <= 0 <= out['points'][2], b=all(out[k][1] <= 0 <= out[k][2] for k in ('win', 'draw')), c=out['ahead'][0] > 0)
    if slope:
        s = L.slope(np.clip(w, .002, .998), won, x.mid.to_numpy())
        out['slope'] = s['slope']
        ok['d'] = s['slope'][1] <= 1 <= s['slope'][2]
    return dict(out, rules={k: bool(v) for k, v in ok.items()}, passed=bool(all(ok.values())))


def shares(all_, x):
    """Win, draw and defeat of the same decision in years before each one's, a third of a Test added to each."""
    out = []
    for y in x.year:
        p = all_[all_.year < y]
        n = np.array([(p.won == 100).sum(), p.drew.sum(), (p.won == 0).sum()]) + 1 / 3
        out.append(n / n.sum())
    return np.array(out)


def fix(e, x, road):
    """A follow-on's odds put right by earlier years' of the same road (as J.chase, without the lead)."""
    from scipy.optimize import minimize
    w, d = np.empty(len(x)), np.empty(len(x))
    for y in x.year.unique():
        p = e[(e.road == road) & (e.year >= 2009) & ((e.year < y) if y >= 2017 else (e.year < 2017) & (e.year != y))]
        at = np.where(p.drew == 1, 1, np.where(p.won == 100, 0, 2))
        def loss(b):
            a, c = J.bend(np.r_[b, 0], p['ew_' + road].to_numpy(), p['ed_' + road].to_numpy(), 300)
            return -np.log(np.stack([a, c, 1 - a - c], 1).clip(1e-4)[np.arange(len(p)), at]).sum() + .5 * (b @ b) / .75 ** 2
        b = minimize(loss, np.zeros(2), method='BFGS').x
        i = (x.year == y).to_numpy()
        w[i], d[i] = J.bend(np.r_[b, 0], x['ew_' + road].to_numpy()[i], x['ed_' + road].to_numpy()[i], 300)
    return w, d


def follow(e):
    o = pd.read_parquet(L.OUT / 'states.parquet', columns=['mid', 'inn', 'follow'])
    e = e.copy()
    e['road'] = np.where(e.mid.isin(o[o.follow & (o.inn == 2)].mid), 'ask', 'bat')
    e['won'], e['drew'] = np.where(e.end == 1, 50., np.where(e.end == 2 * e.side.rsub(1), 100., 0.)), (e.end == 1) * 1.      # the leading side's
    for road in ('ask', 'bat'):
        e['w_' + road], e['d_' + road] = fix(e, e, road)
        e['v_' + road] = 100 * (e['w_' + road] + e['d_' + road] / 2)
    return e


def gap(e, n=300):
    """Rule 2 for the follow-on, with the odds' own error in it: what asking was worth over batting again, a mean of 2017-2026. Each redraw takes the odds of one half
    of the earlier Tests, learns the corrections from 2009-2016 drawn again, and draws the Tests judged again."""
    from scipy.optimize import minimize
    past, now, rng, out = e[(e.year >= 2009) & (e.year < 2017)], e[e.year >= 2017], np.random.default_rng(1), []
    for s in range(n):
        tag, v, q = ('_a', '_b')[s % 2], {}, now.iloc[rng.integers(0, len(now), len(now))]
        for road in ('ask', 'bat'):
            p = past[past.road == road]
            p = p.iloc[rng.integers(0, len(p), len(p))]
            at = np.where(p.drew == 1, 1, np.where(p.won == 100, 0, 2))
            odds = lambda b, x: J.bend(np.r_[b, 0], x[f'ew_{road}{tag}'].to_numpy(), x[f'ed_{road}{tag}'].to_numpy(), 300)
            def loss(b):
                a, c = odds(b, p)
                return -np.log(np.stack([a, c, 1 - a - c], 1).clip(1e-4)[np.arange(len(p)), at]).sum() + .5 * (b @ b) / .75 ** 2
            w, d = odds(minimize(loss, np.zeros(2), method='BFGS').x, q)
            v[road] = 100 * (w + d / 2)
        out.append((v['ask'] - v['bat']).mean())
    return r1([np.mean(out), *np.percentile(out, [2.5, 97.5])])


def caution(k, g, f, years, inn, n=200):
    """Rule 2: the mean net a declaration, its range and the stresses."""
    i = (k.year.isin(years) & (k.inn == inn)).to_numpy()
    ok = k.like >= J.NEAR['least']
    whole = pd.MultiIndex.from_frame(k[k.end_row & ok & i][['mid', 'inn']])
    i = i & pd.MultiIndex.from_frame(k[['mid', 'inn']]).isin(whole)
    k, g = k[i].reset_index(drop=True), {a: b[i] for a, b in g.items()}
    cols = ['early', 'late', 'net']
    def once(tags, pairs, **a):
        return J.calls(J.price(k, g, f, tags=tags, **a)[0], pairs)
    base = once(('_a', '_b'), J.HALVES)
    rng, draws = np.random.default_rng(1), []
    for s in range(n):
        c = once(('_a', '_b'), J.HALVES, seed=s) if inn == 2 else base
        draws.append(c[cols].to_numpy()[rng.integers(0, len(c), len(c))].mean(0))
    lo, hi = np.percentile(draws, [2.5, 97.5], 0)
    out = dict(n=len(base), **{c: r1([base[c].mean(), lo[j], hi[j]]) for j, c in enumerate(cols)})
    out['bent'] = {name: round(float(once((t,), ((t, t),), **a).net.mean()), 2) for name, t, a in
                   (('as it is', '', {}), ('15 overs less', '_short', {}), ('15 overs more', '_long', {}), ('15% more runs', '_fast', {}), ('a draw worth a third', '', dict(draw=1 / 3)))}
    signs = list(out['bent'].values())
    out['says'] = 'too cautious' if lo[2] > 0 and min(signs) > 0 else 'too bold' if hi[2] < 0 and max(signs) < 0 else "can't tell"
    full = once(('',), (('', ''),))
    out['over_1'] = dict(late=int((full.late > 1).sum()), early=int((full.early > 1).sum()))
    return out


def captains():
    """{(match, side): captain} from the scorecards on file, to March 2024."""
    raw = root() / 'historical' / 'archive (2).zip'
    if not raw.exists():
        return {}
    with zipfile.ZipFile(raw) as z:
        c = pd.read_csv(z.open('test_Matches_Data.csv'), usecols=['Match ID', 'Team1 Name', 'Team2 Name', 'Team1 Captain', 'Team2 Captain'])
        p = pd.read_csv(z.open('players_info.csv'), usecols=['player_id', 'player_name']).drop_duplicates('player_id').set_index('player_id').player_name
    return {(str(m), t): p.get(int(w)) for a in '12' for m, t, w in zip(c['Match ID'], c[f'Team{a} Name'], c[f'Team{a} Captain']) if w == w}


def named(c):
    who, m = captains(), pd.read_parquet(L.OUT / 'matches.parquet').set_index('mid')
    return [who.get((x, m['first'][x] if s == 0 else m.other[x])) for x, s in zip(c.mid, c.side)]


def differ(c, least=6, n=2000):
    """Rule 3."""
    c = c[c.captain.notna()].sort_values(['date', 'mid']).reset_index(drop=True)
    x, era, who = c.net.to_numpy(), (c.year // 5).to_numpy(), c.captain.to_numpy()
    turn = c.groupby('captain').cumcount().to_numpy() % 2
    many = c.captain.map(c.captain.value_counts()).to_numpy() >= least
    names = pd.unique(who[many])
    def r(x):
        a = pd.Series(x[many]).groupby([who[many], turn[many]]).mean().unstack()
        return float(np.corrcoef(a[0], a[1])[0, 1])
    rng, got, fake = np.random.default_rng(1), r(x), []
    for _ in range(n):
        y = x.copy()
        for e in np.unique(era):
            j = np.flatnonzero(era == e)
            y[j] = x[rng.permutation(j)]
        fake.append(r(y))
    return dict(captains=len(names), declarations=int(many.sum()), r=round(got, 3), chance=round(float(np.percentile(fake, 95)), 3), p=round(float((np.array(fake) >= got).mean()), 4), passed=bool(got > np.percentile(fake, 95)))


def toss():
    """Rule 4."""
    o, m = L.read()
    with zipfile.ZipFile(root() / 'tests_json.zip') as z:
        t = [json.loads(z.read(f'{x}.json'))['info']['toss'] for x in m.mid]
    m['year'], m['bat'], first = m.date.str[:4].astype(int), [a['decision'] == 'bat' for a in t], np.array([a['winner'] for a in t]) == m['first']
    P = np.concatenate([L.ratings(m[m.year < y], m[m.year == y], .5 ** ((y - m[m.year < y].year.to_numpy()) / 4.)) for y in range(2009, m.year.max() + 1)])
    now = m[m.year >= 2009].copy()
    now['beyond'] = 100 * (np.where(now.end == 0, 1., np.where(now.end == 1, .5, 0)) - P[:, 0] - P[:, 1] / 2)      # the side batting first
    old = m[m.year < 2009]
    base = 100 * (np.where(old.end == 0, 1., np.where(old.end == 1, .5, 0)) - .5) - 0
    every = pd.concat([old.assign(beyond=base - 100 * (1 / (1 + 10 ** (-old.edge / 4)) - .5)), now])
    lean = []
    for y, c in zip(now.year, now.country):
        q = every[(every.year < y) & (every.country == c)].beyond
        lean.append(q.sum() / (len(q) + 20))
    now['lean'] = lean
    won = np.where(first[now.index], now.beyond, -now.beyond)                                                    # the toss winner's
    went = ((now.lean > 0) == now.bat).to_numpy()
    rng, d = np.random.default_rng(1), []
    for _ in range(2000):
        i = rng.integers(0, len(now), len(now))
        d.append(won[i][went[i]].mean() - won[i][~went[i]].mean())
    lo, hi = np.percentile(d, [2.5, 97.5])
    return dict(n=len(now), went=int(went.sum()), gain=r1([won[went].mean() - won[~went].mean(), lo, hi]), passed=bool(lo > 0 or hi < 0))


def main(look):
    years = range(2009, 2017) if look == 'practice' else range(2017, 2027)
    first = 2001 if look == 'final' else 2009
    k, g, f, _ = J.years(first, max(years))
    k0, g0, _, e = J.years(first, max(years), 'all_')
    i = ((k0.inn == 0) & C.closed(k0)).to_numpy()
    k, g = pd.concat([k, k0[i]], ignore_index=True), {n: np.concatenate([g[n], g0[n][i]]) for n in g}
    k = J.like(k)
    p, _ = J.price(k, g, f)
    c = J.calls(p)
    out = dict(years=[min(years), max(years)], right={}, caution={})
    for inn, name in ((2, 'third'), (0, 'first')):
        a = c[c.inn == inn]
        x = a[a.year.isin(years) & (a.like >= J.NEAR['least'])]
        out['right'][name] = right(x, x.dw, x.dd, shares(a, x), True)
        out['right'][name]['all'] = int(a.year.isin(years).sum())
        out['caution'][name] = caution(k, g, f, years, inn)
    e = follow(e)
    for road in ('ask', 'bat'):
        a = e[e.road == road]
        x = a[a.year.isin(years)]
        out['right'][road] = right(x, x['w_' + road], x['d_' + road], shares(a, x), False)
    x = e[e.year.isin(years)]
    lost = np.where(x.road == 'ask', x.v_bat - x.v_ask, x.v_ask - x.v_bat)
    out['follow'] = dict(n=len(x), asked=int((x.road == 'ask').sum()), better=r1(L.span(x.v_ask - x.v_bat)), lost={r: r1(L.span(np.maximum(lost[x.road == r], 0))) for r in ('ask', 'bat')})
    if look == 'final':
        out['follow']['gap'] = gap(e)
        a = p[(p.inn == 0) & (p.like >= J.NEAR['least'])]
        out['caution']['first']['withdrawn'] = dict(why='The odds hardly ever say close in a first innings, so the verdict was settled before any captain chose.', positions=len(a), close_better=round(float((a.D > a.O).mean()), 4))
        c['captain'] = named(c)
        out['captains'] = differ(c[(c.inn == 2) & (c.like >= J.NEAR['least'])])
        out['toss'] = toss()
        DEST.mkdir(parents=True, exist_ok=True)
        old = J.OUT / 'first_run.json'
        if old.exists():                                  # see WHAT HAPPENED: nine innings that weren't declarations were in it
            old = json.loads(old.read_text())
            verdicts = lambda x: [x['right'][k]['passed'] for k in ('third', 'first', 'ask', 'bat')] + [x['caution'][k]['says'] for k in ('third', 'first')] + [x[k]['passed'] for k in ('captains', 'toss')]
            out['first_run'] = dict(phantoms=9, same=verdicts(old) == verdicts(out), third=old['right']['third'], caution=old['caution']['third'], captains=old['captains'])
        (DEST / 'check.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    (J.OUT / f'{look}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out))


if __name__ == '__main__':
    main(sys.argv[1])
