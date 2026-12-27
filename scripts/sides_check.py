"""Does the moving rating of sides.py see results coming, on matches it never saw?

    python scripts/heavy.py scripts/sides_check.py [TEST ODI T20I LEAGUES]          # the years the settings were chosen on
    python scripts/heavy.py scripts/sides_check.py --final                          # the years kept for one last look -> data/sides/check.json

Three forecasts of every match, each from earlier matches only:
    home    who is at home, and nothing else
    elo     a plain Elo with its step, its home edge and its start for newcomers tuned on the same years as the rating
    rating  sides.py: margins, a home edge for each country, the elevens, and strengths that drift
All three turn a lead into odds with the same few constants, learnt afresh each year from the years before. In Tests the odds are of a win, a draw
and a defeat, and all three know how often matches were drawn lately, in the game and in that country, so none gains from draws alone. Ties in
one-day matches aren't scored. The score is the log loss (times 1,000, lower is better).

The rule, written before any match from FINAL on was looked at (2021 on; 2023 on for T20Is, whose associates only began in 2019). A group is
published only if
(1) the rating's loss is lower than Elo's and than the home side's, on the years for tuning and again on the last look;
(2) over all those years together the 90% range of its lead over Elo is above 0;
(3) on the last look its odds are honest: stretched by the best factor afterwards, that factor is between .8 and 1.25.
In T20Is (1) must also hold for matches between full members alone, because meetings of very unequal associates are easy to call. In the leagues it
must also hold without the Syed Mushtaq Ali Trophy, whose 38 state sides are just as unequal.
"""
import json
import sys

import numpy as np

from sides import DATA, ELO, FINAL, SET, Games, draws, elo, eleven, forecast, kalman, learn, loss, odds
from wins_data import ROOT
from cricsheet_io import FULL_MEMBERS

FROM = {'TEST': 1900, 'ODI': 1980, 'T20I': 2009, 'LEAGUES': 2011}
WARM = {'TEST': 1884, 'ODI': 1974, 'T20I': 2006, 'LEAGUES': 2008}


def gap(d, seed=1, deals=2000):
    """Mean of d with its 90% range, matches dealt again."""
    rng = np.random.default_rng(seed)
    b = np.array([rng.choice(d, len(d)).mean() for _ in range(deals)])
    return [round(float(v), 1) for v in (d.mean(), *np.quantile(b, (.05, .95)))]


def check(name, final=False):
    s = dict(SET[name])
    F = Games(name, 9999 if final else FINAL[name] - 1)
    x, H = eleven(F, *s.pop('elevens')), F.only()
    D = draws(H) if name == 'TEST' else None
    lead = dict(home=H.home + 1e-9 * np.arange(H.M), elo=elo(H, **ELO[name]), rating=kalman(H, x[H.keep], **s)[0])
    years = range(FROM[name], H.year.max() + 1)
    P = {k: forecast(H, d, D, years, WARM[name]) for k, d in lead.items()}
    scored = (H.year >= FROM[name]) & ((H.res != .5) | (name == 'TEST'))
    full = H.m.t0.isin(FULL_MEMBERS).to_numpy() & H.m.t1.isin(FULL_MEMBERS).to_numpy()
    L = {k: 1000 * loss(p, H.res) for k, p in P.items()}
    out = {}
    late = H.year >= FINAL[name]
    parts = dict(tuning=scored & ~late, **(dict(last=scored & late, together=scored) if final else {}))
    if name in ('T20I', 'LEAGUES'):
        close = full if name == 'T20I' else (H.m.comp != 'SMA').to_numpy()
        parts.update({k + '_close': v & close for k, v in list(parts.items())})
    for k, on in parts.items():
        out[k] = dict(matches=int(on.sum()), first=int(H.year[on].min()), last=int(H.year[on].max()), **{m: round(float(v[on].mean()), 1) for m, v in L.items()},
                      over_elo=gap((L['elo'] - L['rating'])[on]), over_home=gap((L['home'] - L['rating'])[on]),
                      right=round(float(np.mean(P['rating'][on].argmax(1) == np.where(H.res[on] == 1, 0, np.where(H.res[on] == 0, 2, 1)))), 3))
    if final:
        on = parts['last']
        c = learn(lead['rating'], D, H.res, scored & ~late)
        f = np.linspace(.4, 2, 161)
        out['stretch'] = round(float(f[np.argmin([loss(odds(np.r_[c[0] * k, c[1:]], lead['rating'][on], None if D is None else D[on]), H.res[on]).mean() for k in f])]), 2)
        beats = lambda v: v['rating'] < min(v['elo'], v['home'])
        need = [v for k, v in out.items() if k in ('tuning', 'last', 'tuning_close', 'last_close')]
        out['passed'] = bool(all(beats(v) for v in need) and out['together']['over_elo'][1] > 0 and .8 <= out['stretch'] <= 1.25)
    return out


if __name__ == '__main__':
    final = '--final' in sys.argv
    names = [a for a in sys.argv[1:] if a in SET] or list(SET)
    res = {}
    for n in names:
        res[n] = check(n, final)
        print(n, json.dumps(res[n]), flush=True)
    if final and len(names) == len(SET):
        (ROOT / 'data' / 'sides').mkdir(parents=True, exist_ok=True)
        (ROOT / 'data' / 'sides' / 'check.json').write_text(json.dumps(res, indent=1) + '\n', encoding='utf-8', newline='\n')
