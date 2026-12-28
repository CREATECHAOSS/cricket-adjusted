"""The end of a chase in The Long Game: the old odds against the race of runs and wickets that The Greatest Matches uses (great_tests.finish).

    python scripts/heavy.py --need 1.5 scripts/long_chase.py practice     # 2009-2016, where the race was designed
    python scripts/heavy.py --need 1.5 scripts/long_chase.py final        # 2017-2026 -> .refresh/long/chase_final.json

WHY. The Long Game counts runs in fours and treats a last pair much like any other. In 2009-2016 sides with 50 or fewer to get that it
gave about 70% won half the time. The race replaces its odds in the fourth innings: all of it with 50 or fewer wanted, none of it over
100, a mix between. The chance of a draw stays as it was, and so does every other position.

THE RULE, written on 28 December 2026 before the new odds were scored as The Long Game was, over by over. The race is not touched again.
Positions, Tests, years and scoring are those of long_game.py: 390 Tests of 2017-2026, each read from earlier years only. The new odds
replace the old on the page if all of these hold there:
  1. they pass every one of long_game.py's four rules, as the old ones did
  2. overall, every Test counting once, their log-loss is no higher than the old one's
  3. in tight chases, 100 or fewer wanted in the fourth innings, every over counting the same, their log-loss is lower with a 95% range
     clear of zero (whole Tests drawn again), and with 50 or fewer wanted it is lower on the average
If any fails the page keeps the old odds.

THIS IS NOT A FRESH LOOK. The same Tests were opened once for The Long Game, and once for The Greatest Matches, ball by ball, where the
race was ahead by 0.049 (0.012 to 0.097) within 100 runs. So 3 is likely to pass, and is a check that it holds over by over; 1 and 2
are the open questions. The race was designed on 2009-2016 alone. Only Tests from 2027 can be new.
"""
import json
import sys

import numpy as np

import long_game as L
from great_test import span
from great_tests import finish
from great_tests import read as every_ball

ODDS = ['a', 'd', 'b']


def compare(s, R, new):
    """Old against new. s: positions; R: the odds long_game.judge takes; new: the odds with the race in."""
    y, old = s.end.to_numpy(), L.loss(R['model'], s.end.to_numpy())
    gain, need = old - L.loss(new, y), 1 - s['lead'].to_numpy()
    J = L.judge(s, {**R, 'model': new})
    out = dict(judge=J, old=round(float(L.per_match(s, old).mean()), 4), new=J['loss']['model'], ahead=[round(v, 4) for v in L.span(L.per_match(s, gain))])
    for n in (100, 50):
        k = ((s.inn == 3) & (need > 0) & (need <= n)).to_numpy()
        out[str(n)] = dict(tests=int(s.mid[k].nunique()), old=round(float(old[k].mean()), 4), new=round(float((old - gain)[k].mean()), 4), ahead=[round(v, 4) for v in span(gain[k], s.mid.to_numpy()[k])])
    out['rules'] = {'1 passes the four rules': J['passed'], '2 no worse overall': out['ahead'][0] >= 0, '3 better in tight chases': out['100']['ahead'][1] > 0 and out['50']['ahead'][0] > 0}
    out['passed'] = all(out['rules'].values())
    return out


def main(look):
    o, m = L.read()
    s, R = L.forecast(o, m, L.BUILD if look == 'practice' else L.FINAL)
    s[ODDS], s['year'] = R['model'], s.date.str[:4].astype(int)
    f = finish(s, balls=every_ball())
    out = compare(s, R, f[ODDS].to_numpy())
    f[['mid', 'inn', 'over', 't', 'end', *ODDS]].to_parquet(L.OUT / f'chase_{look}.parquet')
    (L.OUT / f'chase_{look}.json').write_text(json.dumps(out, indent=1))
    print({k: v for k, v in out.items() if k != 'judge'}, '\n', out['judge']['rules'], out['judge']['loss'], '\n', out['judge']['calibration'])


if __name__ == '__main__':
    main(sys.argv[1])
