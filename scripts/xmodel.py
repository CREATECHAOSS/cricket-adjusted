"""Expected-runs / expected-dismissals model for Test cricket, 2001–2025 (Cricsheet ball-by-ball, men's Tests).

Cricket's xG problem: no public ball-tracking, so 'expected' here means
"what an average batter (or bowler) would have done on the exact same balls":
same innings of the match (1st–4th), same age of the ball (overs since the new ball),
same kind of batter at the other end (top 7 vs tail), on that same pitch in that same match,
and against the same bowlers (or, for bowlers, the same batters).

Every ball gets an expected dismissal chance and expected runs:
    expected = phase rate x match factor x opponent factor
Factors are fitted together by iterative proportional fitting (a multiplicative Poisson model),
each player/match factor shrunk toward 1 with a prior (outs: 10, runs: 300) so small samples stay modest.

Batters:  xAvg = expected runs / expected dismissals for an average batter on their balls.
          Bat+ = 100 x Avg / xAvg  (100 = average Test batter in that spot; 150 = 50% better)
          Survival+ = 100 x xOuts / Outs, Scoring+ = 100 x Runs / xRuns  (Bat+ = Survival+ x Scoring+ / 100)
Bowlers:  xWkts, xRuns for an average bowler on their balls.  Bowl+ = 100 x xAvg / Avg.
"""
import pandas as pd, numpy as np, json, sys
w = sys.argv[1]
b = pd.read_parquet(w + '/balls.parquet')
inns = pd.read_parquet(w + '/inns.parquet')
pos = inns.set_index(['mid', 'inn', 'batter']).pos

b['age'] = pd.cut(b.over % 80, [-1, 9, 24, 49, 69, 79], labels=['0-10', '10-25', '25-50', '50-70', '70-80']).astype(str)
b['bpos'] = pos.reindex(pd.MultiIndex.from_arrays([b.mid, b.inn, b.batter])).values
b['tl'] = (b.bpos >= 8).astype(int)
b['innc'] = b.inn.clip(upper=4)
b['state'] = b.innc.astype(str) + '|' + b.age + '|' + b['tl'].astype(str)
b['year'] = b.date.str[:4].astype(int)

RETIRED = {'retired hurt', 'retired not out'}
BOWLER_KINDS = {'bowled', 'caught', 'lbw', 'stumped', 'caught and bowled', 'hit wicket'}
striker_out = ((b.out1 == b.batter) & ~b.kind1.isin(RETIRED)) | ((b.out2 == b.batter) & ~b.kind2.isin(RETIRED))
b['s_out'] = striker_out.astype(int)
b['bw_wkt'] = (b.kind1.isin(BOWLER_KINDS)).astype(int)
b['faced'] = (b.wide == 0).astype(int)
b['conceded'] = b.r_total - b.byes_lb  # bowler's runs: off the bat + wides + no-balls

F = b[b.faced == 1].copy()          # balls faced by a batter
A = b.copy()                         # all deliveries, for bowlers' runs conceded


def ipf(df, target, k, iters=12, factors=('mid', 'bowler', 'batter')):
    """Fit target ~ base[state] * prod(factor levels). Returns frame of fitted factor columns."""
    f = {c: pd.Series(1.0, index=df[c].unique()) for c in factors}
    base = df.groupby('state')[target].mean()
    for _ in range(iters):
        mult = np.ones(len(df))
        for c in factors:
            mult *= df[c].map(f[c]).values
        # base
        tmp = df[['state']].assign(m=mult, y=df[target].values)
        g = tmp.groupby('state').agg(y=('y', 'sum'), m=('m', 'sum'))
        base = g.y / g.m
        bvals = df.state.map(base).values
        for c in factors:
            exp_wo = bvals * mult / df[c].map(f[c]).values
            g = pd.DataFrame({'c': df[c].values, 'y': df[target].values, 'e': exp_wo}).groupby('c').agg(y=('y', 'sum'), e=('e', 'sum'))
            new = (g.y + k) / (g.e + k)
            mult = exp_wo * df[c].map(new).values / bvals
            f[c] = new
    return base, f


def expected(df, base, f, use):
    e = df.state.map(base).values.copy()
    for c in use:
        e *= df[c].map(f[c]).values
    return e

K_OUT, K_RUN = 10, 300
bo, fo = ipf(F, 's_out', K_OUT)
br, fr = ipf(F, 'r_bat', K_RUN)
F['xo_base'] = expected(F, bo, fo, [])
F['xo_cond'] = expected(F, bo, fo, ['mid'])
F['xo'] = expected(F, bo, fo, ['mid', 'bowler'])
F['xr_base'] = expected(F, br, fr, [])
F['xr_cond'] = expected(F, br, fr, ['mid'])
F['xr'] = expected(F, br, fr, ['mid', 'bowler'])

# bowlers: wickets on faced balls, runs conceded on all deliveries
bw, fw = ipf(F, 'bw_wkt', K_OUT)
A2 = A.copy()
bc, fc = ipf(A2, 'conceded', K_RUN)
F['xw'] = expected(F, bw, fw, ['mid', 'batter'])
A2['xc'] = expected(A2, bc, fc, ['mid', 'batter'])

# Calibrate: the player's own factor is left out, so rescale each phase so expected totals equal
# actual totals there. That makes 100 the ball-weighted average Test batter (or bowler).
def calibrate(df, xcol, ycol):
    s = df.groupby('state')[ycol].sum() / df.groupby('state')[xcol].sum()
    df[xcol] = df[xcol] * df.state.map(s).values
for xc_, yc_ in [('xo_base', 's_out'), ('xo_cond', 's_out'), ('xo', 's_out'),
                 ('xr_base', 'r_bat'), ('xr_cond', 'r_bat'), ('xr', 'r_bat'), ('xw', 'bw_wkt')]:
    calibrate(F, xc_, yc_)
calibrate(A2, 'xc', 'conceded')

matches = pd.read_csv(w + '/matches.csv', dtype={'mid': str})
team_of = pd.concat([b[['batter', 'bat_team']].rename(columns={'batter': 'p', 'bat_team': 't'}),
                     b[['bowler', 'bowl_team']].rename(columns={'bowler': 'p', 'bowl_team': 't'})])
team_of = team_of[team_of.t != 'ICC World XI'].groupby('p').t.agg(lambda s: '/'.join(sorted(s.unique())))

# ---- batter table ----
gb = F.groupby('batter').agg(balls=('faced', 'sum'), runs=('r_bat', 'sum'), outs=('s_out', 'sum'),
                             xo=('xo', 'sum'), xr=('xr', 'sum'), xo_c=('xo_cond', 'sum'), xr_c=('xr_cond', 'sum'),
                             xo_b=('xo_base', 'sum'), xr_b=('xr_base', 'sum'), tests=('mid', 'nunique'),
                             first=('year', 'min'), last=('year', 'max'),
                             fours=('r_bat', lambda s: (s == 4).sum()), sixes=('r_bat', lambda s: (s == 6).sum()),
                             dots=('r_bat', lambda s: (s == 0).sum()))
top = F[F.tl == 0].groupby('batter').size()
gb['top7_share'] = (top.reindex(gb.index).fillna(0) / gb.balls)
gb = gb[(gb.balls >= 3000) & (gb.outs >= 15) & (gb.top7_share >= 0.6)]
gb['avg'] = gb.runs / gb.outs
gb['xavg'] = gb.xr / gb.xo
gb['bat_plus'] = 100 * gb.avg / gb.xavg
gb['survival_plus'] = 100 * gb.xo / gb.outs
gb['scoring_plus'] = 100 * gb.runs / gb.xr
gb['runs_above_avg'] = (gb.avg - gb.xavg) * gb.outs
gb['pitch_toughness'] = 100 * (gb.xr_b / gb.xo_b) / (gb.xr_c / gb.xo_c)
gb['attack_toughness'] = 100 * (gb.xr_c / gb.xo_c) / gb.xavg
gb['balls_per_dismissal'] = gb.balls / gb.outs
gb['sr'] = 100 * gb.runs / gb.balls
gb['boundary_pct'] = 100 * (gb.fours * 4 + gb.sixes * 6) / gb.runs
gb['dot_pct'] = 100 * gb.dots / gb.balls
gb['team'] = team_of.reindex(gb.index).values
gb = gb.sort_values('bat_plus', ascending=False)

# ---- bowler table ----
gw = F.groupby('bowler').agg(balls=('faced', 'sum'), wkts=('bw_wkt', 'sum'), xw=('xw', 'sum'), tests=('mid', 'nunique'),
                             first=('year', 'min'), last=('year', 'max'))
gc = A2.groupby('bowler').agg(conceded=('conceded', 'sum'), xc=('xc', 'sum'))
gw = gw.join(gc)
top_w = F[(F.bw_wkt == 1) & (F.tl == 0)].groupby('bowler').size()
gw = gw[(gw.balls >= 3000) & (gw.wkts >= 30)]
gw['top7_wkt_pct'] = 100 * top_w.reindex(gw.index).fillna(0) / gw.wkts
gw['avg'] = gw.conceded / gw.wkts
gw['xavg'] = gw.xc / gw.xw
gw['bowl_plus'] = 100 * gw.xavg / gw.avg
gw['wkts_plus'] = 100 * gw.wkts / gw.xw
gw['econ_plus'] = 100 * gw.xc / gw.conceded
gw['wkts_above_exp'] = gw.wkts - gw.xw
gw['sr'] = gw.balls / gw.wkts
gw['econ'] = 6 * gw.conceded / gw.balls
gw['team'] = team_of.reindex(gw.index).values
gw = gw.sort_values('bowl_plus', ascending=False)

# ---- batter by year (for trend chart) ----
qual = set(gb.index)
gy = F[F.batter.isin(qual)].groupby(['batter', 'year']).agg(balls=('faced', 'sum'), runs=('r_bat', 'sum'), outs=('s_out', 'sum'), xo=('xo', 'sum'), xr=('xr', 'sum'))
gy = gy[gy.balls >= 300].reset_index()
# yearly Bat+ with mild shrink toward 100 so a 2-out year can't explode
gy['bat_plus'] = 100 * ((gy.runs + 3 * gy.xr / gy.xo) / (gy.outs + 3)) / (gy.xr / gy.xo)

# ---- phase table: league-wide average by innings & ball age (the baseline itself) ----
ph = F[F.tl == 0].groupby(['innc', 'age']).agg(runs=('r_bat', 'sum'), outs=('s_out', 'sum'), balls=('faced', 'sum')).reset_index()
ph['avg'] = ph.runs / ph.outs
ph['balls_per_out'] = ph.balls / ph.outs

# ---- match factor (Kimber-style): own average vs everyone else's in the same Tests ----
# Batters: other top-7 batters in those matches (both sides, player excluded).
it = inns[inns.pos <= 7]
mt = it.groupby('mid').agg(R=('runs', 'sum'), O=('out', 'sum'))
pm = inns.groupby(['batter', 'mid']).agg(r=('runs', 'sum'), o=('out', 'sum'), top=('pos', 'min')).reset_index()
pm = pm.join(mt, on='mid')
pm['oR'] = pm.R - np.where(pm.top <= 7, pm.r, 0)
pm['oO'] = pm.O - np.where(pm.top <= 7, pm.o, 0)
mf = pm.groupby('batter').agg(r=('r', 'sum'), o=('o', 'sum'), oR=('oR', 'sum'), oO=('oO', 'sum'))
gb['match_avg'] = (mf.oR / mf.oO).reindex(gb.index)
gb['match_factor'] = ((mf.r / mf.o) / (mf.oR / mf.oO)).reindex(gb.index)
# Bowlers: every other bowler in those matches (both sides).
bm = A2.groupby(['bowler', 'mid']).agg(c=('conceded', 'sum')).join(F.groupby(['bowler', 'mid']).agg(w=('bw_wkt', 'sum'))).fillna(0).reset_index()
tot = bm.groupby('mid').agg(C=('c', 'sum'), W=('w', 'sum'))
bm = bm.join(tot, on='mid')
bm['oC'] = bm.C - bm.c; bm['oW'] = bm.W - bm.w
bmf = bm.groupby('bowler').agg(c=('c', 'sum'), w=('w', 'sum'), oC=('oC', 'sum'), oW=('oW', 'sum'))
gw['match_avg'] = (bmf.oC / bmf.oW).reindex(gw.index)
gw['match_factor'] = ((bmf.oC / bmf.oW) / (bmf.c / bmf.w)).reindex(gw.index)

# ---- bowler by year ----
qual_w = set(gw.index)
wy = F[F.bowler.isin(qual_w)].groupby(['bowler', 'year']).agg(balls=('faced', 'sum'), wkts=('bw_wkt', 'sum'), xw=('xw', 'sum'))
wy = wy.join(A2[A2.bowler.isin(qual_w)].groupby(['bowler', 'year']).agg(conc=('conceded', 'sum'), xc=('xc', 'sum'))).reset_index()
wy = wy[wy.balls >= 600]
wy['xavg'] = wy.xc / wy.xw
wy['bowl_plus'] = 100 * wy.xavg / ((wy.conc + 3 * wy.xavg) / (wy.wkts + 3))

code = open(__file__).read()
meta = [dict(label='xmodel.py', value=code, type='code', lang='python'),
        dict(label='Input', value='Cricsheet ball-by-ball men\'s Tests, %d matches, %s to %s' % (F.mid.nunique(), b.date.min(), b.date.max())),
        dict(label='Shrinkage priors', value='outs %d, runs %d' % (K_OUT, K_RUN))]

def r2(x):
    return None if pd.isna(x) else round(float(x), 2)

bat_rows = [dict(player=i, team=r.team, span='%d–%d' % (r.first, r.last), tests=int(r.tests), balls=int(r.balls), runs=int(r.runs), outs=int(r.outs),
                 avg=r2(r.avg), xavg=r2(r.xavg), bat_plus=round(r.bat_plus, 1), survival_plus=round(r.survival_plus, 1),
                 scoring_plus=round(r.scoring_plus, 1), runs_above_avg=int(round(r.runs_above_avg)),
                 pitch_toughness=round(r.pitch_toughness, 1), attack_toughness=round(r.attack_toughness, 1),
                 balls_per_dismissal=round(r.balls_per_dismissal, 1), sr=round(r.sr, 1), dot_pct=round(r.dot_pct, 1),
                 boundary_pct=round(r.boundary_pct, 1), match_avg=r2(r.match_avg), match_factor=r2(r.match_factor)) for i, r in gb.iterrows()]
bowl_rows = [dict(player=i, team=r.team, span='%d–%d' % (r.first, r.last), tests=int(r.tests), balls=int(r.balls), wkts=int(r.wkts),
                  xwkts=round(r.xw, 1), wkts_above_exp=round(r.wkts_above_exp, 1), avg=r2(r.avg), xavg=r2(r.xavg),
                  bowl_plus=round(r.bowl_plus, 1), wkts_plus=round(r.wkts_plus, 1), econ_plus=round(r.econ_plus, 1),
                  sr=round(r.sr, 1), econ=r2(r.econ), top7_wkt_pct=round(r.top7_wkt_pct, 1), match_avg=r2(r.match_avg), match_factor=r2(r.match_factor)) for i, r in gw.iterrows()]
year_rows = [dict(player=r.batter, year=int(r.year), balls=int(r.balls), runs=int(r.runs), outs=int(r.outs), bat_plus=round(r.bat_plus, 1)) for r in gy.itertuples()]
bowl_year_rows = [dict(player=r.bowler, year=int(r.year), balls=int(r.balls), wkts=int(r.wkts), runs=int(r.conc), bowl_plus=round(r.bowl_plus, 1)) for r in wy.itertuples()]
phase_rows = [dict(innings=int(r.innc), ball_age=r.age, avg=r2(r.avg), balls_per_out=round(r.balls_per_out, 1), balls=int(r.balls)) for r in ph.itertuples()]
for name, rows in [('x_batting', bat_rows), ('x_bowling', bowl_rows), ('x_batting_years', year_rows), ('x_bowling_years', bowl_year_rows), ('x_phases', phase_rows)]:
    json.dump(dict(rows=rows, meta=meta), open(w + '/' + name + '.json', 'w'))
pd.set_option('display.width', 250)
print(gb[['team', 'tests', 'balls', 'avg', 'xavg', 'bat_plus', 'survival_plus', 'scoring_plus', 'pitch_toughness', 'attack_toughness']].head(25).round(1).to_string())
print(gb[['avg', 'xavg', 'bat_plus']].tail(5).round(1).to_string())
print(len(gb))
print(gb.sort_values('match_factor', ascending=False)[['match_avg', 'match_factor', 'bat_plus']].head(12).round(2).to_string())
print(gw[['team', 'tests', 'wkts', 'xw', 'avg', 'xavg', 'bowl_plus', 'wkts_plus', 'econ_plus']].head(25).round(1).to_string())
print(len(gw))
print(gw.sort_values('match_factor', ascending=False)[['match_avg', 'match_factor', 'bowl_plus']].head(12).round(2).to_string())
print(ph.round(1).to_string())
