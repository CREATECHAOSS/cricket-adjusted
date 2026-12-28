"""World Cup 2027: the page's data. Needs worldcup_data.py's tables, data/world-cup/settings.json and node.

    python scripts/heavy.py scripts/worldcup_build.py            # writes data/world-cup/{cup,past}.json; about a minute
    python scripts/worldcup_build.py --freeze                    # once: data/forecasts/world_cup_2027.json, kept as it was to be marked in November 2027

The page shows the frozen forecast. Running this again after new matches changes cup.json only with --again, so nothing moves by accident.
"""
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import worldcup as w  # noqa: E402

MADE = '2026-12-28'
FROZEN = w.ROOT / 'data' / 'forecasts' / 'world_cup_2027.json'
BELIEVE = 40           # matches of doubt when one man is swapped for another. How men of 1983-2006 did in the next 6 to 12 months chose it
UNIT = .1524           # margin, as a share of a usual total, for each step of log odds
OFF = .032             # ODIs in South Africa and Zimbabwe since 1990 without a result
SPREAD = dict(eve=.277, nine=.335, now=.378)          # worldcup.spread(): on 1993-2006 for the past World Cups, on 2007-26 for the next one
GROUPS = [['India', 'Australia', 'Pakistan', 'Afghanistan', 'Zimbabwe', 'Qualifier A'], ['New Zealand', 'South Africa', 'Sri Lanka', 'England', 'Bangladesh', 'Qualifier B']]
QUALIFIER = ['West Indies', 'Ireland', 'United States of America', 'Scotland', 'Netherlands', 'Oman', 'Nepal', 'United Arab Emirates', 'Namibia', 'Jersey']
HOME = {'South Africa': True, 'Zimbabwe': ['group'], 'Namibia': ['super series']}
Z, WI, SL, NZ, SA, UAE = 'Zimbabwe', 'West Indies', 'Sri Lanka', 'New Zealand', 'South Africa', 'United Arab Emirates'
E, A, I, P, B, K = 'England', 'Australia', 'India', 'Pakistan', 'Bangladesh', 'Kenya'
# year: first day, last day, hosts, format, groups, winner, beaten finalist, beaten semi-finalists
PAST = {
    1983: ('1983-06-09', '1983-06-25', [E], dict(format='semis', legs=2), [[E, P, NZ, SL], [WI, I, A, Z]], I, WI, [E, P]),
    1987: ('1987-10-08', '1987-11-08', [I, P], dict(format='semis', legs=2), [[I, A, NZ, Z], [E, P, WI, SL]], A, E, [I, P]),
    1992: ('1992-02-22', '1992-03-25', [A, NZ], dict(format='league'), [[A, NZ, E, P, SA, WI, I, SL, Z]], P, E, [NZ, SA]),
    1996: ('1996-02-14', '1996-03-17', [I, P, SL], dict(format='quarters'), [[SL, A, I, WI, Z, K], [SA, P, NZ, E, UAE, 'Netherlands']], SL, A, [I, WI]),
    1999: ('1999-05-14', '1999-06-20', [E], dict(format='carry', through=3), [[SA, I, Z, E, SL, K], [P, A, NZ, WI, B, 'Scotland']], A, P, [NZ, SA]),
    2003: ('2003-02-09', '2003-03-23', [SA, Z, K], dict(format='carry', through=3, win=4, small=1), [[A, I, Z, E, P, 'Netherlands', 'Namibia'], [SL, K, NZ, WI, SA, 'Canada', B]], A, I, [SL, K]),
    2007: ('2007-03-13', '2007-04-28', [WI], dict(format='carry', through=2), [[A, SA, 'Netherlands', 'Scotland'], [SL, B, I, 'Bermuda'], [NZ, E, K, 'Canada'], [WI, 'Ireland', P, Z]], A, SL, [NZ, SA]),
    2011: ('2011-02-19', '2011-04-02', [I, SL, B], dict(format='quarters'), [[P, SL, A, NZ, Z, 'Canada', K], [SA, I, E, WI, B, 'Ireland', 'Netherlands']], I, SL, [P, NZ]),
    2015: ('2015-02-14', '2015-03-29', [A, NZ], dict(format='quarters'), [[NZ, A, SL, B, E, 'Afghanistan', 'Scotland'], [I, SA, P, WI, 'Ireland', Z, UAE]], A, NZ, [I, SA]),
    2019: ('2019-05-30', '2019-07-14', [E], dict(format='league'), [[E, NZ, I, A, SA, P, WI, SL, B, 'Afghanistan']], E, NZ, [I, A]),
    2023: ('2023-10-05', '2023-11-19', [I], dict(format='league'), [[I, SA, A, NZ, P, 'Afghanistan', E, B, SL, 'Netherlands']], A, I, [NZ, SA]),
}


def world(m, men, S, until):
    W = w.World(S)
    for i in range(int(np.searchsorted(m.date.to_numpy(), until))):
        W.add(w.DAY[i], (w.T0[i], w.T1[i]), w.RES[i], w.MAR[i], w.HOM[i], men[i])
    return W


def weights(F, dates, cols, until):
    old = dates[F.i.to_numpy()] < until
    return w.fit(F.loc[old, cols].to_numpy(float), F.y.to_numpy()[old])


def cup(W, b, cols, sides, homes, spread, **more):
    at = [('side', 'men', 'elo').index(c) for c in cols if c != 'home']
    s = {t: float(np.dot(b[:-1], np.array(W.see(t))[at])) for t in sides}
    mid = float(np.mean(sorted(s.values())[-8:]))
    return dict(sides={t: dict(s=round(v - mid, 3), home=homes.get(t, False)) for t, v in s.items()}, homeEdge=round(float(b[-1]), 3), spread=spread, unit=UNIT, off=OFF, **more)


def play(jobs):
    f = w.DATA / 'jobs.json'
    f.write_text(json.dumps(jobs), encoding='utf-8')
    return json.loads(subprocess.run(['node', str(w.ROOT / 'scripts' / 'worldcup_play.js'), str(f)], capture_output=True, text=True, check=True, encoding='utf-8').stdout)


def squads(W, sides, names, m, men):
    """The eleven who have played most lately and the next men, each with his chance of a place and his worth a match in runs against an even share."""
    out = {}
    played = {}
    for i, t in enumerate(zip(w.T0, w.T1)):
        for s in (0, 1):
            for q in men[i][s]:
                played[q[0]] = played.get(q[0], 0) + 1
    for t in sides:
        rows = []
        for p, c in list(W.eleven(t).items())[:22]:
            v = W.V.get(p)
            if v is None:
                continue
            worth = (v[0] + v[1] - v[2] * W.R[t] / 11) / (v[2] + BELIEVE)
            rows.append([names.get(p, p.split(':')[-1]), round(float(c), 2), round(worth * 260, 1), played.get(p, 0), round(worth / UNIT, 4)])
        out[t] = rows
    return out


def check_past(m):
    """The groups and hosts above against the matches on file."""
    for y, (a, b, hosts, fmt, groups, *_rest) in PAST.items():
        d = m[(m.date >= a) & (m.date <= b)]
        have = {frozenset(q) for q in zip(d.t0, d.t1)}
        want = {frozenset((g[i], g[j])) for g in groups for i in range(len(g)) for j in range(i)}
        gone = want - have
        assert len(gone) <= 3, (y, gone)
        if gone:
            print(y, 'not on file (washed out or forfeited):', [' v '.join(sorted(q)) for q in gone])
        last = d.iloc[-1]
        assert {last.t0, last.t1} == {_rest[0], _rest[1]}, (y, last.to_dict())


def main():
    S = json.loads((w.OUT / 'settings.json').read_text())
    m, men = w.load('2026-12-31')
    w.arrays(m)
    check_past(m)
    dates, names = m.date.to_numpy(), json.loads((w.DATA / 'names.json').read_text(encoding='utf-8'))
    far, near, every = w.ahead(m, men, S), w.ahead(m, men, S, w.quarters), w.SETS['all']
    W = world(m, men, S, '2027')
    now = cup(W, weights(far, dates, every, '2027'), every, [t for g in GROUPS for t in g if 'Qual' not in t] + QUALIFIER, HOME, SPREAD['now'], format='super7', through=3, legs=1, groups=GROUPS, qualifier=QUALIFIER)
    jobs, past = {'now': dict(cup=now, n=100000, worlds=400, each=1000)}, {}
    for y, (a, b, hosts, fmt, groups, *_rest) in PAST.items():
        sides, homes = [t for g in groups for t in g], dict.fromkeys(hosts, True)
        nine = str(np.datetime64(a) - 274)
        for tag, day, F, cols in (('eve', a, near, every), ('nine', nine, far, every), ('elo', a, near, w.SETS['elo'])):
            c = cup(world(m, men, S, day), weights(F, dates, cols, day), cols, sides, homes, SPREAD['eve' if tag == 'elo' else tag], groups=groups, **fmt)
            jobs[f'{y} {tag}'] = dict(cup=c, n=20000)
    got = play(jobs)
    r3 = lambda v: [round(x, 4) for x in v]
    for y, (a, b, hosts, fmt, groups, won, lost, semis) in PAST.items():
        o = {tag: {t: r3(v[3:]) for t, v in got[f'{y} {tag}']['odds'].items()} for tag in ('eve', 'nine', 'elo')}
        order = sorted(o['eve'], key=lambda t: -o['eve'][t][2])
        past[y] = dict(hosts=hosts, start=a, won=won, lost=lost, semis=semis, seen=y < 2007, cup=jobs[f'{y} eve']['cup'], odds=o, place=order.index(won) + 1)
        print(y, won, {tag: round(100 * v[won][2], 1) for tag, v in o.items()}, 'even', round(100 / len(order), 1), [(t, round(100 * o['eve'][t][2])) for t in order[:4]])
    (w.OUT / 'past.json').write_text(json.dumps(past, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    show = dict(made=MADE, upto=str(dates[-1]), cup=now, odds={t: r3(v) for t, v in got['now']['odds'].items()}, ranges={t: [r3(q) for q in v] for t, v in got['now']['ranges'].items()},
                men=squads(W, now['sides'], names, m, men))
    f = w.OUT / 'cup.json'
    if not f.exists() or '--again' in sys.argv:
        f.write_text(json.dumps(show, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    if '--freeze' in sys.argv:
        assert not FROZEN.exists(), 'already frozen'
        FROZEN.write_text(json.dumps(dict(note='World Cup 2027 as forecast on the day in "made", from ODIs up to "upto". Never changed: to be marked when the World Cup is over. '
                                               'odds: main draw or play-in, group stage, Super 7, semi-final, final, title.', **show), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    for t, v in sorted(show['odds'].items(), key=lambda q: -q[1][5]):
        print(f'{t:28}', now['sides'][t]['s'], [round(100 * x, 1) for x in v], show['ranges'][t])


if __name__ == '__main__':
    main()
