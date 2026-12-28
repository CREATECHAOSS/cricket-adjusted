"""The IPL of 2027, called before it starts: The Selection Room's odds, made as bold as the IPL deserves, and frozen in The Ledger.

    python scripts/even_ipl.py size        # how bold -> data/even/ipl.json
    python scripts/even_ipl.py freeze      # once -> data/ledger/frozen/ipl-2027.json

Why it's needed: in 2021 to 2026 The Selection Room's odds for the IPL did no better than 50-50 (scripts/even_suspects.py says what we make of it).

THE RULE, written on 29 December 2026, before `size` was run.
  The odds. Each club's best side from its 2027 squad, its own strength and its home grounds, as The Selection Room has them on the day, for any two
  clubs at any ground. Their log-odds are multiplied by one number, how bold they should be. It comes from two things. What the other leagues say
  (all but the Syed Mushtaq Ali Trophy, which has a scale of its own): the average best multiplier, and how much leagues differ in it. And the IPL's own
  matches of 2015 to 2026. The answer is the middle of what fits both, between 0 (say 50-50 every time) and 1.5.
  2021 to 2026 is used to learn from, so nothing is claimed from those years.
  The marks. Every IPL match of 2027 with a winner, by log-loss, against 50-50. Also shown: the odds as they were, not made less bold.
  Success in 2027 is a lower log-loss than both 50-50 and the odds as they were. That is a weak test, and `size` works out beforehand how
  often luck alone would pass it. We may say our IPL odds work only when the 95% range of the lead over 50-50, over all matches called ahead like
  this from 2027 on, is above 0. `size` works out how many seasons that should take.
"""
import datetime
import json
import subprocess
import sys

import numpy as np
import pandas as pd

from even_model import ROOT, WORK, load

OUT, FACTORS = ROOT / 'data' / 'even' / 'ipl.json', np.linspace(-3, 5, 1601)
NODE = """const S=require('./assets/selection-core.js'),D=JSON.parse(require('fs').readFileSync('data/selection/men.json','utf8')),C=D.comps.IPL,o={};
for(const [k,c] of Object.entries(C.clubs)){const q=S.men(c,D.keys);o[k]={lead:c.s+S.worth(c.best.map((i)=>q[i]),D.faced),at:c.at}}
console.log(JSON.stringify({scale:C.scale,home:C.home,upto:D.last,clubs:o}))"""


def fits(g):
    """How likely each multiplier is, from matches alone: its middle and spread."""
    x, r = np.log(g.p / (1 - g.p)).to_numpy(), g.res.to_numpy()
    l = np.array([-np.logaddexp(0, np.where(r == 1, -f, f) * x).sum() for f in FACTORS])
    w = np.exp(l - l.max())
    m = (w * FACTORS).sum() / w.sum()
    return float(m), float(np.sqrt((w * (FACTORS - m) ** 2).sum() / w.sum()))


def bold(d):
    """The multiplier for the IPL, and what went into it."""
    L = {c: fits(g) for c, g in d[(d.comp != 'SMA') & (d.year >= 2015)].groupby('comp')}
    m, e = np.array([v for c, v in L.items() if c != 'IPL']).T
    w = 1 / e ** 2
    q = (w * (m - (w * m).sum() / w.sum()) ** 2).sum()
    t2 = max((q - len(m) + 1) / (w.sum() - (w ** 2).sum() / w.sum()), 0)                      # how much leagues differ, beyond luck
    w = 1 / (e ** 2 + t2)
    prior, v = (w * m).sum() / w.sum(), 1 / w.sum() + t2
    own = L['IPL']
    a = 1 / v, 1 / own[1] ** 2
    k = (a[0] * prior + a[1] * own[0]) / sum(a)
    return dict(others=[round(float(prior), 3), round(float(v ** .5), 3)], ipl=[round(x, 3) for x in own], bold=round(float(np.clip(k, 0, 1.5)), 3), leagues={c: [round(x, 2) for x in v] for c, v in L.items()})


def odds(F, a, b, ground, how='bold'):
    """The chance that a beats b. how: 'bold' as frozen, 'as_it_was' without the multiplier."""
    A, B = F['clubs'][a], F['clubs'][b]
    d = A['lead'] - B['lead'] + F['home'] * (A['at'].get(ground, 0) - B['at'].get(ground, 0))
    return 1 / (1 + np.exp(-F['scale'] * d * (F['bold'] if how == 'bold' else 1)))


def clubs():
    return json.loads(subprocess.run(['node', '-e', NODE], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True).stdout)


def fixtures(F):
    """Every pair twice, once at each side's main ground: near enough to a season."""
    top = {c: max(v['at'], key=v['at'].get, default='') for c, v in F['clubs'].items()}
    return [(a, b, top[a]) for a in F['clubs'] for b in F['clubs'] if a != b]


def luck(F, n=74, tries=40_000, seed=3):
    """How often success comes by luck alone, how often if our odds are right, and the seasons it takes to be sure."""
    rng, x = np.random.default_rng(seed), np.array([np.log(p / (1 - p)) for p in (odds(F, *f) for f in fixtures(F))])
    m = x[rng.integers(0, len(x), (tries, n))]
    out = {}
    for k, true in (('if_luck', 0 * m), ('if_right', m)):
        won = rng.random(m.shape) < 1 / (1 + np.exp(-true))
        s = np.where(won, 1, -1)
        l, was = (np.logaddexp(0, -s * v).mean(1) for v in (m, m / F['bold']))
        out[k] = dict(beats_even=round(float((l < np.log(2)).mean()), 3), success=round(float(((l < np.log(2)) & (l < was)).mean()), 3), favourites=round(float((won == (m > 0)).mean()), 3))
    p = 1 / (1 + np.exp(-x))
    gain = np.log(2) + p * np.log(p) + (1 - p) * np.log(1 - p)
    var = (p * (1 - p) * x ** 2 + gain ** 2).mean() - gain.mean() ** 2
    out['seasons'] = round(float((1.96 + .84) ** 2 * var / gain.mean() ** 2 / n))              # an 80% chance that the range is above 0
    return out


def frozen_part():
    s = json.loads(OUT.read_text(encoding='utf-8'))
    F = clubs()
    for c in F['clubs'].values():
        c['lead'] = round(c['lead'], 4)
    return dict(F, bold=s['bold'])


def main(what):
    if what == 'size':
        z = np.load(WORK / 'sel.npz')
        d = load().merge(pd.DataFrame(dict(mk=z['mk'], p=z['P'][:, 0] / (z['P'][:, 0] + z['P'][:, 2]))), on='mk')
        s = bold(d[(d.res != .5) & d.p.notna()])
        OUT.write_text(json.dumps(s, indent=1) + '\n', encoding='utf-8', newline='\n')
        s.update(luck(frozen_part()))
        OUT.write_text(json.dumps(s, indent=1) + '\n', encoding='utf-8', newline='\n')
        print(json.dumps(s))
    else:
        import ledger
        s, F = json.loads(OUT.read_text(encoding='utf-8')), frozen_part()
        pct = lambda v: f'{100 * v:.0f}'
        ledger.lock(dict(
            id='ipl-2027', kind='ipl', title='The IPL of 2027', made=str(datetime.date.today()), upto=F['upto'], page='selection/', by='refresh', first='2027-03-01', last='2027-06-30', count=74,
            says='The chance each club wins, for any two clubs at any ground, from the best side in its 2027 squad. The clubs are so level that every chance here is close to 50%.',
            rule='Every IPL match of 2027 with a winner is marked, whoever plays. It counts as a success if these odds beat both 50-50 and the same odds before we made them less bold, over the whole season.',
            guess='50-50 every time.',
            note=f'One season can’t settle this. If these odds are worth nothing they still beat 50-50 in {pct(s["if_luck"]["beats_even"])}% of seasons, and if they are exactly right, in only {pct(s["if_right"]["beats_even"])}%. '
                 f'The double test in the rule is passed about {pct(s["if_luck"]["success"])}% of the time in both cases, so passing it would prove nothing. At this rate it would take hundreds of seasons to be sure. '
                 'In 2021 to 2026 The Selection Room’s odds did no better than 50-50 in the IPL.',
            **{k: F[k] for k in ('scale', 'home', 'bold', 'clubs')}))


if __name__ == '__main__':
    main(sys.argv[1])
