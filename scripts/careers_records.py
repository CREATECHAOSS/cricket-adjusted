"""Were the odds on run records and big totals honest? Stands at the end of 2010, 2014 and 2018 like scripts/careers_test.py and asks, by the
end of 2026: would anybody then playing pass each side's career run record (somebody other than the holder, if he was still playing), and would
each man pass the big round numbers? `far` is the same for marks more than four times what he had: too bold, so the page gives no such odds. Nothing is tuned here: the model is as it was for the one look. Writes data/careers/tests/records.json.

    python scripts/careers_records.py
"""
import json

import numpy as np

from career_data import ROOT, load
from careers import Model, simulate

BIG = dict(test=(8000, 9000, 10000, 11000, 12000, 13000), odi=(8000, 9000, 10000, 11000, 12000, 13000), t20i=(2000, 2500, 3000, 3500, 4000))


def record_odds(had, team, who, more, side):
    """(holder, his runs, chance somebody else now playing ends above him, [(man, chance he ends above him)]) for one side (None: everybody)."""
    mine = np.ones(len(had), bool) if side is None else team == side
    holder = int(np.argmax(np.where(mine, had, -1)))
    j = np.where(who == holder)[0]
    mark = had[holder] + (more[j[0]] if len(j) else 0)
    men = np.where(mine[who] & (who != holder))[0]
    over = had[who[men]][:, None] + more[men] > mark
    return holder, int(had[holder]), float(over.any(0).mean()) if len(men) else 0., sorted(((int(who[m]), float(o)) for m, o in zip(men, over.mean(1))), key=lambda x: -x[1])


def bands(p, hit, edges=(0, .05, .2, .4, .6, .8, 1.01)):
    p, hit = np.array(p), np.array(hit, float)
    return [dict(low=a, high=min(b, 1), n=int(g.sum()), said=round(float(p[g].mean()), 3), happened=round(float(hit[g].mean()), 3)) for a, b in zip(edges, edges[1:]) if (g := (p >= a) & (p < b)).any()]


def main():
    odi, out, rec, big = load('odi'), {}, ([], []), ([], [])
    for f, cuts in (('test', (2010, 2014, 2018)), ('odi', (2010, 2014, 2018)), ('t20i', (2014, 2018))):
        c = odi if f == 'odi' else load(f)
        r, b, far, rows = ([], []), ([], []), ([], []), []
        for cut in cuts:
            m = Model(c, cut, Model(odi, cut) if f == 't20i' else None)
            o = simulate(m, 2026 - cut, 2000, 3)
            who, had, real = o['who'], c.y['runs'][:, :m.E].sum(1), c.y['runs'].sum(1)
            for side in [None, *np.where(c.full)[0]]:
                if side is not None and (m.team == side).sum() < 15:
                    continue
                holder, mark, p, men = record_odds(had, m.team, who, o['runs'], side)
                rivals = [w for w in who if w != holder and (side is None or m.team[w] == side)]
                fell = max((real[w] for w in rivals), default=0) > real[holder]
                r[0].append(p), r[1].append(fell)
                rows.append([cut, 'all' if side is None else c.teams[side], c.show[holder], mark, round(p, 3), int(fell)])
            for k in BIG[f]:
                near = (had[who] < k) & (had[who] >= .25 * k)
                b[0].extend((had[who][near][:, None] + o['runs'][near] >= k).mean(1)), b[1].extend(real[who][near] >= k)
                new = had[who] < .25 * k
                far[0].extend((had[who][new][:, None] + o['runs'][new] >= k).mean(1)), far[1].extend(real[who][new] >= k)
        out[f] = dict(records=dict(n=len(r[0]), said=round(sum(r[0]), 1), fell=int(sum(r[1])), brier=round(float(np.mean((np.array(r[0]) - r[1]) ** 2)), 4), bands=bands(*r), rows=rows),
                      big=dict(marks=BIG[f], n=len(b[0]), said=round(float(sum(b[0])), 1), passed=int(sum(b[1])), bands=bands(*b)),
                      far=dict(n=len(far[0]), said=round(float(sum(far[0])), 1), passed=int(sum(far[1]))))
        rec[0].extend(r[0]), rec[1].extend(r[1]), big[0].extend(b[0]), big[1].extend(b[1])
        print(f, {k: v for k, v in out[f]['records'].items() if k != 'rows'}, '\n   big', out[f]['big'], '\n   far', out[f]['far'])
        for x in rows:
            print('     ', x)
    out['all'] = dict(records=dict(n=len(rec[0]), said=round(sum(rec[0]), 1), fell=int(sum(rec[1])), bands=bands(*rec)), big=dict(n=len(big[0]), said=round(float(sum(big[0])), 1), passed=int(sum(big[1])), bands=bands(*big)))
    print(out['all'])
    (ROOT / 'data' / 'careers' / 'tests' / 'records.json').write_text(json.dumps(out, indent=1), encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
