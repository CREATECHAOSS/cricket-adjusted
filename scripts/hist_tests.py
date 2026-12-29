"""Box-score historical Test layer, 1877-2026: Leave-One-Out Match Factors and Pitch-Normalized Impact from scorecards,
kept apart from the ball-by-ball Test layer (xmodel.py, ridge_model.py: 2001-2026) so the two are never mixed.

Sources
  K  Kaggle ESPNcricinfo scorecard set (data/baselines/kaggle_tests.zip): test_Matches_Data, test_Batting_Card,
     test_Bowling_Card and players_info. Every men's Test from No. 1 (15 Mar 1877) to No. 2537 (30 Mar 2024): runs,
     balls (often unrecorded before 1990), out for each batting innings; balls, runs conceded and wickets for each spell.
  C  Cricsheet (raw/tests_json.zip) for the men's Tests after K's last one, turned into the same box score (balls faced
     count no-balls but not wides; a bowler's balls are legal balls; runs conceded are runs off the bat plus wides and
     no-balls; bowler's wickets leave out run outs, retirements and obstructing the field).

Pairing and player identity
  Cricsheet files are named by ESPNcricinfo match id and carry the Test number, so the 2001-2024 Tests both sources hold
  pair exactly (Test number, checked against the date and teams). Inside each paired Test, a batting innings line (runs,
  balls, out) or bowling line (balls, conceded, wickets) that is unique on both sides links the Cricsheet registry id to
  the ESPNcricinfo id; each Cricsheet id takes the Kaggle id it is linked to most often. Players who debut after Mar 2024
  keep a Cricsheet id ("c:" prefix). The paired Tests double as the cross-check printed in the report.

Metrics (one row per player per Test, both innings together; rest of match = every other batter, or bowler, in the Test)
  A, the Test's par: rest-of-match runs per wicket (batting: other batters' runs / outs; bowling: other bowlers' runs
      conceded / wickets), shrunk toward that year's Test level with a prior of 5 wickets, so a Test with few other
      wickets stays near the year's par.
  Match Factor (Avg), leave-one-out:  batting (runs / outs) / (rest runs / rest outs); bowling (rest conceded / rest
      wickets) / (conceded / wickets). Over a career, ratios of sums (Kimber style). In a single Test an out (or wicket)
      count of 0 is taken as 1.
  Impact (runs):  batting runs - outs x A;  bowling wickets x A - conceded. An innings, or spell, at the Test's own
      average scores 0. Strike rate is left out: balls faced are missing for most Tests before 1990.
  Pitch-Normalized Impact (PNI):  Impact x 31 / max(A, 16), the same 31-par neutral pitch as the ball-by-ball
      single-Test impact on the Tests page (tests_page_v2.html, TC.batImpactParts). On any Test with a par of 16 or more
      a batter's out costs exactly 31, a bowler's wicket earns exactly 31, and every run is worth 31 / A. The floor holds
      freak short Tests (a 9-par 1880s sticky wicket) to at most x1.94, so they cannot blow up. Unlike the page there is
      no ceiling at 55: above it each wicket would earn more than 31 (50 on Kumble's 89-par Sydney 2004), and road Tests
      would crowd the top of the bowling list; a high par only shrinks the multiplier, so it cannot blow up.

Outputs (data/tests/)
  hist_tests_box.json      one row per player per Test (bat and bowl), compact like hist_odi_box.json, for filters.
  hist_tests_careers.json  rows.all: one row per player (totals, match factors, PNI, first and last year, source mix),
                           as a column table {cols, data};
                           rows.top8: the same over Tests between two classic Test nations (TOP8), the page default;
                           rows.top: the Top 25 single-Test performances (combined, batting, bowling) of each scope.
Both carry meta.layer = "Box-score · 1877-2026" and meta.badge, for the page to show next to every figure.

    python scripts/hist_tests.py                  # reads raw/, writes data/tests/, prints the verification report
    python scripts/hist_tests.py --no-export      # verification report only
"""
import argparse
import ast
import json
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import link_by_name, matches as cricsheet_matches, named  # noqa: E402
from put_right import cards  # noqa: E402

LAYER = 'Box-score · 1877–{}'                # the year of the latest Test goes in when the files are written
BADGE = ('Box-score layer: built from scorecards (runs, outs, wickets, runs conceded) for every men\'s Test since 1877. '
         'Not comparable to the ball-by-ball figures (2001 on), which see every delivery.')
PAR, PAR_LO = 31.0, 16.0                  # neutral Test pitch and the floor on a Test's par
K_OUTS = 5.0                               # shrinkage prior (wickets) for the rest-of-match par
BOWLER_KINDS = {'bowled', 'caught', 'lbw', 'stumped', 'caught and bowled', 'hit wicket'}
NOT_OUT_KINDS = {'retired hurt', 'retired not out'}
K_NOT_OUT = {'not out', 'retired not out'}
# The page's default scope: Tests between two of the eight classic Test nations, so mismatches against newer Test sides
# (Mulder's 367* v Zimbabwe, 2025) don't crowd the default leaderboard. Every Test stays one click away.
TOP8 = {'Australia', 'England', 'India', 'South Africa', 'New Zealand', 'Pakistan', 'Sri Lanka', 'West Indies'}
N_TOP = 25
CAREER_COLS = ['id', 'name', 'cs', 'teams', 'first', 'last', 'tests', 'share_cricsheet',
               'bat_tests', 'inns', 'not_outs', 'runs', 'outs', 'hs', 'c100', 'c50', 'avg', 'match_avg', 'mf_avg',
               'bat_imp', 'bat_pni', 'bat_pni_test',
               'bowl_tests', 'bowl_inns', 'balls_bowled', 'conceded', 'wkts', 'w5', 'w10', 'bowl_avg', 'match_bowl_avg',
               'bmf_avg', 'bowl_imp', 'bowl_pni', 'bowl_pni_test', 'pni', 'pni_test']

# Statsguru career figures (men's Tests; ICC World XI Test included) for players whose careers end inside the Kaggle set.
LEGEND_TRUTH = {
    'Donald Bradman': dict(tests=52, inns=80, no=10, runs=6996, wkts=2),
    'Garry Sobers': dict(tests=93, inns=160, no=21, runs=8032, wkts=235),
    'Sunil Gavaskar': dict(tests=125, inns=214, no=16, runs=10122, wkts=1),
    'Sachin Tendulkar': dict(tests=200, inns=329, no=33, runs=15921, wkts=46),
    'Brian Lara': dict(tests=131, inns=232, no=6, runs=11953, wkts=0),
    'Shane Warne': dict(tests=145, inns=199, no=17, runs=3154, wkts=708),
    'Glenn McGrath': dict(tests=124, inns=138, no=51, runs=641, wkts=563),
    'Muthiah Muralidaran': dict(tests=133, inns=164, no=56, runs=1261, wkts=800),
    'Malcolm Marshall': dict(tests=81, inns=107, no=11, runs=1810, wkts=376),
    'Richard Hadlee': dict(tests=86, inns=134, no=19, runs=3124, wkts=431),
}
REPORT_PLAYERS = ['Donald Bradman', 'Garry Sobers', 'Sachin Tendulkar', 'Brian Lara', 'Steven Smith', 'Joe Root',
                  'Malcolm Marshall', 'Glenn McGrath', 'Muthiah Muralidaran', 'Shane Warne', 'Richard Hadlee',
                  'Jasprit Bumrah']
# (player, start date) of the single-Test performances the report places
LANDMARKS = [('VVS Laxman', '2001-03-11', 'Laxman 281, Kolkata 2001'), ('Brian Lara', '1999-03-26', 'Lara 153*, Barbados 1999'),
             ('Ian Botham', '1981-07-16', 'Botham, Headingley 1981'), ('Graham Gooch', '1990-07-26', "Gooch 333 & 123, Lord's 1990"),
             ('Jim Laker', '1956-07-26', 'Laker 19/90, Old Trafford 1956')]


# ---------------------------------------------------------------- Kaggle scorecards
def load_kaggle(path):
    """Matches, batting innings lines, bowling innings lines, id -> name, checks."""
    z = zipfile.ZipFile(path)
    M = pd.read_csv(z.open('test_Matches_Data.csv'))
    B = pd.read_csv(z.open('test_Batting_Card.csv'))
    W = pd.read_csv(z.open('test_Bowling_Card.csv'))
    P = pd.read_csv(z.open('players_info.csv'), usecols=['player_id', 'player_name'])
    rep = {}
    key = 'k:' + M['Match ID'].astype(int).astype(str)
    m = pd.DataFrame(dict(key=key, src='K', date=M['Match Start Date'], t1=M['Team1 Name'], t2=M['Team2 Name'],
                          ground=M['Match Venue (Stadium)'].fillna(''), city=M['Match Venue (City)'].fillna(''),
                          country=M['Match Venue (Country)'].fillna(''), test_no=M['TEST Match No'].astype(int),
                          result=M['Match Result Text'].fillna('')))
    nos = set(m.test_no)
    rep['kaggle_tests'] = int(len(m))
    rep['kaggle_test_numbers_missing'] = sorted(set(range(1, max(nos) + 1)) - nos)

    B = B[B.wicketType.ne('DNB') & B.runs.notna()]
    rep['kaggle_batting_innings'] = int(len(B))
    out = B.isOut.astype(bool) & ~B.wicketType.isin(K_NOT_OUT)
    bat = pd.DataFrame(dict(mk='k:' + B['Match ID'].astype(int).astype(str), pid='k:' + B.batsman.astype(int).astype(str),
                            team=B.team, inn=B.innings.astype(int), runs=B.runs.astype(int), balls=B.balls,
                            outs=out.astype(int)))
    more = pd.DataFrame([dict(mk='k:' + r['match'], pid=r['id'], team=r['team'], inn=r['inn'], runs=r['runs'], balls=float(r['balls']), outs=r['out']) for r in cards('TEST')])
    bat = pd.concat([bat, more], ignore_index=True)                      # the men who came in for somebody hurt
    bowl = pd.DataFrame(dict(mk='k:' + W['Match ID'].astype(int).astype(str), pid='k:' + W['bowler id'].astype(int).astype(str),
                             team=W.team, inn=W.innings.astype(int), balls=W.balls.astype(float),
                             conc=W.conceded.astype(int), wkts=W.wickets.astype(int)))
    names = {'k:' + str(int(r.player_id)): r.player_name for r in P.itertuples()}
    listed = set(names)
    names = {**named(), **names}                                          # the few it leaves out, found by their figures
    apps = []
    for t in ('Team1', 'Team2'):
        for mk, team, xi in zip(key, M[f'{t} Name'], M[f'{t} Playing 11']):
            apps += [(mk, 'k:' + x, team) for x in ast.literal_eval(xi)] if isinstance(xi, str) else []
    apps = pd.DataFrame(apps, columns=['mk', 'pid', 'team']).drop_duplicates(['mk', 'pid'])
    rep['kaggle_tests_without_playing_xi'] = int(len(set(key) - set(apps.mk)))
    rep['kaggle_players_without_name'] = int(len((set(bat.pid) | set(bowl.pid)) - listed))

    # reconciliation: each side's batters' runs + extras = its match runs (both innings)
    tot = []
    for t in ('Team1', 'Team2'):
        r = sum(M[f'Innings{i} {t} Runs Scored'].fillna(0) for i in (1, 2))
        e = sum(M[f'Innings{i} {t} Extras Rec'].fillna(0) for i in (1, 2))
        tot.append(pd.DataFrame(dict(mk=key, team=M[f'{t} Name'], tot=r, ext=e)))
    tot = pd.concat(tot)
    s = bat.groupby(['mk', 'team']).runs.sum().rename('bat').reset_index().merge(tot, on=['mk', 'team'])
    rep['kaggle_team_match_totals_reconciled'] = int(len(s))
    rep['kaggle_team_match_totals_exact'] = round(float(((s.tot - s.bat - s.ext) == 0).mean()), 4)
    return m, bat, bowl, apps, names, rep


# ---------------------------------------------------------------- Cricsheet box scores
def load_cricsheet(path):
    """Men's Tests from Cricsheet as box scores: matches, batting and bowling innings lines, id -> name."""
    mrows, brow, wrow, arow, names = [], [], [], [], {}
    for stem, d in cricsheet_matches(path):
        i = d['info']
        if i.get('gender') != 'male' or i.get('match_type') != 'Test' or len(i.get('teams', [])) != 2:
            continue
        people = i.get('registry', {}).get('people', {})
        pid = lambda n: 'c:' + people.get(n, n)  # noqa: E731
        for n in people:
            names[pid(n)] = n
        mk = 'c:' + stem
        for team, xi in i.get('players', {}).items():
            arow += [dict(mk=mk, pid=pid(n), team=team) for n in xi]
        out = i.get('outcome', {})
        mrows.append(dict(key=mk, src='C', date=i['dates'][0], t1=i['teams'][0], t2=i['teams'][1],
                          ground=i.get('venue', ''), city=i.get('city', ''), country='',
                          test_no=i.get('match_type_number'), result=result_text(out)))
        for n_inn, inn in enumerate(d.get('innings', []), 1):
            bt = inn['team']
            ft = i['teams'][1] if bt == i['teams'][0] else i['teams'][0]
            bat = defaultdict(lambda: [0, 0, 0])            # runs, balls, outs
            bowl = defaultdict(lambda: [0, 0, 0])           # balls, conceded, wickets
            for ov in inn.get('overs', []):
                for dl in ov['deliveries']:
                    for p in (dl['batter'], dl['non_striker']):
                        bat[pid(p)]
                    ex = dl.get('extras', {})
                    wide, nb = 'wides' in ex, 'noballs' in ex
                    s = bat[pid(dl['batter'])]
                    r = dl['runs']['batter']
                    s[0] += r
                    s[1] += 0 if wide else 1
                    w = bowl[pid(dl['bowler'])]
                    w[0] += int(not (wide or nb))
                    w[1] += r + ex.get('wides', 0) + ex.get('noballs', 0)
                    for wk in dl.get('wickets', []):
                        if wk['kind'] not in NOT_OUT_KINDS:
                            bat[pid(wk['player_out'])][2] += 1
                        if wk['kind'] in BOWLER_KINDS:
                            w[2] += 1
            for p, s in bat.items():
                brow.append(dict(mk=mk, pid=p, team=bt, inn=n_inn, runs=s[0], balls=float(s[1]), outs=min(s[2], 1)))
            for p, s in bowl.items():
                wrow.append(dict(mk=mk, pid=p, team=ft, inn=n_inn, balls=float(s[0]), conc=s[1], wkts=s[2]))
    return pd.DataFrame(mrows), pd.DataFrame(brow), pd.DataFrame(wrow), pd.DataFrame(arow), names


def result_text(out):
    if 'winner' in out:
        by = out.get('by', {})
        how = ' and '.join(f'{v} {k}' for k, v in by.items())
        return f"{out['winner']} won" + (f' by {how}' if how else '')
    return {'draw': 'Match drawn', 'tie': 'Match tied'}.get(out.get('result'), out.get('result', ''))


# ---------------------------------------------------------------- pairing and linking the two sources
def pair_matches(km, cm):
    """Cricsheet key -> Kaggle key, by Test number, kept only where the teams agree and the dates are within a day."""
    by_no = {r.test_no: r for r in km.itertuples()}
    pairs, bad = {}, []
    for r in cm.itertuples():
        k = by_no.get(r.test_no)
        if k is None:
            continue
        ok = {r.t1, r.t2} == {k.t1, k.t2} and abs((date.fromisoformat(r.date) - date.fromisoformat(k.date)).days) <= 1
        if ok:
            pairs[r.key] = k.key
        else:
            bad.append(int(r.test_no))
    return pairs, bad


def link_ids(pairs, kb, kw, cb, cw):
    """Cricsheet id -> Kaggle id from innings lines that are unique on both sides of a paired Test. Also the share of
    Cricsheet innings lines found exactly in the paired Kaggle scorecard."""
    votes = defaultdict(Counter)
    agree = {}
    for kind, K, C, cols in (('bat', kb, cb, ['runs', 'balls', 'outs']), ('bowl', kw, cw, ['balls', 'conc', 'wkts'])):
        Kg = {k: g for k, g in K[K.mk.isin(set(pairs.values()))].groupby('mk')}
        hit = n = 0
        for ck, g in C[C.mk.isin(set(pairs))].groupby('mk'):
            kg = Kg.get(pairs[ck])
            if kg is None:
                continue
            kv = [tuple(v) for v in kg[cols].fillna(-1).values]
            kk = Counter(kv)
            klook = dict(zip(kv, kg.pid))
            cv = [tuple(v) for v in g[cols].fillna(-1).values]
            cc = Counter(cv)
            for v, p in zip(cv, g.pid):
                n += 1
                if v in kk:
                    hit += 1
                    if kk[v] == 1 and cc[v] == 1:
                        votes[p][klook[v]] += 1
        agree[kind] = round(hit / n, 4) if n else None
    link = {}
    for c, cnt in votes.items():
        k, n = cnt.most_common(1)[0]
        if n >= 0.6 * sum(cnt.values()):
            link[c] = k
    best = {}                       # one Kaggle id takes one Cricsheet id: the best-supported
    for c, k in link.items():
        if k not in best or votes[c][k] > votes[best[k]][k]:
            best[k] = c
    return {c: k for c, k in link.items() if best[k] == c}, agree


def cross_check(pairs, link, kb, kw, cb, cw):
    """Per player per paired Test, after linking: share of batting (runs, outs) and bowling (wickets, conceded) match
    totals that agree, and the share of team match runs that agree."""
    res = {}
    for kind, K, C, cols in (('bat', kb, cb, ['runs', 'outs']), ('bowl', kw, cw, ['wkts', 'conc'])):
        c = C[C.mk.isin(set(pairs))].assign(mk=lambda d: d.mk.map(pairs), pid=lambda d: d.pid.map(link))
        c = c.dropna(subset=['pid']).groupby(['mk', 'pid'])[cols].sum()
        k = K[K.mk.isin(set(pairs.values()))].groupby(['mk', 'pid'])[cols].sum()
        j = c.join(k, lsuffix='_c', rsuffix='_k', how='inner')
        res[kind] = dict(player_tests=int(len(j)),
                         **{f'{x}_exact': round(float((j[x + '_c'] == j[x + '_k']).mean()), 4) for x in cols})
    ct = cb[cb.mk.isin(set(pairs))].assign(mk=lambda d: d.mk.map(pairs)).groupby(['mk', 'team']).runs.sum()
    kt = kb[kb.mk.isin(set(pairs.values()))].groupby(['mk', 'team']).runs.sum()
    j = pd.concat([ct.rename('c'), kt.rename('k')], axis=1, join='inner')
    res['team_bat_runs_exact'] = round(float((j.c == j.k).mean()), 4)
    res['team_sides_compared'] = int(len(j))
    return res


# ---------------------------------------------------------------- per player per Test
def fmt_bat(g):
    return ' & '.join(f"{r}{'' if o else '*'}" for r, o in zip(g.runs, g.outs))


def fmt_bowl(g):
    return ' & '.join(f'{w}/{c}' for w, c in zip(g.wkts, g.conc))


def per_match(bat_i, bowl_i):
    """Innings lines -> one row per player per Test, with the scorecard strings ('281 & 59*', '6/95 & 1/14')."""
    bat_i = bat_i.sort_values(['mk', 'pid', 'inn'])
    bowl_i = bowl_i.sort_values(['mk', 'pid', 'inn'])
    gb = bat_i.groupby(['mk', 'pid'], sort=False)
    bat = gb.agg(team=('team', 'first'), inns=('inn', 'size'), runs=('runs', 'sum'), outs=('outs', 'sum'),
                 balls=('balls', lambda s: s.sum() if s.notna().all() else np.nan),
                 hs=('runs', 'max'), c100=('runs', lambda s: int((s >= 100).sum())),
                 c50=('runs', lambda s: int(((s >= 50) & (s < 100)).sum()))).reset_index()
    bat['sc'] = [fmt_bat(g) for _, g in gb]
    gw = bowl_i.groupby(['mk', 'pid'], sort=False)
    bowl = gw.agg(team=('team', 'first'), inns=('inn', 'size'), balls=('balls', 'sum'), conc=('conc', 'sum'),
                  wkts=('wkts', 'sum'), w5=('wkts', lambda s: int((s >= 5).sum()))).reset_index()
    bowl['fig'] = [fmt_bowl(g) for _, g in gw]
    return bat, bowl


# ---------------------------------------------------------------- metrics
def add_rest(df, cols, year):
    """Rest-of-match sums for each row: the Test's total of each column minus the row's own."""
    tot = df.groupby('mk')[cols].transform('sum')
    for c in cols:
        df['o' + c] = tot[c] - df[c]
    df['year'] = df.mk.map(year)
    return df


def pni_scale(A):
    return PAR / np.maximum(A, PAR_LO)


def metrics(bat, bowl, year):
    """Adds par A, single-Test match factor, impact and PNI to the per-player-per-Test rows. Returns the rows and the
    all-time runs per wicket for batting and bowling."""
    bat = add_rest(bat, ['runs', 'outs'], year)
    bowl = add_rest(bowl, ['conc', 'wkts'], year)
    yb = bat.groupby('year')[['runs', 'outs']].sum()
    yw = bowl.groupby('year')[['conc', 'wkts']].sum()
    Lb_y, Lw_y = yb.runs / yb.outs, yw.conc / yw.wkts
    A = (bat.oruns + K_OUTS * bat.year.map(Lb_y)) / (bat.oouts + K_OUTS)
    bat['A'] = A
    bat['mf'] = (bat.runs / bat.outs.clip(lower=1)) / (bat.oruns / bat.oouts).where(bat.oouts > 0)
    bat['imp'] = bat.runs - bat.outs * A
    bat['pni'] = bat.imp * pni_scale(A)
    A = (bowl.oconc + K_OUTS * bowl.year.map(Lw_y)) / (bowl.owkts + K_OUTS)
    bowl['A'] = A
    bowl['mf'] = ((bowl.oconc / bowl.owkts).where(bowl.owkts > 0) / (bowl.conc / bowl.wkts.clip(lower=1))).where(bowl.conc > 0)
    bowl['imp'] = bowl.wkts * A - bowl.conc
    bowl['pni'] = bowl.imp * pni_scale(A)
    return bat, bowl, float(yb.runs.sum() / yb.outs.sum()), float(yw.conc.sum() / yw.wkts.sum())


def ratio(a, b):
    return float(a / b) if b else None


def careers(bat, bowl, apps, names, src):
    out = {}
    for p, g in bat.groupby('pid'):
        o = out.setdefault(p, {})
        R, O, oR, oO = g.runs.sum(), g.outs.sum(), g.oruns.sum(), g.oouts.sum()
        o.update(bat_tests=int(len(g)), inns=int(g.inns.sum()), not_outs=int(g.inns.sum() - O), runs=int(R), outs=int(O),
                 hs=int(g.hs.max()), c100=int(g.c100.sum()), c50=int(g.c50.sum()),
                 avg=ratio(R, O), match_avg=ratio(oR, oO),
                 mf_avg=ratio(R / O, oR / oO) if O and oO else None,
                 bat_imp=round(float(g.imp.sum()), 1), bat_pni=round(float(g.pni.sum()), 1),
                 bat_pni_test=round(float(g.pni.mean()), 2))
    for p, g in bowl.groupby('pid'):
        o = out.setdefault(p, {})
        C, Wk, oC, oW = g.conc.sum(), g.wkts.sum(), g.oconc.sum(), g.owkts.sum()
        o.update(bowl_tests=int(len(g)), bowl_inns=int(g.inns.sum()), balls_bowled=int(g.balls.fillna(0).sum()), conceded=int(C), wkts=int(Wk),
                 w5=int(g.w5.sum()), w10=int((g.wkts >= 10).sum()),
                 bowl_avg=ratio(C, Wk), match_bowl_avg=ratio(oC, oW),
                 bmf_avg=ratio(oC / oW, C / Wk) if Wk and oW and C else None,
                 bowl_imp=round(float(g.imp.sum()), 1), bowl_pni=round(float(g.pni.sum()), 1),
                 bowl_pni_test=round(float(g.pni.mean()), 2))
    # Tests played: the playing XIs, plus any batting or bowling line a XI misses (a concussion substitute)
    both = pd.concat([apps.assign(year=apps.mk.map(dict(zip(bat.mk, bat.year)))), bat[['pid', 'mk', 'year', 'team']],
                      bowl[['pid', 'mk', 'year', 'team']]]).drop_duplicates(['pid', 'mk'])
    both = both[both.pid.isin(out.keys())]
    for p, g in both.groupby('pid'):
        o = out[p]
        o.update(name=names.get(p, p), id=p, tests=int(g.mk.nunique()), first=int(g.year.min()), last=int(g.year.max()),
                 teams=sorted(g.team.dropna().unique().tolist()),
                 share_cricsheet=round(float(g.mk.drop_duplicates().map(src).eq('C').mean()), 3))
        o['pni'] = round((o.get('bat_pni') or 0) + (o.get('bowl_pni') or 0), 1)
        o['pni_test'] = round(o['pni'] / o['tests'], 2)
    for o in out.values():
        for k, v in list(o.items()):
            if isinstance(v, float):
                o[k] = round(v, 3)
    return out


def single_tests(bat, bowl):
    """One row per player per Test: batting + bowling PNI together, for the greatest single-Test performances."""
    cols = ['mk', 'pid', 'team']
    b = bat[cols + ['sc', 'pni', 'A']].rename(columns={'pni': 'bat_pni', 'A': 'bat_par'})
    w = bowl[cols + ['fig', 'pni', 'A']].rename(columns={'pni': 'bowl_pni', 'A': 'bowl_par'})
    s = b.merge(w, on=cols, how='outer')
    s['bat_pni'] = s.bat_pni.fillna(0)
    s['bowl_pni'] = s.bowl_pni.fillna(0)
    s['pni'] = s.bat_pni + s.bowl_pni
    return s.sort_values('pni', ascending=False).reset_index(drop=True)


def top_singles(S, matches, names, n=N_TOP):
    """The Top n single-Test performances, combined, batting and bowling, as small records for the page's first paint."""
    mi = matches.set_index('key')
    def rec(r):
        return dict(name=names.get(r.pid, r.pid), team=r.team,
                    opp=mi.t2[r.mk] if r.team == mi.t1[r.mk] else mi.t1[r.mk], date=mi.date[r.mk], ground=mi.ground[r.mk],
                    sc=r.sc if isinstance(r.sc, str) else None, fig=r.fig if isinstance(r.fig, str) else None,
                    par=round(float(r.bat_par if r.bat_par == r.bat_par else r.bowl_par), 1),
                    bat=round(float(r.bat_pni), 1), bowl=round(float(r.bowl_pni), 1), pni=round(float(r.pni), 1))
    return {k: [rec(r) for r in S.sort_values(col, ascending=False).head(n).itertuples()]
            for k, col in (('combined', 'pni'), ('bat', 'bat_pni'), ('bowl', 'bowl_pni'))}


def top8_keys(matches):
    return set(matches.key[matches.t1.isin(TOP8) & matches.t2.isin(TOP8)])


# ---------------------------------------------------------------- export
def compact(bat, bowl, matches, careers_, cs_name):
    players = sorted(careers_, key=lambda p: careers_[p]['name'])
    pidx = {p: i for i, p in enumerate(players)}
    teams = sorted(set(matches.t1) | set(matches.t2))
    tidx = {t: i for i, t in enumerate(teams)}
    matches = matches.sort_values(['date', 'test_no']).reset_index(drop=True)
    midx = {k: i for i, k in enumerate(matches.key)}
    sides = {r.key: (r.t1, r.t2) for r in matches.itertuples()}
    match_cols = ['date', 'year', 't1', 't2', 'ground', 'city', 'country', 'test_no', 'result', 'src']
    mrows = [[r.date, int(r.date[:4]), tidx[r.t1], tidx[r.t2], r.ground, r.city, r.country,
              None if pd.isna(r.test_no) else int(r.test_no), r.result, r.src] for r in matches.itertuples()]
    opp = lambda mk, t: tidx[sides[mk][1] if t == sides[mk][0] else sides[mk][0]]  # noqa: E731
    num = lambda v, d=2: None if pd.isna(v) else round(float(v), d)  # noqa: E731
    bat_cols = ['p', 'm', 't', 'o', 'inns', 'runs', 'balls', 'outs', 'sc', 'oR', 'oO', 'par', 'mf', 'imp', 'pni']
    bowl_cols = ['p', 'm', 't', 'o', 'inns', 'balls', 'conc', 'wkts', 'fig', 'oC', 'oW', 'par', 'mf', 'imp', 'pni']
    b = [[pidx[r.pid], midx[r.mk], tidx.get(r.team, -1), opp(r.mk, r.team), r.inns, r.runs,
          None if pd.isna(r.balls) else int(r.balls), r.outs, r.sc, int(r.oruns), int(r.oouts), num(r.A),
          num(r.mf, 3), num(r.imp), num(r.pni)] for r in bat.itertuples()]
    w = [[pidx[r.pid], midx[r.mk], tidx.get(r.team, -1), opp(r.mk, r.team), r.inns, None if pd.isna(r.balls) else int(r.balls),
          r.conc, r.wkts, r.fig, int(r.oconc), int(r.owkts), num(r.A), num(r.mf, 3), num(r.imp), num(r.pni)]
         for r in bowl.itertuples()]
    # cs: the player's Cricsheet name (null for careers that ended before the ball-by-ball era), so the page can open
    # the ball-by-ball Player Lab for them
    return dict(players=[careers_[p]['name'] for p in players], player_ids=players, cs=[cs_name.get(p) for p in players],
                teams=teams,
                match_cols=match_cols, matches=mrows, bat_cols=bat_cols, bat=b, bowl_cols=bowl_cols, bowl=w)


# ---------------------------------------------------------------- report helpers
def legend_check(bat_i, bowl_i, apps, names):
    """Kaggle career totals for LEGEND_TRUTH players next to the Statsguru figures."""
    inv = {v: k for k, v in names.items() if v in LEGEND_TRUTH}
    rows = []
    for nm, t in LEGEND_TRUTH.items():
        p = inv.get(nm)
        b, w = bat_i[bat_i.pid == p], bowl_i[bowl_i.pid == p]
        got = dict(tests=int(pd.concat([b.mk, w.mk, apps.mk[apps.pid == p]]).nunique()), inns=int(len(b)), no=int(len(b) - b.outs.sum()),
                   runs=int(b.runs.sum()), wkts=int(w.wkts.sum()))
        rows.append(dict(name=nm, **{k: f'{got[k]}' + ('' if got[k] == v else f' (≠{v})') for k, v in t.items()},
                         ok=all(got[k] == v for k, v in t.items())))
    return pd.DataFrame(rows)


def find_test(matches, start):
    return set(matches.key[matches.date == start])


def main():
    ap = argparse.ArgumentParser()
    root = Path(__file__).resolve().parent.parent
    ap.add_argument('--kaggle', default=None, help='Kaggle Test scorecard ZIP (default: data/baselines/kaggle_tests.zip, see freeze_baselines.py)')
    ap.add_argument('--raw', default=None, help='folder holding tests_json.zip (default: raw/ of the main checkout)')
    ap.add_argument('--out', default=str(root / 'data' / 'tests'))
    ap.add_argument('--no-export', action='store_true')
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding='utf-8')
    raw = Path(a.raw) if a.raw else next(p for p in [root / 'raw', *[q / 'raw' for q in root.parents]]
                                         if (p / 'tests_json.zip').exists())
    kz = Path(a.kaggle) if a.kaggle else root / 'data' / 'baselines' / 'kaggle_tests.zip'
    pd.set_option('display.width', 200)

    km, kb_i, kw_i, ka, knames, rep = load_kaggle(kz)
    cm, cb_i, cw_i, ca, cnames = load_cricsheet(raw / 'tests_json.zip')
    pairs, bad = pair_matches(km, cm)
    link, agree = link_ids(pairs, kb_i, kw_i, cb_i, cw_i)
    more = link_by_name(link, (kb_i, kw_i), (cb_i, cw_i), knames, cnames, pairs, dict(zip([*km.key, *cm.key], [*km.date, *cm.date])))
    link.update(more)
    rep['linked_by_name'] = sorted(cnames[c] for c in more)
    last_k = km.date.max()
    rep.update(kaggle_last_test=int(km.test_no.max()), kaggle_last_date=last_k, cricsheet_tests=int(len(cm)),
               paired_tests=len(pairs), pairs_rejected_by_teams_or_date=bad, linked_players=len(link),
               innings_line_exact_agreement=agree)
    xc = cross_check(pairs, link, kb_i, kw_i, cb_i, cw_i)

    # Cricsheet Tests after Kaggle's last one extend the layer to 2026
    new = cm[(cm.test_no > km.test_no.max()) & ~cm.key.isin(pairs)].copy()
    nos = set(new.test_no.astype(int))
    rep.update(cricsheet_tests_added=int(len(new)), added_test_numbers=f'{min(nos)}–{max(nos)}' if nos else None,
               added_test_numbers_missing=sorted(set(range(min(nos), max(nos) + 1)) - nos) if nos else [])
    nb = cb_i[cb_i.mk.isin(set(new.key))].assign(pid=lambda d: d.pid.map(lambda p: link.get(p, p)))
    nw = cw_i[cw_i.mk.isin(set(new.key))].assign(pid=lambda d: d.pid.map(lambda p: link.get(p, p)))
    na = ca[ca.mk.isin(set(new.key))].assign(pid=lambda d: d.pid.map(lambda p: link.get(p, p)))
    post_ids = set(nb.pid) | set(nw.pid) | set(na.pid)
    linked_post = sum(p.startswith('k:') for p in post_ids)
    # an unlinked post-2024 player whose surname matches a Kaggle player of the same team in 2022-24 may be a missed link
    recent = pd.concat([kb_i, kw_i]).merge(km[['key', 'date']], left_on='mk', right_on='key')
    recent = recent[recent.date >= '2022-01-01']
    recent_names = {(knames.get(p, '').split(' ')[-1], t) for p, t in zip(recent.pid, recent.team)}
    new_ids = pd.concat([nb, nw])[['pid', 'team']].drop_duplicates()
    suspects = sorted({cnames.get(p, p) + f' ({t})' for p, t in zip(new_ids.pid, new_ids.team)
                       if p.startswith('c:') and (cnames.get(p, p).split(' ')[-1], t) in recent_names})
    rep.update(post_2024_players=len(post_ids), post_2024_players_linked_to_kaggle=linked_post,
               post_2024_unlinked_with_recent_kaggle_surname=suspects)

    matches = pd.concat([km, new], ignore_index=True)
    bat_i = pd.concat([kb_i, nb], ignore_index=True)
    bowl_i = pd.concat([kw_i, nw], ignore_index=True)
    apps = pd.concat([ka, na], ignore_index=True)
    # names: Kaggle's players_info, else the linked Cricsheet name (debuts of 2021-24 missing from players_info),
    # else a placeholder for the few early players players_info leaves out
    names = {**cnames, **knames}
    for c, k in link.items():
        names.setdefault(k, cnames.get(c, c))
    unnamed = sorted({p for p in set(bat_i.pid) | set(bowl_i.pid) if p not in names})
    for p in unnamed:
        names[p] = f'Unnamed (ESPNcricinfo player {p[2:]})'
    rep['players_still_unnamed'] = len(unnamed)
    year = dict(zip(matches.key, matches.date.str[:4].astype(int)))
    src = dict(zip(matches.key, matches.src))
    bat, bowl = per_match(bat_i, bowl_i)
    bat, bowl, Lb, Lw = metrics(bat, bowl, year)
    car = careers(bat, bowl, apps, names, src)
    cs_name = {**cnames, **{k: cnames.get(c, c) for c, k in link.items()}}     # id -> Cricsheet name, 2001-2026 players
    for pid, o in car.items():
        o['cs'] = cs_name.get(pid)
    rep.update(tests=int(len(matches)), first_date=matches.date.min(), last_date=matches.date.max(),
               players=len(car), L_bat=round(Lb, 2), L_bowl=round(Lw, 2),
               par_floored_share=dict(bat=round(float((bat.A < PAR_LO).mean()), 4),
                                      bowl=round(float((bowl.A < PAR_LO).mean()), 4)))

    # ------------------------------------------------------------ report
    print('=' * 100, '\nALL-TIME TESTS, BOX-SCORE LAYER · VERIFICATION REPORT\n' + '=' * 100)
    print(json.dumps(rep, indent=1, ensure_ascii=False, default=str))
    print('\nKaggle vs Cricsheet on the paired Tests (per player per Test, after linking):')
    print(json.dumps(xc, indent=1))
    print('\nLegend career totals, Kaggle scorecards vs Statsguru:')
    print(legend_check(kb_i, kw_i, ka, knames).to_string(index=False))

    C = pd.DataFrame(car.values())
    print('\nCareer PNI (31-par neutral pitch) and Leave-One-Out Match Factor (Avg):')
    sel = C[C.name.isin(REPORT_PLAYERS)].copy()
    sel = sel.drop_duplicates('name', keep='first') if sel.name.duplicated().any() else sel
    sel['order'] = sel.name.map({n: i for i, n in enumerate(REPORT_PLAYERS)})
    cols = ['name', 'first', 'last', 'tests', 'runs', 'avg', 'mf_avg', 'bat_pni', 'wkts', 'bowl_avg', 'bmf_avg',
            'bowl_pni', 'pni', 'pni_test']
    print(sel.sort_values('order')[cols].round(2).to_string(index=False))
    missing = [n for n in REPORT_PLAYERS if n not in set(sel.name)]
    if missing:
        print('not found:', missing)
    C['bat_q'] = C.bat_tests.fillna(0) >= 20
    print('\nTop 12 career batting PNI:')
    print(C.nlargest(12, 'bat_pni')[['name', 'first', 'last', 'tests', 'runs', 'avg', 'mf_avg', 'bat_pni', 'bat_pni_test']].round(2).to_string(index=False))
    print('\nTop 12 career bowling PNI:')
    print(C.nlargest(12, 'bowl_pni')[['name', 'first', 'last', 'tests', 'wkts', 'bowl_avg', 'bmf_avg', 'bowl_pni', 'bowl_pni_test']].round(2).to_string(index=False))
    print('\nTop 12 career batting Match Factor (Avg), 20+ Tests batted:')
    print(C[C.bat_q].nlargest(12, 'mf_avg')[['name', 'first', 'last', 'tests', 'runs', 'avg', 'match_avg', 'mf_avg']].round(2).to_string(index=False))
    print('\nTop 12 career bowling Match Factor (Avg), 100+ wickets:')
    print(C[C.wkts.fillna(0) >= 100].nlargest(12, 'bmf_avg')[['name', 'first', 'last', 'tests', 'wkts', 'bowl_avg', 'match_bowl_avg', 'bmf_avg']].round(2).to_string(index=False))

    S = single_tests(bat, bowl)
    mi = matches.set_index('key')
    S['date'], S['test_no'] = S.mk.map(mi.date), S.mk.map(mi.test_no)
    S['ground'] = S.mk.map(mi.ground)
    S['vs'] = [mi.t2[m] if t == mi.t1[m] else mi.t1[m] for m, t in zip(S.mk, S.team)]
    S['name'] = S.pid.map(lambda p: names.get(p, p))
    S['rank'] = np.arange(1, len(S) + 1)
    show = ['rank', 'name', 'team', 'vs', 'date', 'ground', 'sc', 'fig', 'bat_par', 'bowl_par', 'bat_pni', 'bowl_pni', 'pni']
    print('\nTop 15 single-Test performances of all time, 1877–2026, every Test (batting + bowling PNI, 31-par pitch):')
    print(S.head(15)[show].fillna('').round(1).to_string(index=False))
    t8 = top8_keys(matches)
    S8 = S[S.mk.isin(t8)].copy()
    S8['rank'] = np.arange(1, len(S8) + 1)
    print(f'\nTop 15 single-Test performances, Classic Top-8 Test nations only (the page default; {len(t8):,} Tests):')
    print(S8.head(15)[show].fillna('').round(1).to_string(index=False))
    print('\nTop 10 single-Test batting PNI:')
    print(S.sort_values('bat_pni', ascending=False).head(10)[['name', 'team', 'vs', 'date', 'ground', 'sc', 'bat_par', 'bat_pni']].round(1).to_string(index=False))
    print('\nTop 10 single-Test bowling PNI:')
    print(S.sort_values('bowl_pni', ascending=False).head(10)[['name', 'team', 'vs', 'date', 'ground', 'fig', 'bowl_par', 'bowl_pni']].round(1).to_string(index=False))
    print('\nWhere the landmark Tests land (rank among', f'{len(S):,}', 'player-Tests):')
    inv = defaultdict(list)
    for p, n in names.items():
        inv[n].append(p)
    for nm, start, label in LANDMARKS:
        r = S[S.mk.isin(find_test(matches, start)) & S.pid.isin(inv.get(nm, []))]
        if not len(r):
            print(f'  {label}: not found (Test starting {start})')
            continue
        r = r.iloc[0]
        r8 = S8[(S8.mk == r.mk) & (S8.pid == r.pid)]
        label = label + (f' [Top-8 #{int(r8["rank"].iloc[0])}]' if len(r8) else '')
        bat_rank = int((S.bat_pni > r.bat_pni).sum()) + 1
        bowl_rank = int((S.bowl_pni > r.bowl_pni).sum()) + 1
        print(f'  {label:48s} #{int(r["rank"]):>4}  PNI {r.pni:+7.1f}  (bat {r.bat_pni:+.1f} #{bat_rank}, '
              f'bowl {r.bowl_pni:+.1f} #{bowl_rank}) · {r.sc if isinstance(r.sc, str) else "-"} · '
              f'{r.fig if isinstance(r.fig, str) else "-"} · par {r.bat_par:.1f}')

    if a.no_export:
        return
    meta = dict(layer=LAYER.format(matches.date.max()[:4]), badge=BADGE, script='scripts/hist_tests.py',
                sources=['Kaggle ESPNcricinfo Test scorecards (No. 1, Mar 1877, to No. 2537, Mar 2024)',
                         'Cricsheet Tests after No. 2537, as box scores'],
                par=PAR, par_floor=PAR_LO, prior_wickets=K_OUTS, L_bat=round(Lb, 3), L_bowl=round(Lw, 3),
                checks=dict(rep, cross_check=xc))
    out = Path(a.out)
    with open(out / 'hist_tests_box.json', 'w', encoding='utf-8') as f:
        json.dump(dict(meta=meta, **compact(bat, bowl, matches, car, cs_name)), f, separators=(',', ':'), ensure_ascii=False)
    # rows.all / rows.top8: careers over every Test, and over Tests between two classic Test nations (the page default);
    # rows.top: the Top 25 single-Test performances of each, so the default view paints without the box file
    car8 = careers(bat[bat.mk.isin(t8)], bowl[bowl.mk.isin(t8)], apps[apps.mk.isin(t8)], names, src)
    for pid, o in car8.items():
        o['cs'] = cs_name.get(pid)
    table = lambda c: dict(cols=CAREER_COLS, data=[[o.get(k) for k in CAREER_COLS]  # noqa: E731
                                                  for o in sorted(c.values(), key=lambda o: -o['pni'])])
    rows = dict(all=table(car), top8=table(car8),
                top=dict(all=top_singles(S, matches, names), top8=top_singles(S8, matches, names)))
    meta['top8'] = sorted(TOP8)
    meta['top8_tests'] = len(t8)
    with open(out / 'hist_tests_careers.json', 'w', encoding='utf-8') as f:
        json.dump(dict(meta=meta, rows=rows), f, separators=(',', ':'), ensure_ascii=False)
    print('\nwrote', out / 'hist_tests_box.json', 'and', out / 'hist_tests_careers.json')


if __name__ == '__main__':
    main()
