"""The Arms Race: THE RULE, and the tests. Written on 28 December 2026 from seasons up to 2018 only, before any later season was read for this page.

    python scripts/heavy.py --need 1.5 scripts/arms_test.py forecast      # looked at once
    python scripts/heavy.py --need 1.5 scripts/arms_test.py why           # looked at once

1. THE FORECAST. From the end of each year 2018 to 2025, using only seasons finished by then, say each measure for each competition one, two and three seasons
   on (to 2026). Thirteen measures: runs an over, sixes and wickets an innings (120 balls), in all and in overs 1-6, 7-15 and 16-20, and the average full first
   innings. Judged one measure at a time, by the average of |said / was - 1|. A measure passes if
     a. its error is lower than "same as last year", and lower than a straight line (the better of one through five seasons and one through all);
     b. each lead stays above nothing in 9 of 10 redraws of the years being forecast (all competitions of a year move together);
     c. its 80% range held 70% to 90% of the time.
   Only passing measures are forecast on the page. If a parent fails and its phases pass, the phases are shown alone.
2. BIG TOTALS. The share of full first innings of 200 or more and of 220 or more: par's forecast, spread out as past totals were spread round their season's par. Passes
   if par passes and its Brier score beats last year's share for both. 250 and 300 are then given from the same sum; they're too rare to be tested, and the page says so.
3. THE BREAKDOWN. The matches are cut in two at random ten times and the breakdown made on each half. A part is published with its size if it has the same sign in
   both halves at least 9 times in 10 and its 95% range leaves out nothing; otherwise it's "too small to tell". The breakdown is published at all only if the parts of
   the two halves agree (r of 0.8 or more on average).
4. THE IMPACT SUB. The IPL's jump from 2023 against the other leagues, same men and same grounds. The range comes from the jumps every other league made at every
   other season, when nobody changed the rule. Published as an effect only if it's beyond 95% of those.
5. AHEAD OF THEIR TIME. A man or side is named only if the measure repeats between odd and even matches (r of 0.5 or more), at least 250 balls (sides 600), his
   lower figure (nine in ten) was still not reached by the whole game three seasons later. "Caught" is the first season the whole game got there.
6. IDEAS. "Spread", "died out", "went away" or "no clear change" by arms_why.fate: three seasons against three, beyond two errors.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import arms_why as W
from arms_data import MEASURES, balls, firsts, seasons
from arms_model import SCALE, forecast

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'arms-race'
FIRST, FINAL = 2018, 2026


def rivals(r, last, h):
    """What the simple guesses say for one competition: the same as last year; a straight line through its last five seasons; one through all of them."""
    r = r[r.season <= last]
    v, y = r.value.to_numpy(), r.season.to_numpy()
    line = lambda k: np.polyval(np.polyfit(y[-k:], v[-k:], 1), last + h) if len(v[-k:]) > 2 else v[-1]
    return v[-1], line(5), line(len(v))


def marks(s, origins, final, scale=None, measures=MEASURES):
    out = []
    for m in measures:
        r = s[s.measure == m]
        for o in origins:
            f, info = forecast(r, o, 3, scale or SCALE[m])
            for c, x in f.items():
                k = r[r.comp == c].sort_values('season')
                if k[k.season <= o].season.max() != o:                                # only competitions played that year
                    continue
                for h in (1, 2, 3):
                    now = k[k.season == o + h]
                    if o + h > final or now.empty:
                        continue
                    q = np.quantile(x[:, h - 1], [.1, .5, .9])
                    out.append((m, c, o, h, now.value.iloc[0], q[1], *rivals(k, o, h), q[0], q[2], info['fade']))
    return pd.DataFrame(out, columns='measure comp origin ahead was said same line5 line lo hi fade'.split())


def judge(a, rng):
    out = {}
    for m, x in a.groupby('measure', sort=False):
        e = {k: (x[k] / x.was - 1).abs().to_numpy() for k in ('said', 'same', 'line5', 'line')}
        line = min(('line5', 'line'), key=lambda k: e[k].mean())
        years = (x.origin + x.ahead).to_numpy()
        ys = np.unique(years)
        leads = {k: np.array([v[years == y].sum() for y in ys]) for k, v in dict(same=e['same'] - e['said'], line=e[line] - e['said']).items()}
        size = np.array([(years == y).sum() for y in ys])
        pick = rng.integers(0, len(ys), (4000, len(ys)))
        boot = {k: v[pick].sum(1) / size[pick].sum(1) for k, v in leads.items()}
        held = float(((x.was >= x.lo) & (x.was <= x.hi)).mean())
        rules = dict(a=bool(e['said'].mean() < min(e['same'].mean(), e[line].mean())), b=bool(min((b > 0).mean() for b in boot.values()) >= .9), c=.7 <= held <= .9)
        out[m] = dict(n=len(x), error=round(100 * e['said'].mean(), 2), same=round(100 * e['same'].mean(), 2), line=round(100 * e[line].mean(), 2),
                      sure=[round(float((boot[k] > 0).mean()), 3) for k in ('same', 'line')], held=round(held, 3), bias=round(100 * float((x.said / x.was - 1).mean()), 2),
                      by=[[round(100 * float(e[k][x.ahead == h].mean()), 2) for k in ('said', 'same', line)] for h in (1, 2, 3)], rules=rules, passed=all(rules.values()))
    return out


def big(d, s, origins, final, marks_=(200, 220)):
    """Chances of a big first innings."""
    f, r = firsts(d), s[s.measure == 'par']
    f = f.assign(part=f.t / f.groupby(['comp', 'season']).t.transform('mean'))
    rows = []
    for o in origins:
        x, _ = forecast(r, o, 3, SCALE['par'])
        shape = np.random.default_rng(o).choice(f.part[f.season <= o], 2000)
        for c, p in x.items():
            last = f[(f.comp == c) & (f.season == o)].t
            for h in (1, 2, 3):
                now = f[(f.comp == c) & (f.season == o + h)].t
                if o + h <= final and len(now) >= 10 and len(last) >= 10:
                    for k in marks_:
                        q, g, w = float((p[:, h - 1] * shape >= k).mean()), float((last >= k).mean()), float((now >= k).mean())
                        rows.append((k, len(now), q, g, w))
    a = pd.DataFrame(rows, columns=['k', 'n', 'said', 'same', 'was'])
    return {str(k): dict(n=int(x.n.sum()), said=round(float((x.said * x.n).sum() / x.n.sum()), 4), was=round(float((x.was * x.n).sum() / x.n.sum()), 4),
                         error=round(float(((x.said - x.was) ** 2 * x.n).sum() / x.n.sum()), 5), same=round(float(((x.same - x.was) ** 2 * x.n).sum() / x.n.sum()), 5))
            for k, x in a.groupby('k')}


def save(part, d):
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / 'check.json'
    old = json.loads(p.read_text(encoding='utf-8')) if p.exists() else {}
    old[part] = d
    p.write_text(json.dumps(old, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(d))


def run_forecast():
    d = balls(FINAL)
    s = seasons(d)
    a = marks(s, range(FIRST, FINAL), FINAL)
    save('forecast', judge(a, np.random.default_rng(1)))
    save('big', big(d, s, range(FIRST, FINAL), FINAL))


def run_why(cuts=10):
    d = W.extra(balls(FINAL))
    parts = W.design(d)
    whole = W.split(d, parts, np.ones(len(d), bool))
    names = [c for c in whole.columns if c not in ('comp', 'price')]
    rng = np.random.default_rng(3)
    halves = []
    for _ in range(cuts):
        side = rng.integers(0, 2, d.match.max() + 1)[d.match].astype(bool)
        halves.append([W.split(d, parts, k)[names].mean() for k in (side, ~side)])
    parts_ = [n for n in names if n != 'all']
    r = float(np.mean([np.corrcoef(x[parts_], y[parts_])[0, 1] for x, y in halves]))
    out = {}
    for n in names:
        err = float(np.sqrt(np.mean([(x[n] - y[n]) ** 2 for x, y in halves])) / 2)       # half the gap between halves is the whole's error
        across = float(whole[n].std() / len(whole) ** .5)                               # and competitions differ
        e = max(err, across)
        v = float(whole[n].mean())
        same = float(np.mean([x[n] * y[n] > 0 for x, y in halves]))
        out[n] = dict(size=round(v, 3), low=round(v - 1.96 * e, 3), high=round(v + 1.96 * e, 3), same=same, passed=bool(same >= .9 and abs(v) > 1.96 * e))
    save('why', dict(before=W.BEFORE, after=W.AFTER, r=round(r, 3), passed=r >= .8, price=round(float(whole.price.iloc[0]), 2), parts=out,
                     comps={c: {n: round(float(x[n]), 3) for n in names} for c, x in whole.set_index('comp').iterrows()}))
    j, _ = W.jumps(d, parts)
    me = float(j[(j.comp == 'IPL') & (j.cut == 2023)].jump.iloc[0])
    fake = j[~((j.comp.isin(['IPL', 'SMA'])) & (j.cut >= 2021))].jump
    half = float(np.quantile(fake.abs(), .95))
    sma = j[(j.comp == 'SMA') & (j.cut == 2023)].jump
    save('impact', dict(jump=round(me, 3), low=round(me - half, 3), high=round(me + half, 3), placebos=len(fake), passed=abs(me) > half,
                        sma=round(float(sma.iloc[0]), 3) if len(sma) else None))
    styles = {}
    for key, least in (('striker_id', 250), ('bat', 600)):
        for k in W.STYLES:
            a, lvl = W.ahead(d, k, key, least)
            x = a.dropna(subset=['h0', 'h1'])
            x = x[x.season % 3 == 0]                                                    # so no season is counted twice
            styles[f'{key}:{k}'] = dict(n=len(x), r=round(float(np.corrcoef(x.h0, x.h1)[0, 1]), 3), level={int(y): round(float(v), 4) for y, v in lvl.items()})
            styles[f'{key}:{k}']['passed'] = styles[f'{key}:{k}']['r'] >= .5
    save('ahead', styles)


if __name__ == '__main__':
    {'forecast': run_forecast, 'why': run_why}[sys.argv[1]]()
