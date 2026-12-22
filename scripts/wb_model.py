"""Runs Added for white-ball cricket (IPL, men's T20Is and ODIs between full members, plus every men's World Cup match).

Survival isn't the goal in white-ball cricket; resources are. So every ball is valued by run expectancy:
  E(b, w) = runs off the bat a side is expected to add from here, with b legal balls left and w wickets down.
E is fitted per format from completed first innings (all out or full overs), smoothed and forced to rise with
balls left and fall with wickets lost.

Each match gets a conditions factor M = actual bat runs / expected bat runs for the balls actually used in both
innings (E differences), leaving out the player being valued and shrunk toward 1 (prior 150 runs).

Batter, per ball:   runs off the bat + M x (E after - E before)
  so a dot ball costs a little, a wicket costs E(b, w) - E(b, w+1) in match terms: a lot early in an ODI,
  almost nothing at the death of a T20. A run out of the non-striker is charged to the non-striker.
Bowler, per ball:   minus that, ignoring run outs (not the bowler's) and adding wides/no-ball runs against.
Runs Added (RA) sums it over a career; RA/100 balls is the rate. Both sides are centred per format and phase,
so 0 = an average player in that phase.

Match factor (Kimber style): a batter's strike rate (or average) divided by everyone else's in the same matches;
for bowlers, everyone else's economy (or average) divided by theirs.

Outputs (one set per format: IPL, T20I, ODI):
  wb_ml_<fmt>.json     one row per player per match (batting and bowling), with each match's teams, venue, event and
                       the side that batted first (bat1), plus 4s, 6s and dot balls, for the page's filters.
  wb_style_<fmt>.json  batting split by the bowler's type (RAP, LAP, Off, Leg / wrist spin, SLA, Unknown), from
                       data/bowler_styles.csv. Same player and match indexes as wb_ml, loaded only when needed.
  wb_exp_table.json, wb_levels.json   the run expectancy grid and first-innings run rate by year.
A batter's dot ball is a ball faced (not a no-ball) with nothing off the bat; a bowler's is a legal ball with no
runs against the bowler. Boundaries are 4s and 6s that reached the rope (Cricsheet's non_boundary flag excluded).
"""
import pandas as pd, numpy as np, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import venues
from bowler_styles import SUBTYPES, load_subtypes
# usage: python scripts/wb_model.py scratch [data/white-ball]
# scratch holds wb_balls.parquet (parse_wb.py) and match_info.csv (match_info.py); the JSON goes to the second folder.
w = sys.argv[1]
out_dir = sys.argv[2] if len(sys.argv) > 2 else w
b = pd.read_parquet(w + '/wb_balls.parquet')
b['year'] = b.date.str[:4].astype(int)
b.loc[b.fmt != 'ODI', 'length'] = b.loc[b.fmt != 'ODI', 'length'].clip(upper=120)  # a few T20 files carry a 50-over schedule
RET = {'retired hurt', 'retired not out'}
BOWLER_KINDS = {'bowled', 'caught', 'lbw', 'stumped', 'caught and bowled', 'hit wicket'}
b['w1'] = (b.out1.notna() & ~b.kind1.isin(RET)).astype(int)
b['w2'] = (b.out2.notna() & ~b.kind2.isin(RET)).astype(int)
b['nw'] = b.w1 + b.w2
b['key'] = b.mid + '|' + b.inn.astype(str)
b['seq'] = np.arange(len(b))
g = b.groupby('key', sort=False)
b['w_before'] = (g.nw.cumsum() - b.nw).clip(upper=9)
b['w_after'] = (b.w_before + b.nw).clip(upper=10)
b['b_before'] = (b.length - b.legal_before).clip(lower=0)
b['b_after'] = (b.b_before - b.legal).clip(lower=0)
b['bat_cum'] = g.r_bat.cumsum()
tot = g.r_bat.sum()
b['r_rem'] = b.key.map(tot) - b.bat_cum + b.r_bat   # bat runs from this ball (inclusive) to innings end
inn_end = g.agg(balls_used=('legal', 'sum'), wk=('nw', 'sum'), length=('length', 'first'), inn=('inn', 'first'), fmt=('fmt', 'first'))
complete = inn_end[(inn_end.inn == 1) & ((inn_end.wk >= 10) | (inn_end.balls_used >= inn_end.length))].index

# ---- run expectancy table per format ----
E = {}
for fmt, d in b[b.key.isin(complete) & (b.legal == 1)].groupby('fmt'):
    L = 300 if fmt == 'ODI' else 120
    win = 6 if fmt == 'ODI' else 2
    # DLS-style curve per wickets-down count: E(b) = Z * (1 - exp(-b / T)), fitted to the cell means (weighted by
    # how often each state happened). Smooth, zero at b = 0, levels off with many balls left.
    from scipy.optimize import curve_fit
    cnt = d.groupby(['b_before', 'w_before']).r_rem.agg(['mean', 'count']).reset_index()
    grid = np.zeros((L + 1, 11))
    bs = np.arange(L + 1)
    for ww in range(10):
        c = cnt[(cnt.w_before == ww) & (cnt['count'] >= 15) & (cnt.b_before <= L)]
        f = lambda x, Z, T: Z * (1 - np.exp(-x / T))
        Z0 = max(c['mean'].max(), 1) * 1.3 if len(c) else 10
        try:
            (Z, T), _ = curve_fit(f, c.b_before, c['mean'], p0=[Z0, L], sigma=1 / np.sqrt(c['count']), bounds=([1, 5], [2000, 5000]), maxfev=20000)
        except Exception:
            Z, T = grid[L, ww - 1] * 0.7 if ww else 100, L
        grid[:, ww] = f(bs, Z, T)
    # more wickets down is never worth more
    for ww in range(1, 10):
        grid[:, ww] = np.minimum(grid[:, ww], grid[:, ww - 1])
    grid[:, 10] = 0
    grid[0, :] = 0
    E[fmt] = grid

def Ef(fmt, bb, ww):
    gr = E[fmt]
    bb = np.clip(bb, 0, gr.shape[0] - 1)
    return gr[bb, ww]

for fmt in E:
    m = b.fmt == fmt
    b.loc[m, 'E_before'] = Ef(fmt, b.loc[m, 'b_before'].values, b.loc[m, 'w_before'].values)
    b.loc[m, 'E_after'] = Ef(fmt, b.loc[m, 'b_after'].values, b.loc[m, 'w_after'].values)
    b.loc[m, 'E_after_nowkt'] = Ef(fmt, b.loc[m, 'b_after'].values, b.loc[m, 'w_before'].values)
b['xr'] = b.E_before - b.E_after            # expected bat runs consumed by this ball (incl. wicket cost)

# ---- match conditions factor, leave-one-out, shrunk ----
K = 150.0
mt = b.groupby('mid').agg(A=('r_bat', 'sum'), X=('xr', 'sum'))
def loo_factor(df, who):
    p = df.groupby([who, 'mid']).agg(a=('r_bat', 'sum'), x=('xr', 'sum')).reset_index().join(mt, on='mid')
    p['M'] = (p.A - p.a + K) / (p.X - p.x + K)
    return p.set_index([who, 'mid']).M
Mbat = loo_factor(b, 'batter')
Mbowl = loo_factor(b, 'bowler')
b['M_bat'] = Mbat.reindex(pd.MultiIndex.from_arrays([b.batter, b.mid])).values
b['M_bowl'] = Mbowl.reindex(pd.MultiIndex.from_arrays([b.bowler, b.mid])).values

# ---- per-ball values ----
dE_nowkt = b.E_after_nowkt - b.E_before          # resource used by the ball itself
dE_wkt = b.E_after - b.E_after_nowkt             # extra cost of the wicket(s)
b['v_striker'] = b.r_bat + b.M_bat * dE_nowkt
striker_out = ((b.out1 == b.batter) & (b.w1 == 1)) | ((b.out2 == b.batter) & (b.w2 == 1))
ns_out = ((b.out1 == b.non_striker) & (b.w1 == 1)) | ((b.out2 == b.non_striker) & (b.w2 == 1))
b['v_striker'] += np.where(striker_out, b.M_bat * dE_wkt, 0)
b['v_ns'] = np.where(ns_out & ~striker_out, b.M_bat * dE_wkt, 0.0)
bowler_wkt = b.kind1.isin(BOWLER_KINDS)
b['v_bowl'] = -(b.r_bat + b.M_bowl * dE_nowkt) - np.where(bowler_wkt, b.M_bowl * dE_wkt, 0) - (b.r_extras - b.byes_lb)
b['phase'] = np.where(b.fmt == 'ODI', pd.cut(b.over, [-1, 9, 39, 99], labels=['pp', 'mid', 'death']).astype(str),
                      pd.cut(b.over, [-1, 5, 14, 99], labels=['pp', 'mid', 'death']).astype(str))
b['faced'] = (b.wide == 0).astype(int)
# centre both sides so 0 = an average batter/bowler in that format and phase
_bat = b.groupby(['fmt', 'phase']).apply(lambda x: (x.v_striker.sum() + x.v_ns.sum()) / max(x.faced.sum(), 1), include_groups=False)
_bowl = b.groupby(['fmt', 'phase']).apply(lambda x: x.v_bowl.sum() / max(x.legal.sum(), 1), include_groups=False)
_k = pd.MultiIndex.from_arrays([b.fmt, b.phase])
b['v_striker'] = b.v_striker - b.faced * _bat.reindex(_k).values
b['v_bowl'] = b.v_bowl - b.legal * _bowl.reindex(_k).values
b['bowled_legal'] = b.legal
b['bw'] = bowler_wkt.astype(int)
b['conc'] = b.r_bat + b.r_extras - b.byes_lb

# ---- how runs came: boundaries, dot balls, bowling type ----
b['is4'] = ((b.r_bat == 4) & (b.non_boundary == 0)).astype(int)
b['is6'] = ((b.r_bat == 6) & (b.non_boundary == 0)).astype(int)
b['dot_bat'] = ((b.faced == 1) & (b.noball == 0) & (b.r_bat == 0)).astype(int)   # faced, nothing off the bat
b['dot_bowl'] = ((b.legal == 1) & (b.conc == 0)).astype(int)                       # legal, no runs against the bowler
b['s_out'] = striker_out.astype(int)
styles = load_subtypes()
b['btype'] = b.bowler_id.map(styles).fillna('Unknown')
for fmt, d in b[b.faced == 1].groupby('fmt'):
    known = d.btype != 'Unknown'
    print(f'{fmt}: bowling type known for {100 * known.mean():.2f}% of {len(d):,} balls faced;',
          ', '.join(f'{k} {100 * v:.1f}%' for k, v in d.btype.value_counts(normalize=True).items()))
    print('   most balls with no type:', d[~known].bowler.value_counts().head(6).to_dict())

# credit non-striker run-out penalties to the non-striker
st = b[['fmt', 'batter', 'mid', 'year', 'phase', 'v_striker', 'r_bat', 'faced', 'bat_team']].rename(columns={'v_striker': 'v'})
outs = pd.concat([b[b.w1 == 1][['fmt', 'out1', 'mid', 'inn']].rename(columns={'out1': 'batter'}),
                  b[b.w2 == 1][['fmt', 'out2', 'mid', 'inn']].rename(columns={'out2': 'batter'})])

# ---- run expectancy table for display: overs left x wickets down ----
et_rows = []
for fmt, gr in E.items():
    step = 30 if fmt == 'ODI' else 12
    for bb in range(step, gr.shape[0], step):
        for ww in range(10):
            et_rows.append(dict(fmt=fmt, overs_left=bb // 6, wkts_down=ww, exp_runs=round(float(gr[bb, ww]), 1)))
# ---- scoring level by season ----
lv = b[b.inn == 1].groupby(['fmt', 'year']).agg(runs=('r_total', 'sum'), balls=('legal', 'sum'), matches=('mid', 'nunique')).reset_index()
lv_rows = [dict(fmt=r.fmt, year=int(r.year), run_rate=round(6 * r.runs / r.balls, 2), matches=int(r.matches)) for r in lv.itertuples() if r.matches >= 5]

meta = [dict(label='Model', value='scripts/wb_model.py in the GitHub repo'),
        dict(label='Input', value=f'Cricsheet ball-by-ball: IPL 2008–{b.year[b.fmt == "IPL"].max()}, men\'s T20Is and ODIs between ICC full members and every men\'s World Cup match (Afghanistan from supplemental data), to {b.date.max()}')]
for name, rows in [('wb_exp_table', et_rows), ('wb_levels', lv_rows)]:
    with open(out_dir + '/' + name + '.json', 'w', encoding='utf-8', newline='\n') as dest:
        json.dump(dict(rows=rows, meta=meta), dest, allow_nan=False)
# sanity: league-wide average value per ball should be ~0
for fmt in ['IPL', 'T20I', 'ODI']:
    d = b[b.fmt == fmt]
    print(fmt, 'mean bat value/100 balls', round(100 * (d.v_striker.sum() + d.v_ns.sum()) / d.faced.sum(), 2),
          'bowl', round(100 * d.v_bowl.sum() / d.legal.sum(), 2), '| E(full,0)=', round(E[fmt][-1, 0], 1))

# ---- match-level export for the filterable site: one row per player per match, one file per format ----
mi = pd.read_csv(w + '/match_info.csv', dtype={'file': str}).fillna('')
mi = mi[mi.fmt != 'Test'].copy()
mi['mid'] = mi.fmt + ':' + mi.file
mi = mi.set_index('mid')
used = sorted(b.mid.unique())
mi = mi.reindex(used)
mi['place'] = mi.city.where(mi.city != '', mi.venue)
mi['bat1'] = b[b.inn == 1].groupby('mid').bat_team.first().reindex(used).fillna('')
evt = pd.concat([mi[['fmt', 'event', 'season', 'team1']].rename(columns={'team1': 't'}), mi[['fmt', 'event', 'season', 'team2']].rename(columns={'team2': 't'})])
nteams = evt.groupby(['fmt', 'event', 'season']).t.nunique()
def kind(r):
    k = venues.event_kind(r.fmt, r.event)
    if k in ('IPL', 'ICC event'):
        return k
    return 'Bilateral' if r.event == '' or nteams.get((r.fmt, r.event, r.season), 2) <= 2 else 'Other tournament'
mi['kind'] = [kind(r) for r in mi.itertuples()]
SIDE = {'home': 0, 'away': 1, 'neutral': 2}

# batting: striker values + non-striker run-out penalties, per player-match-phase
opp_of = b.groupby(['mid', 'bat_team']).bowl_team.first()
sv = st.groupby(['batter', 'mid', 'bat_team', 'phase']).agg(v=('v', 'sum'), balls=('faced', 'sum'), runs=('r_bat', 'sum')).reset_index()
nsv = b[b.v_ns != 0].groupby(['non_striker', 'mid', 'bat_team', 'phase']).v_ns.sum().reset_index().rename(columns={'non_striker': 'batter', 'v_ns': 'v'})
sv = pd.concat([sv, nsv.assign(balls=0, runs=0)]).groupby(['batter', 'mid', 'bat_team', 'phase']).sum(numeric_only=True).reset_index()
wide = sv.pivot_table(index=['batter', 'mid', 'bat_team'], columns='phase', values=['v', 'balls', 'runs'], aggfunc='sum', fill_value=0)
wide.columns = [f'{a}_{c}' for a, c in wide.columns]
wide = wide.reset_index()
for ph in ['pp', 'mid', 'death']:
    for a in ['v', 'balls', 'runs']:
        if f'{a}_{ph}' not in wide:
            wide[f'{a}_{ph}'] = 0
ob = outs.groupby(['batter', 'mid']).size().rename('outs')
wide = wide.join(ob, on=['batter', 'mid']).fillna({'outs': 0})
how = b.groupby(['batter', 'mid', 'bat_team']).agg(f4=('is4', 'sum'), f6=('is6', 'sum'), dot=('dot_bat', 'sum'))
wide = wide.join(how, on=['batter', 'mid', 'bat_team']).fillna({'f4': 0, 'f6': 0, 'dot': 0})
# match factor others (both sides, every batter but this one)
pmb = wide.assign(r=wide.runs_pp + wide.runs_mid + wide.runs_death, f=wide.balls_pp + wide.balls_mid + wide.balls_death)
tot = pmb.groupby('mid').agg(R=('r', 'sum'), Fb=('f', 'sum'), O=('outs', 'sum'))
pmb = pmb.join(tot, on='mid')
pmb['opp'] = [opp_of.get((m, t)) for m, t in zip(pmb.mid, pmb.bat_team)]
# bowling
bw2 = b.groupby(['bowler', 'mid', 'bowl_team', 'bat_team', 'phase']).agg(v=('v_bowl', 'sum'), balls=('legal', 'sum'), conc=('conc', 'sum'), wk=('bw', 'sum')).reset_index()
ww = bw2.pivot_table(index=['bowler', 'mid', 'bowl_team', 'bat_team'], columns='phase', values=['v', 'balls', 'conc', 'wk'], aggfunc='sum', fill_value=0)
ww.columns = [f'{a}_{c}' for a, c in ww.columns]
ww = ww.reset_index()
for ph in ['pp', 'mid', 'death']:
    for a in ['v', 'balls', 'conc', 'wk']:
        if f'{a}_{ph}' not in ww:
            ww[f'{a}_{ph}'] = 0
ww['c'] = ww.conc_pp + ww.conc_mid + ww.conc_death
ww['lb'] = ww.balls_pp + ww.balls_mid + ww.balls_death
ww['wk'] = ww.wk_pp + ww.wk_mid + ww.wk_death
tw = ww.groupby('mid').agg(C=('c', 'sum'), LB=('lb', 'sum'), WK=('wk', 'sum'))
ww = ww.join(tw, on='mid')
howw = b.groupby(['bowler', 'mid', 'bowl_team']).agg(dot=('dot_bowl', 'sum'), c4=('is4', 'sum'), c6=('is6', 'sum'))
ww = ww.join(howw, on=['bowler', 'mid', 'bowl_team']).fillna({'dot': 0, 'c4': 0, 'c6': 0})
# batting by bowling type: striker balls only (a non-striker's run out belongs to no bowling type)
sty = b.groupby(['batter', 'mid', 'bat_team', 'btype']).agg(balls=('faced', 'sum'), runs=('r_bat', 'sum'), outs=('s_out', 'sum'), v=('v_striker', 'sum'),
                                                          f4=('is4', 'sum'), f6=('is6', 'sum'), dot=('dot_bat', 'sum')).reset_index()
sty = sty[(sty.balls > 0) | (sty.outs > 0)]
sty['opp'] = [opp_of.get((m, t)) for m, t in zip(sty.mid, sty.bat_team)]
SUB_IDX = {s: i for i, s in enumerate(SUBTYPES)}

match_cols = ['fmt', 'date', 'year', 't1', 't2', 'place', 'country', 'event', 'kind', 'season', 'side1', 'side2', 'bat1']
bat_cols = ['p', 'm', 't', 'o', 'runs', 'balls', 'outs', 'v', 'v_pp', 'b_pp', 'v_mid', 'b_mid', 'v_death', 'b_death', 'oR', 'oF', 'oO', 'f4', 'f6', 'dot']
bowl_cols = ['p', 'm', 't', 'o', 'balls', 'conc', 'wkts', 'v', 'v_pp', 'b_pp', 'v_mid', 'b_mid', 'v_death', 'b_death', 'oC', 'oB', 'oW', 'dot', 'c4', 'c6']
style_cols = ['p', 'm', 't', 'o', 's', 'balls', 'runs', 'outs', 'v', 'f4', 'f6', 'dot']
for fmt in ['IPL', 'T20I', 'ODI']:
    ids = [m for m in used if m.startswith(fmt + ':')]
    midx = {m: i for i, m in enumerate(ids)}
    bf = b[b.fmt == fmt]
    teams = sorted(set(bf.bat_team) | set(bf.bowl_team))
    tidx = {t: i for i, t in enumerate(teams)}
    pb, pw, ps = pmb[pmb.mid.isin(midx)], ww[ww.mid.isin(midx)], sty[sty.mid.isin(midx)]
    players = sorted(set(pb.batter) | set(pw.bowler))
    pidx = {p: i for i, p in enumerate(players)}
    match_rows = [[r.fmt, r.date, int(str(r.date)[:4]), tidx.get(r.team1, -1), tidx.get(r.team2, -1), r.place,
                   venues.CITY_COUNTRY.get(r.place, 'Other'), r.event, r.kind, r.season,
                   SIDE[venues.venue_side(r.fmt, r.team1, r.team2, r.place)], SIDE[venues.venue_side(r.fmt, r.team2, r.team1, r.place)],
                   tidx.get(r.bat1, -1)] for r in mi.loc[ids].itertuples()]
    bat_pm = [[pidx[r.batter], midx[r.mid], tidx[r.bat_team], tidx.get(r.opp, -1), int(r.r), int(r.f), int(r.outs),
               round(r.v_pp + r.v_mid + r.v_death, 3), round(r.v_pp, 3), int(r.balls_pp), round(r.v_mid, 3), int(r.balls_mid), round(r.v_death, 3),
               int(r.balls_death), int(r.R - r.r), int(r.Fb - r.f), int(r.O - r.outs), int(r.f4), int(r.f6), int(r.dot)] for r in pb.itertuples()]
    bowl_pm = [[pidx[r.bowler], midx[r.mid], tidx[r.bowl_team], tidx[r.bat_team], int(r.lb), int(r.c), int(r.wk), round(r.v_pp + r.v_mid + r.v_death, 3),
                round(r.v_pp, 3), int(r.balls_pp), round(r.v_mid, 3), int(r.balls_mid), round(r.v_death, 3), int(r.balls_death),
                int(r.C - r.c), int(r.LB - r.lb), int(r.WK - r.wk), int(r.dot), int(r.c4), int(r.c6)] for r in pw.itertuples()]
    style_pm = [[pidx[r.batter], midx[r.mid], tidx[r.bat_team], tidx.get(r.opp, -1), SUB_IDX[r.btype], int(r.balls), int(r.runs), int(r.outs),
                 round(r.v, 2), int(r.f4), int(r.f6), int(r.dot)] for r in ps.itertuples()]
    ml = dict(meta=meta, players=players, teams=teams, match_cols=match_cols, matches=match_rows,
              bat_cols=bat_cols, bat=bat_pm, bowl_cols=bowl_cols, bowl=bowl_pm)
    with open(f'{out_dir}/wb_ml_{fmt}.json', 'w', encoding='utf-8', newline='\n') as dest:
        json.dump(ml, dest, separators=(',', ':'), allow_nan=False)
    # Lazy companion: same player and match indexes as wb_ml_<fmt>.json, so the page's filters apply unchanged.
    with open(f'{out_dir}/wb_style_{fmt}.json', 'w', encoding='utf-8', newline='\n') as dest:
        json.dump(dict(meta=meta, subtypes=list(SUBTYPES), bat_cols=style_cols, bat=style_pm), dest, separators=(',', ':'), allow_nan=False)
    print(fmt, 'matchlevel', len(bat_pm), len(bowl_pm), len(players), len(ids), '| style rows', len(style_pm))
