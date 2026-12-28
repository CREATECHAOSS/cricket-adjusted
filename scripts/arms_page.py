"""The Arms Race: the page's files.

    python scripts/heavy.py --need 1.5 scripts/arms_page.py freeze      # once, 28 December 2026: the dated forecast, into data/ledger/frozen/t20-pace-2026.json
    python scripts/heavy.py --need 2 scripts/arms_page.py new           # every Monday there are new matches

`new` writes data/arms-race/seasons.json (every finished season of every competition: what the Ledger marks the forecast by), race.json (the big totals, the men
ahead of their time, the ideas) and the home page's picture. What the breakdown and the tests found stays as it was: check.json.
"""
from collections import defaultdict
import json
import sys

import numpy as np
import pandas as pd

import arms_why as W
from arms_data import COMPS, MEASURES, NAMES, WINTER, balls, firsts, seasons
from arms_model import SCALE, forecast
from arms_test import FINAL, OUT, ROOT
from every_ball import root

SAY = {'rr': 'Runs an over', 'rr_mid': 'Runs an over, overs 7 to 15', 'six_pp': 'Sixes in overs 1 to 6', 'six_mid': 'Sixes in overs 7 to 15', 'six_death': 'Sixes in overs 16 to 20', 'par': 'First-innings total'}
BALLS = {'six_pp': 36, 'six_mid': 54, 'six_death': 30}                                # sixes are kept per 120 balls and shown per innings
AHEAD = 3
FROZEN = ROOT / 'data' / 'ledger' / 'frozen' / 't20-pace-2026.json'


def shown(m, v):
    return v * BALLS.get(m, 120) / 120


def read(p):
    return json.loads(p.read_text(encoding='utf-8'))


def save(name, d):
    (OUT / name).write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':'), allow_nan=False, default=float) + '\n', encoding='utf-8', newline='\n')


def finished(comp, season, dates, last):
    """Is this season over? A later one has begun, or it's past the time of year. Internationals run to the year's end (17 December is near enough)."""
    if comp == 'T20I':
        return last >= f'{season}-12-17'
    return dates > season or last >= (f'{season}-06-30' if comp in WINTER else f'{season}-12-01')


def done(d):
    last, top = d.date.max(), d.groupby('comp').season.max()
    keep = {(c, y) for c, y in d[['comp', 'season']].drop_duplicates().itertuples(index=False) if finished(c, int(y), int(top[c]), last)}
    return d[pd.MultiIndex.from_frame(d[['comp', 'season']]).isin(keep)].reset_index(drop=True), last


def freeze():
    import ledger
    check = read(OUT / 'check.json')['forecast']
    d, last = done(balls())
    s = seasons(d[d.season <= FINAL])
    rows = []
    for m in (m for m in MEASURES if check[m]['passed']):
        r = s[s.measure == m]
        f, _ = forecast(r, FINAL, AHEAD, SCALE[m], draws=8000)
        for c, x in f.items():
            now = r[(r.comp == c) & (r.season == FINAL)]
            if now.empty:
                continue
            for h in range(1, AHEAD + 1):
                if h == 1 and c in WINTER:                                            # that season is under way, or about to be
                    continue
                lo, mid, hi = np.quantile(shown(m, x[:, h - 1]), [.1, .5, .9])
                rows.append([m, c, FINAL + h, *(round(float(v), 3) for v in (lo, mid, hi, shown(m, now.value.iloc[0])))])
    ledger.lock(dict(id='t20-pace-2026', kind='pace', title='The Arms Race: where T20 is going', made='2026-12-28', upto=last, page='arms-race/', by='refresh', first=f'{FINAL + 1}-01-01',
                     last=f'{FINAL + AHEAD}-12-31', count=len(rows), settles='every January from 2028',
                     says='Runs an over in the middle overs, and sixes in the first six, middle and last five overs of an innings, in each of the big T20 competitions, for each season to 2029. Each range should hold 8 times in 10.',
                     rule=f'Marked {ledger.WAIT} days after each year ends, from every ball on file. A season counts for the year it ends in. A competition with fewer than ten matches that season isn’t marked.',
                     guess='The same as in 2026.', columns=['measure', 'competition', 'season', 'low', 'middle', 'high', 'guess'], measures={m: SAY[m] for m in SAY if check[m]['passed']},
                     competitions=NAMES, rows=rows))
    print(len(rows), 'forecasts frozen')


def names():
    n = {}
    for c in COMPS:
        x = pd.read_parquet(root() / 'every_ball' / f'{c}.parquet', columns=['striker_id', 'striker']).drop_duplicates('striker_id')
        n.update(zip(x.striker_id, x.striker))
    links = read(ROOT / 'data' / 'players' / 'links.json')
    many = pd.Series([r[1] for r in links if r[1]]).value_counts()
    full = {r[1]: r[0] for r in links if r[0] and r[1] and many[r[1]] == 1}
    return {k: (full.get(v, v), v) for k, v in n.items()}


def pioneers(d):
    who, out, men = names(), {}, defaultdict(dict)
    for k in ('six', 'power'):
        a, lvl = W.ahead(d, k)
        end = int(lvl.index.max())
        a['ok'] = a.caught_low.isna() | (a.caught_low >= a.season + 3)
        a['years'] = a.caught.fillna(end + 1) - a.season
        times = 100
        level = {int(y): round(times * float(v), 2) for y, v in lvl.items()}
        early = a[a.ok & (a.season <= end - 3)].sort_values('season').drop_duplicates('key')
        cell = lambda r: [who[r.key][0], int(r.season), round(times * r.rate, 1), round(times * lvl.reindex(range(r.season - 2, r.season + 1)).mean(), 1), None if r.caught != r.caught or r.caught is None else int(r.caught)]
        rows = lambda x: [cell(r) for r in x.itertuples()]
        got = early[early.caught.notna()].sort_values(['years', 'rate'], ascending=False).head(12)
        yet = early[early.caught.isna()].sort_values(['season', 'rate'], ascending=[True, False]).head(12)
        out[k] = dict(level=level, men=int(a.key.nunique()), early=len(early), caught=rows(got), waiting=rows(yet))
        for r in a.sort_values('rate').drop_duplicates('key', keep='last').itertuples():
            men[r.key][k] = [*cell(r)[1:], int(bool(r.ok))]
    out['all'] = sorted([[*who[p], v.get('six'), v.get('power')] for p, v in men.items()], key=lambda r: r[0])
    return out


IDEAS = {'six in his first ten balls': ('A six off the first ten balls', 'Balls hit for six while a batter is on his first ten'), 'dot balls': ('Dot balls', 'Balls faced without a run'),
         'twos': ('Twos', 'Balls the batters ran two from'), 'field first': ('Win the toss and bowl', 'Toss winners who chose to field'),
         'spin first over': ('Spin in the very first over', 'First overs bowled by a spinner'), 'spin in the powerplay': ('Spin with the new ball', 'Overs 1 to 6 bowled by spinners'),
         'spin in the middle': ('Spin in the middle', 'Overs 7 to 15 bowled by spinners'), 'spin at the death': ('Spin at the end', 'Overs 16 to 20 bowled by spinners'),
         'one over and off': ('One over and off', 'Overs after which the bowler was changed'), 'wides at the death': ('Wides at the end', 'Balls called wide in overs 16 to 20'),
         'six bowlers or more': ('Six bowlers or more', 'Innings in which at least six men bowled')}


def new():
    d, last = done(balls())
    s = seasons(d)
    rows = [[r.measure, r.comp, int(r.season), round(float(shown(r.measure, r.value)), 3), int(r.n)] for r in s.itertuples()]
    save('seasons.json', dict(last=last, names=NAMES, columns=['measure', 'competition', 'season', 'value', 'matches'], rows=rows))
    f = firsts(d)
    f = f[f.season >= 2008]
    size = [[int(y), len(t), int((t >= 200).sum()), int((t >= 250).sum()), int((t >= 300).sum()), round(float(t.mean()), 1)] for y, t in f.groupby('season').t]
    recent = f[f.season > f.season.max() - 3]
    part = (recent.t / recent.groupby(['comp', 'season']).t.transform('mean')).to_numpy()
    need = {str(k): int(next(p for p in range(100, 400) if (p * part >= k).mean() >= .05)) for k in (250, 300)}      # the average at which 1 in 20 gets there
    d = W.extra(d)
    out = dict(last=last, big=size, need=need, ahead=pioneers(d))
    spin = pd.read_csv(ROOT / 'data' / 'bowler_styles.csv').set_index('cricsheet_id')['style'].to_dict()
    ideas = W.ideas(d, spin)
    out['ideas'] = []
    for k, (title, what) in IDEAS.items():
        t = W.fate(ideas[k])
        out['ideas'].append(dict(title=title, what=what, seasons=[int(y) for y in t['seasons']], **{q: t[q] for q in ('word', 'line', 'first', 'last', 'top', 'when')}))
    save('race.json', out)
    import number_pictures
    (ROOT / 'data' / 'home' / 'arms-race.svg').write_text(number_pictures.arms_race(), encoding='utf-8', newline='\n')
    print(len(rows), 'seasons,', len(out['ahead']['all']), 'men, matches to', last)


def where():
    """Once: where the extra runs came, added to check.json beside the breakdown."""
    d = W.extra(balls(FINAL))
    c = read(OUT / 'check.json')
    a, b = W.rates(d)
    c['where'] = dict({k: {q: round(v, 2) for q, v in x.items()} for k, x in W.where(d).items()}, before=a, after=b)
    (OUT / 'check.json').write_text(json.dumps(c, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    {'freeze': freeze, 'new': new, 'where': where}[sys.argv[1]]()
