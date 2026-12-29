"""Box-score historical ODI layer, 1971-2026: match factors and Pitch-Normalized Impact from scorecards, kept apart from
the ball-by-ball Runs Added / WPA layer (wb_model.py, wb_wpa.py) so the two are never mixed.

Sources
  K  Kaggle ESPNcricinfo scorecard set (data/baselines/kaggle_odis.zip): odi_Matches_Data, odi_Batting_Card,
     odi_Bowling_Card and players_info. Every men's ODI from No. 1 (5 Jan 1971) to 18 Mar 2024: runs, balls, out for each
     batting innings, balls, runs conceded and wickets for each bowling spell.
  C  Cricsheet (raw/odis_json.zip and its supplemental twin) for the men's ODIs after K's last date, turned into the same
     box score (balls faced count no-balls but not wides; a bowler's balls are legal balls; runs conceded are runs off the
     bat plus wides and no-balls; bowler's wickets leave out run outs, retirements and obstructing the field).

Player identity across the seam
  K uses ESPNcricinfo ids, C uses Cricsheet registry ids. The ~2,000 ODIs both hold (2002 to Mar 2024) are paired by date
  (one day of slack) and teams. Inside each paired match, a batting line (runs, balls, out) or bowling line (balls,
  conceded, wickets) that is unique on both sides links the two ids. Each Cricsheet id takes the Kaggle id it is linked to
  most often. Players who debut after Mar 2024 keep a Cricsheet id ("c:" prefix). The paired matches double as a check:
  the share of Cricsheet lines that equal their Kaggle line exactly is printed and kept in meta.

Metrics (rest of match = every other batter, or bowler, in the same match, both sides)
  Match Factor, batting:   (runs / outs) / (rest runs / rest outs); strike-rate version with balls. Sums over a career
                           (Kimber style, as in xmodel.py and wb_model.py).
  Match Factor, bowling:   (rest conceded / rest wickets) / (conceded / wickets); economy version with balls.
  Impact, batting (match runs):  runs - 0.5 x outs x A - 0.5 x balls x S
  Impact, bowling (match runs):  0.5 x wickets x A + 0.5 x balls x S - conceded
      A = rest-of-match runs per wicket and S = rest-of-match runs per ball, each shrunk toward that year's ODI level
      (prior: 5 wickets, 150 balls), so a match with few other wickets or balls stays near the year's par. Half the par
      is charged on the outs and half on the balls: an innings at the match's average and strike rate scores 0.
  Pitch-Normalized Impact (PNI):  Impact x L / A, where L is the runs per wicket of all ODIs 1971-2026 (batting and
      bowling each have their own L). A run above par in a 180-all-out match counts for more than one in a 350 v 340
      match, and every era is put on one scale.
  None of this sees the ball-by-ball order, phase or win probability: it is a box-score measure, not Runs Added.

Outputs (data/white-ball/)
  hist_odi_box.json      one row per player per match (bat and bowl), compact like wb_ml_<fmt>.json, for filters.
  hist_odi_careers.json  one row per player: totals, match factors and PNI, first and last year, source mix.
Both carry meta.layer = "Box-score · 1971-2026" and meta.badge, for the page to show next to every figure.

    python scripts/hist_odi.py                    # reads raw/, writes data/white-ball/
    python scripts/hist_odi.py --no-export        # print checks and the legends table only
"""
import argparse
import json
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import link_by_name, matches as cricsheet_matches, named  # noqa: E402
from put_right import cards  # noqa: E402
import packed  # noqa: E402

LAYER = 'Box-score · 1971–{}'                # the year of the latest ODI goes in when the files are written
BADGE = ('Box-score layer: built from scorecards (runs, balls, outs, wickets) for every men\'s ODI since 1971. '
         'Not comparable to Runs Added or WPA, which come from ball-by-ball data (2003 on).')
K_OUTS, K_BALLS = 5.0, 150.0          # shrinkage priors for the rest-of-match level
W_OUTS = 0.5                          # share of par charged on outs (the rest on balls)
TEAM_ALIAS = {'P.N.G.': 'Papua New Guinea', 'U.A.E.': 'United Arab Emirates', 'U.S.A.': 'United States of America'}
BOWLER_KINDS = {'bowled', 'caught', 'lbw', 'stumped', 'caught and bowled', 'hit wicket'}
NOT_OUT_KINDS = {'retired hurt', 'retired not out'}
LEGENDS = ['Sachin Tendulkar', 'Michael Bevan', 'Wasim Akram', 'Waqar Younis', 'Sanath Jayasuriya', 'Brian Lara',
           'Glenn McGrath', 'Shane Warne', 'Ricky Ponting']


# ---------------------------------------------------------------- Kaggle scorecards
def load_kaggle(path):
    z = zipfile.ZipFile(path)
    M = pd.read_csv(z.open('odi_Matches_Data.csv'))
    B = pd.read_csv(z.open('odi_Batting_Card.csv'))
    W = pd.read_csv(z.open('odi_Bowling_Card.csv'))
    P = pd.read_csv(z.open('players_info.csv'), usecols=['player_id', 'player_name'])
    report = {}
    report['kaggle_rows_without_date_dropped'] = int(M['Match Date'].isna().sum())
    M = M.dropna(subset=['Match Date']).copy()
    for c in ['Team1 Name', 'Team2 Name']:
        M[c] = M[c].replace(TEAM_ALIAS)
    m = pd.DataFrame(dict(
        key='k:' + M['Match ID'].astype(int).astype(str), src='K', date=M['Match Date'],
        t1=M['Team1 Name'], t2=M['Team2 Name'], ground=M['Match Venue (Stadium)'].fillna(''),
        country=M['Match Venue (Country)'].fillna(''), odi_no=M['ODI Match No'].astype(int),
        result=M['Match Result Text'].fillna('')))
    kid = 'k:' + M['Match ID'].astype(int).astype(str)
    valid = set(kid)

    n0 = len(B)
    B = B.dropna(subset=['batsman', 'runs']).drop_duplicates()
    B = B[B.wicketType != 'DNB']
    B = B.assign(mk='k:' + B['Match ID'].astype(int).astype(str), pid='k:' + B.batsman.astype(int).astype(str))
    dup_b = int(B.duplicated(['mk', 'pid']).sum())
    B = B.drop_duplicates(['mk', 'pid'])
    out = B.isOut.astype(str).eq('True') & ~B.wicketType.isin(['retired not out', 'not out'])
    bat = pd.DataFrame(dict(mk=B.mk, pid=B.pid, team=B.team.replace(TEAM_ALIAS), runs=B.runs.astype(int),
                            balls=B.balls.fillna(0).astype(int), outs=out.astype(int), f4=B.fours.fillna(0).astype(int),
                            f6=B.sixes.fillna(0).astype(int)))
    more = pd.DataFrame([dict(mk='k:' + r['match'], pid=r['id'], team=r['team'], runs=r['runs'], balls=r['balls'], outs=r['out'], f4=r['f4'], f6=r['f6']) for r in cards('ODI')])
    bat = pd.concat([bat, more], ignore_index=True)                      # the supersubs of 2005 and 2006, and the men who came in for somebody hurt
    W = W.dropna(subset=['bowler id', 'balls']).drop_duplicates()
    W = W.assign(mk='k:' + W['Match ID'].astype(int).astype(str), pid='k:' + W['bowler id'].astype(int).astype(str))
    dup_w = int(W.duplicated(['mk', 'pid']).sum())
    W = W.drop_duplicates(['mk', 'pid'])
    bowl = pd.DataFrame(dict(mk=W.mk, pid=W.pid, team=W.team.replace(TEAM_ALIAS), balls=W.balls.astype(int),
                             conc=W.conceded.astype(int), wkts=W.wickets.astype(int)))
    bat, bowl = bat[bat.mk.isin(valid)], bowl[bowl.mk.isin(valid)]
    names = {**named(), **{'k:' + str(int(r.player_id)): r.player_name for r in P.itertuples()}}      # and the few it leaves out, found by their figures
    report.update(kaggle_batting_rows_read=n0, kaggle_dup_batting_lines_dropped=dup_b, kaggle_dup_bowling_lines_dropped=dup_w)
    # reconciliation: batters' runs + extras = team total
    tot = pd.concat([M[['Match ID', 'Team1 Name', 'Team1 Runs Scored', 'Team1 Extras Rec']].set_axis(['id', 'team', 'tot', 'ext'], axis=1),
                     M[['Match ID', 'Team2 Name', 'Team2 Runs Scored', 'Team2 Extras Rec']].set_axis(['id', 'team', 'tot', 'ext'], axis=1)])
    tot['mk'] = 'k:' + tot.id.astype(int).astype(str)
    s = bat.groupby(['mk', 'team']).runs.sum().rename('bat').reset_index().merge(tot, on=['mk', 'team'])
    report['kaggle_team_innings_reconciled'] = int(len(s))
    report['kaggle_team_innings_exact'] = round(float(((s.tot - s.bat - s.ext) == 0).mean()), 4)
    return m, bat, bowl, names, report


# ---------------------------------------------------------------- Cricsheet box scores
def load_cricsheet(path):
    mrows, brow, wrow, names = [], [], [], {}
    for stem, d in cricsheet_matches(path):
        i = d['info']
        if i.get('gender') != 'male' or i.get('match_type') != 'ODI' or len(i.get('teams', [])) != 2:
            continue
        people = i.get('registry', {}).get('people', {})
        pid = lambda n: 'c:' + people.get(n, n)
        for n in people:
            names[pid(n)] = n
        mk = 'c:' + stem
        mrows.append(dict(key=mk, src='C', date=i['dates'][0], t1=i['teams'][0], t2=i['teams'][1],
                          ground=i.get('venue', ''), country='', odi_no=None,
                          result=json.dumps(i.get('outcome', {}))))
        bat = defaultdict(lambda: [0, 0, 0, 0, 0])          # runs, balls, outs, 4s, 6s
        bowl = defaultdict(lambda: [0, 0, 0])               # balls, conceded, wickets
        team_of = {}
        for inn in [x for x in d.get('innings', []) if not x.get('super_over')][:2]:
            bt = inn['team']
            ft = i['teams'][1] if bt == i['teams'][0] else i['teams'][0]
            for ov in inn.get('overs', []):
                for dl in ov['deliveries']:
                    for p in (dl['batter'], dl['non_striker']):
                        bat[pid(p)]; team_of[pid(p)] = bt
                    ex = dl.get('extras', {})
                    wide, nb = 'wides' in ex, 'noballs' in ex
                    s = bat[pid(dl['batter'])]
                    r = dl['runs']['batter']
                    s[0] += r
                    s[1] += 0 if wide else 1
                    s[3] += int(r == 4 and not dl['runs'].get('non_boundary'))
                    s[4] += int(r == 6)
                    w = bowl[pid(dl['bowler'])]; team_of[pid(dl['bowler'])] = ft
                    w[0] += int(not (wide or nb))
                    w[1] += r + ex.get('wides', 0) + ex.get('noballs', 0)
                    for wk in dl.get('wickets', []):
                        if wk['kind'] not in NOT_OUT_KINDS:
                            bat[pid(wk['player_out'])][2] += 1
                            team_of.setdefault(pid(wk['player_out']), bt)
                        if wk['kind'] in BOWLER_KINDS:
                            w[2] += 1
        for p, s in bat.items():
            brow.append(dict(mk=mk, pid=p, team=team_of[p], runs=s[0], balls=s[1], outs=min(s[2], 1), f4=s[3], f6=s[4]))
        for p, s in bowl.items():
            wrow.append(dict(mk=mk, pid=p, team=team_of[p], balls=s[0], conc=s[1], wkts=s[2]))
    return pd.DataFrame(mrows), pd.DataFrame(brow), pd.DataFrame(wrow), names


# ---------------------------------------------------------------- pairing the two sources
def pair_matches(km, cm):
    idx = {}
    for r in km.itertuples():
        idx.setdefault((r.date, frozenset((r.t1, r.t2))), []).append(r.key)
    pairs = {}
    for r in cm.itertuples():
        d0 = date.fromisoformat(r.date)
        for dd in (0, -1, 1):
            hit = idx.get(((d0 + timedelta(days=dd)).isoformat(), frozenset((r.t1, r.t2))))
            if hit and len(hit) == 1 and hit[0] not in pairs.values():
                pairs[r.key] = hit[0]
                break
    return pairs


def link_ids(pairs, kb, kw, cb, cw):
    votes = defaultdict(Counter)
    agree = dict(bat=[0, 0], bowl=[0, 0])
    for kind, K, C, cols in (('bat', kb, cb, ['runs', 'balls', 'outs']), ('bowl', kw, cw, ['balls', 'conc', 'wkts'])):
        Kg = {k: g for k, g in K[K.mk.isin(set(pairs.values()))].groupby('mk')}
        for ck, g in C[C.mk.isin(set(pairs))].groupby('mk'):
            kg = Kg.get(pairs[ck])
            if kg is None:
                continue
            kk = Counter(map(tuple, kg[cols].values))
            klook = {tuple(v): p for v, p in zip(kg[cols].values, kg.pid)}
            for v, p in zip(map(tuple, g[cols].values), g.pid):
                agree[kind][1] += 1
                if v in kk:
                    agree[kind][0] += 1
                    if kk[v] == 1 and (g[cols].values == v).all(axis=1).sum() == 1:
                        votes[p][klook[v]] += 1
    link = {}
    for c, cnt in votes.items():
        k, n = cnt.most_common(1)[0]
        if n >= 1 and n >= 0.6 * sum(cnt.values()):
            link[c] = k
    # one Kaggle id should take one Cricsheet id; keep the strongest link when two claim it
    best = {}
    for c, k in link.items():
        if k not in best or votes[c][k] > votes[best[k]][k]:
            best[k] = c
    link = {c: k for c, k in link.items() if best[k] == c}
    return link, {k: round(a / n, 4) if n else None for k, (a, n) in agree.items()}


# ---------------------------------------------------------------- metrics
def add_rest(df, cols, year):
    """Rest-of-match sums for each row: the match total of each column minus the row's own."""
    tot = df.groupby('mk')[cols].transform('sum')
    for c in cols:
        df['o' + c] = tot[c] - df[c]
    df['year'] = df.mk.map(year)
    return df


def metrics(bat, bowl, year):
    bat = add_rest(bat, ['runs', 'balls', 'outs'], year)
    bowl = add_rest(bowl, ['conc', 'balls', 'wkts'], year)
    yb = bat.groupby('year')[['runs', 'balls', 'outs']].sum()
    yw = bowl.groupby('year')[['conc', 'balls', 'wkts']].sum()
    Lb_y, Sb_y = (yb.runs / yb.outs), (yb.runs / yb.balls)
    Lw_y, Sw_y = (yw.conc / yw.wkts), (yw.conc / yw.balls)
    Lb = float(yb.runs.sum() / yb.outs.sum())
    Lw = float(yw.conc.sum() / yw.wkts.sum())
    A = (bat.oruns + K_OUTS * bat.year.map(Lb_y)) / (bat.oouts + K_OUTS)
    S = (bat.oruns + K_BALLS * bat.year.map(Sb_y)) / (bat.oballs + K_BALLS)
    bat['A'], bat['S'] = A, S
    bat['imp'] = bat.runs - W_OUTS * bat.outs * A - (1 - W_OUTS) * bat.balls * S
    bat['pni'] = bat.imp * Lb / A
    A = (bowl.oconc + K_OUTS * bowl.year.map(Lw_y)) / (bowl.owkts + K_OUTS)
    S = (bowl.oconc + K_BALLS * bowl.year.map(Sw_y)) / (bowl.oballs + K_BALLS)
    bowl['A'], bowl['S'] = A, S
    bowl['imp'] = W_OUTS * bowl.wkts * A + (1 - W_OUTS) * bowl.balls * S - bowl.conc
    bowl['pni'] = bowl.imp * Lw / A
    return bat, bowl, Lb, Lw


def ratio(a, b):
    return float(a / b) if b else None


def careers(bat, bowl, names, src):
    out = {}
    for p, g in bat.groupby('pid'):
        o = out.setdefault(p, {})
        o.update(bat_inns=int(len(g)), runs=int(g.runs.sum()), balls_faced=int(g.balls.sum()), outs=int(g.outs.sum()),
                 bat_imp=round(float(g.imp.sum()), 1), bat_pni=round(float(g.pni.sum()), 1),
                 bat_pni_inn=round(float(g.pni.mean()), 2))
        o['avg'] = ratio(g.runs.sum(), g.outs.sum())
        o['sr'] = ratio(100 * g.runs.sum(), g.balls.sum())
        o['mf_avg'] = ratio(ratio(g.runs.sum(), g.outs.sum()) or 0, ratio(g.oruns.sum(), g.oouts.sum()) or 1) if g.outs.sum() else None
        o['mf_sr'] = ratio(ratio(g.runs.sum(), g.balls.sum()) or 0, ratio(g.oruns.sum(), g.oballs.sum()) or 1) if g.balls.sum() else None
        o['match_avg'] = ratio(g.oruns.sum(), g.oouts.sum())
    for p, g in bowl.groupby('pid'):
        o = out.setdefault(p, {})
        o.update(bowl_inns=int(len(g)), balls_bowled=int(g.balls.sum()), conceded=int(g.conc.sum()), wkts=int(g.wkts.sum()),
                 bowl_imp=round(float(g.imp.sum()), 1), bowl_pni=round(float(g.pni.sum()), 1),
                 bowl_pni_inn=round(float(g.pni.mean()), 2))
        o['bowl_avg'] = ratio(g.conc.sum(), g.wkts.sum())
        o['econ'] = ratio(6 * g.conc.sum(), g.balls.sum())
        o['bmf_avg'] = (ratio(g.oconc.sum(), g.owkts.sum()) / ratio(g.conc.sum(), g.wkts.sum())) if g.wkts.sum() and g.owkts.sum() else None
        o['bmf_econ'] = (ratio(g.oconc.sum(), g.oballs.sum()) / ratio(g.conc.sum(), g.balls.sum())) if g.conc.sum() and g.balls.sum() else None
        o['match_bowl_avg'] = ratio(g.oconc.sum(), g.owkts.sum())
    both = pd.concat([bat[['pid', 'mk', 'year', 'team']], bowl[['pid', 'mk', 'year', 'team']]])
    for p, g in both.groupby('pid'):
        o = out[p]
        o.update(name=names.get(p, p), id=p, matches=int(g.mk.nunique()), first=int(g.year.min()), last=int(g.year.max()),
                 teams=sorted(g.team.dropna().unique().tolist()),
                 share_cricsheet=round(float(g.mk.map(src).eq('C').mean()), 3))
    for o in out.values():
        for k, v in list(o.items()):
            if isinstance(v, float):
                o[k] = round(v, 4)
    return out


def calibrate(bat, bowl, link_rev_names, wbml_path):
    """Correlate box-score impact with Runs Added for the same player in the same ODI (2003-2026, full-member matches)."""
    if not Path(wbml_path).exists():
        return None
    d = packed.load(wbml_path)
    mdate = [m[1] for m in d['matches']]
    res = {}
    for kind, df, rows, cols in (('bat', bat, d['bat'], d['bat_cols']), ('bowl', bowl, d['bowl'], d['bowl_cols'])):
        ip, im, iv = cols.index('p'), cols.index('m'), cols.index('v')
        ra = {(d['players'][r[ip]], mdate[r[im]]): r[iv] for r in rows}
        x, y = [], []
        for r in df[['pid', 'date', 'imp']].itertuples(index=False):
            for nm in link_rev_names.get(r.pid, ()):
                v = ra.get((nm, r.date))
                if v is not None:
                    x.append(r.imp); y.append(v)
                    break
        if len(x) > 100:
            res[kind] = dict(n=len(x), r_innings=round(float(np.corrcoef(x, y)[0, 1]), 3))
    return res


def compact(bat, bowl, matches, careers_, cs_name):
    players = sorted(careers_, key=lambda p: careers_[p]['name'])
    pidx = {p: i for i, p in enumerate(players)}
    teams = sorted(set(matches.t1) | set(matches.t2))
    tidx = {t: i for i, t in enumerate(teams)}
    matches = matches.sort_values(['date', 'key']).reset_index(drop=True)
    midx = {k: i for i, k in enumerate(matches.key)}
    match_cols = ['date', 'year', 't1', 't2', 'ground', 'country', 'odi_no', 'src']
    mrows = [[r.date, int(r.date[:4]), tidx[r.t1], tidx[r.t2], r.ground, r.country,
              None if pd.isna(r.odi_no) else int(r.odi_no), r.src] for r in matches.itertuples()]
    def opp(mk, t):
        m = matches.iloc[midx[mk]]
        return tidx[m.t2] if t == m.t1 else tidx[m.t1]
    bat_cols = ['p', 'm', 't', 'o', 'runs', 'balls', 'outs', 'f4', 'f6', 'oR', 'oB', 'oO', 'imp', 'pni']
    bowl_cols = ['p', 'm', 't', 'o', 'balls', 'conc', 'wkts', 'oC', 'oB', 'oW', 'imp', 'pni']
    b = [[pidx[r.pid], midx[r.mk], tidx.get(r.team, -1), opp(r.mk, r.team), r.runs, r.balls, r.outs, r.f4, r.f6,
          int(r.oruns), int(r.oballs), int(r.oouts), round(r.imp, 2), round(r.pni, 2)] for r in bat.itertuples()]
    w = [[pidx[r.pid], midx[r.mk], tidx.get(r.team, -1), opp(r.mk, r.team), r.balls, r.conc, r.wkts,
          int(r.oconc), int(r.oballs), int(r.owkts), round(r.imp, 2), round(r.pni, 2)] for r in bowl.itertuples()]
    names = [careers_[p]['name'] for p in players]
    # cs: the player's Cricsheet name (null for careers that ended before 2002), so the page can open the
    # ball-by-ball Player Lab for them
    return dict(players=names, player_ids=players, cs=[cs_name.get(p) for p in players], teams=teams, match_cols=match_cols, matches=mrows,
                bat_cols=bat_cols, bat=b, bowl_cols=bowl_cols, bowl=w)


def main():
    ap = argparse.ArgumentParser()
    root = Path(__file__).resolve().parent.parent
    ap.add_argument('--kaggle', default=None, help='Kaggle ODI scorecard ZIP (default: data/baselines/kaggle_odis.zip, see freeze_baselines.py)')
    ap.add_argument('--raw', default=None, help='folder holding odis_json.zip (default: raw/ of the main checkout)')
    ap.add_argument('--out', default=str(root / 'data' / 'white-ball'))
    ap.add_argument('--no-export', action='store_true')
    a = ap.parse_args()
    raw = Path(a.raw) if a.raw else next(p for p in [root / 'raw', *[q / 'raw' for q in root.parents]] if (p / 'odis_json.zip').exists())
    kz = Path(a.kaggle) if a.kaggle else root / 'data' / 'baselines' / 'kaggle_odis.zip'

    km, kb, kw, knames, report = load_kaggle(kz)
    cm, cb, cw, cnames = load_cricsheet(raw / 'odis_json.zip')
    last_k = km.date.max()
    pairs = pair_matches(km, cm)
    link, agree = link_ids(pairs, kb, kw, cb, cw)
    more = link_by_name(link, (kb, kw), (cb, cw), knames, cnames, pairs, dict(zip([*km.key, *cm.key], [*km.date, *cm.date])))
    link.update(more)
    report['linked_by_name'] = sorted(cnames[c] for c in more)
    report.update(kaggle_last_date=last_k, cricsheet_odis=int(len(cm)), paired_matches=len(pairs),
                  linked_players=len(link), exact_line_agreement=agree)

    # Cricsheet matches after Kaggle's last date (and not paired) extend the layer to 2026
    new = cm[(cm.date > last_k) & ~cm.key.isin(pairs)]
    nb, nw = cb[cb.mk.isin(set(new.key))].copy(), cw[cw.mk.isin(set(new.key))].copy()
    nb['pid'] = nb.pid.map(lambda p: link.get(p, p))
    nw['pid'] = nw.pid.map(lambda p: link.get(p, p))
    matches = pd.concat([km, new], ignore_index=True)
    bat = pd.concat([kb, nb], ignore_index=True)
    bowl = pd.concat([kw, nw], ignore_index=True)
    names = {**cnames, **knames}
    for c, k in link.items():                                              # the few men players_info leaves out
        names.setdefault(k, cnames.get(c, c))
    for p in set(bat.pid) | set(bowl.pid):
        names.setdefault(p, f'Unnamed (ESPNcricinfo player {p[2:]})')
    report.update(cricsheet_matches_added=int(len(new)), first_added=new.date.min() if len(new) else None,
                  last_date=matches.date.max(), matches=int(len(matches)))

    year = dict(zip(matches.key, matches.date.str[:4].astype(int)))
    bat, bowl, Lb, Lw = metrics(bat, bowl, year)
    bat, bowl = (d[~d.pid.str.contains('Unknown')].copy() for d in (bat, bowl))      # a supplemental file's stand-in for a name it lacks: his wicket counts, but he's nobody
    mdate = dict(zip(matches.key, matches.date))
    bat['date'], bowl['date'] = bat.mk.map(mdate), bowl.mk.map(mdate)
    src = dict(zip(matches.key, matches.src))
    car = careers(bat, bowl, names, src)

    rev = defaultdict(list)
    for c, k in link.items():
        rev[k].append(cnames.get(c, c))
    for c, n in cnames.items():
        rev[c].append(n)
    calib = calibrate(bat, bowl, rev, Path(a.out) / 'wb_ml_ODI.json')
    cs_name = {**cnames, **{k: cnames.get(c, c) for c, k in link.items()}}
    for pid, o in car.items():
        o['cs'] = cs_name.get(pid)
    report['calibration_vs_runs_added'] = calib

    print(json.dumps(report, indent=1, default=str))
    print(f'L (runs per wicket, all ODIs): batting {Lb:.2f}, bowling {Lw:.2f}')
    leg = pd.DataFrame([o for o in car.values() if o['name'] in LEGENDS]).set_index('name')
    print(leg[['first', 'last', 'bat_inns', 'runs', 'avg', 'sr', 'mf_avg', 'mf_sr', 'bat_pni', 'bat_pni_inn']].round(2).to_string())
    print(leg[['bowl_inns', 'wkts', 'bowl_avg', 'econ', 'bmf_avg', 'bmf_econ', 'bowl_pni', 'bowl_pni_inn']].round(2).to_string())
    top = pd.DataFrame(car.values())
    print('\nTop career batting PNI:')
    print(top.nlargest(12, 'bat_pni')[['name', 'first', 'last', 'runs', 'avg', 'sr', 'mf_avg', 'bat_pni']].round(2).to_string(index=False))
    print('\nTop career bowling PNI:')
    print(top.nlargest(12, 'bowl_pni')[['name', 'first', 'last', 'wkts', 'bowl_avg', 'econ', 'bmf_avg', 'bowl_pni']].round(2).to_string(index=False))

    if a.no_export:
        return
    meta = dict(layer=LAYER.format(matches.date.max()[:4]), badge=BADGE, script='scripts/hist_odi.py',
                sources=['Kaggle ESPNcricinfo ODI scorecards (No. 1, Jan 1971, to Mar 2024)',
                         'Cricsheet ODIs after Mar 2024, as box scores'],
                L_bat=round(Lb, 3), L_bowl=round(Lw, 3), priors=dict(outs=K_OUTS, balls=K_BALLS), w_outs=W_OUTS,
                checks=report)
    out = Path(a.out)
    with open(out / 'hist_odi_box.json', 'w', encoding='utf-8') as f:
        json.dump(dict(meta=meta, **compact(bat, bowl, matches, car, cs_name)), f, separators=(',', ':'), ensure_ascii=False)
    rows = sorted(car.values(), key=lambda o: -(o.get('bat_pni', 0) or 0) - (o.get('bowl_pni', 0) or 0))
    with open(out / 'hist_odi_careers.json', 'w', encoding='utf-8') as f:
        json.dump(dict(meta=meta, rows=rows), f, separators=(',', ':'), ensure_ascii=False)
    print('wrote', out / 'hist_odi_box.json', 'and', out / 'hist_odi_careers.json')


if __name__ == '__main__':
    main()
