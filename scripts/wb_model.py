"""Runs Added for white-ball cricket (IPL, men's T20Is between full members, men's ODIs between full members).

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
"""
import pandas as pd, numpy as np, json, sys
w = sys.argv[1]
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

# credit non-striker run-out penalties to the non-striker
ns = b[b.v_ns != 0][['fmt', 'non_striker', 'mid', 'year', 'phase', 'v_ns']].rename(columns={'non_striker': 'batter', 'v_ns': 'v'})
st = b[['fmt', 'batter', 'mid', 'year', 'phase', 'v_striker', 'r_bat', 'faced', 'bat_team']].rename(columns={'v_striker': 'v'})
outs = pd.concat([b[b.w1 == 1][['fmt', 'out1', 'mid', 'inn']].rename(columns={'out1': 'batter'}),
                  b[b.w2 == 1][['fmt', 'out2', 'mid', 'inn']].rename(columns={'out2': 'batter'})])
team_of = pd.concat([b[['batter', 'bat_team', 'fmt']].rename(columns={'batter': 'p', 'bat_team': 't'}),
                     b[['bowler', 'bowl_team', 'fmt']].rename(columns={'bowler': 'p', 'bowl_team': 't'})])
QB = {'IPL': 500, 'T20I': 500, 'ODI': 1500}
QW = {'IPL': 480, 'T20I': 480, 'ODI': 1200}

bat_rows, bowl_rows, year_rows, wyear_rows = [], [], [], []
for fmt in ['IPL', 'T20I', 'ODI']:
    s = st[st.fmt == fmt]; n_ = ns[ns.fmt == fmt]
    agg = s.groupby('batter').agg(runs=('r_bat', 'sum'), balls=('faced', 'sum'), v=('v', 'sum'), inns=('mid', 'nunique'),
                                 first=('year', 'min'), last=('year', 'max'))
    agg['v'] += n_.groupby('batter').v.sum().reindex(agg.index).fillna(0)
    agg['outs'] = outs[outs.fmt == fmt].groupby('batter').size().reindex(agg.index).fillna(0)
    ph = s.groupby(['batter', 'phase']).agg(v=('v', 'sum'), balls=('faced', 'sum')).unstack('phase')
    # match factor: own SR / everyone else's SR in same matches; same for average
    pm = s.groupby(['batter', 'mid']).agg(r=('r_bat', 'sum'), f=('faced', 'sum')).reset_index()
    mo = outs[outs.fmt == fmt].groupby(['batter', 'mid']).size().rename('o').reset_index()
    pm = pm.merge(mo, on=['batter', 'mid'], how='left').fillna({'o': 0})
    mt_ = pm.groupby('mid').agg(R=('r', 'sum'), Fb=('f', 'sum'), O=('o', 'sum'))
    pm = pm.join(mt_, on='mid')
    mf = pm.assign(oR=pm.R - pm.r, oF=pm.Fb - pm.f, oO=pm.O - pm.o).groupby('batter').agg(oR=('oR', 'sum'), oF=('oF', 'sum'), oO=('oO', 'sum'))
    agg = agg.join(mf)
    q = agg[agg.balls >= QB[fmt]].copy()
    q['sr'] = 100 * q.runs / q.balls
    q['avg'] = q.runs / q.outs.replace(0, np.nan)
    q['ra100'] = 100 * q.v / q.balls
    q['mf_sr'] = q.sr / (100 * q.oR / q.oF)
    q['mf_avg'] = q.avg / (q.oR / q.oO)
    teams = team_of[team_of.fmt == fmt].groupby('p').t.agg(lambda x: x.value_counts().index[0] if fmt == 'IPL' else '/'.join(sorted(x.unique())))
    for p, r in q.sort_values('v', ascending=False).iterrows():
        def phv(k):
            bb = ph.loc[p, ('balls', k)] if ('balls', k) in ph.columns else np.nan
            return None if pd.isna(bb) or bb < 60 else round(100 * ph.loc[p, ('v', k)] / bb, 1)
        bat_rows.append(dict(fmt=fmt, player=p, team=teams.get(p, ''), span=f'{int(r["first"])}–{int(r["last"])}', inns=int(r.inns), runs=int(r.runs),
                             balls=int(r.balls), sr=round(r.sr, 1), avg=None if pd.isna(r.avg) else round(r.avg, 1),
                             ra=round(r.v, 1), ra100=round(r.ra100, 2), ra_pp=phv('pp'), ra_mid=phv('mid'), ra_death=phv('death'),
                             mf_sr=round(r.mf_sr, 2), mf_avg=None if pd.isna(r.mf_avg) else round(r.mf_avg, 2)))
    yy = s[s.batter.isin(q.index)].groupby(['batter', 'year']).agg(v=('v', 'sum'), balls=('faced', 'sum'), runs=('r_bat', 'sum'))
    yy = yy[yy.balls >= (120 if fmt != 'ODI' else 300)].reset_index()
    year_rows += [dict(fmt=fmt, player=r.batter, year=int(r.year), ra100=round(100 * r.v / r.balls, 2), runs=int(r.runs), balls=int(r.balls)) for r in yy.itertuples()]

    # bowlers
    d = b[b.fmt == fmt]
    ag = d.groupby('bowler').agg(balls=('legal', 'sum'), conc=('conc', 'sum'), wkts=('bw', 'sum'), v=('v_bowl', 'sum'),
                                 first=('year', 'min'), last=('year', 'max'), matches=('mid', 'nunique'))
    phw = d.groupby(['bowler', 'phase']).agg(v=('v_bowl', 'sum'), balls=('legal', 'sum')).unstack('phase')
    pmw = d.groupby(['bowler', 'mid']).agg(c=('conc', 'sum'), lb=('legal', 'sum'), wk=('bw', 'sum')).reset_index()
    mtw = pmw.groupby('mid').agg(C=('c', 'sum'), LB=('lb', 'sum'), WK=('wk', 'sum'))
    pmw = pmw.join(mtw, on='mid')
    mfw = pmw.assign(oC=pmw.C - pmw.c, oB=pmw.LB - pmw.lb, oW=pmw.WK - pmw.wk).groupby('bowler').agg(oC=('oC', 'sum'), oB=('oB', 'sum'), oW=('oW', 'sum'))
    ag = ag.join(mfw)
    qw = ag[ag.balls >= QW[fmt]].copy()
    qw['econ'] = 6 * qw.conc / qw.balls
    qw['avg'] = qw.conc / qw.wkts.replace(0, np.nan)
    qw['rs100'] = 100 * qw.v / qw.balls
    qw['mf_econ'] = (6 * qw.oC / qw.oB) / qw.econ
    qw['mf_avg'] = (qw.oC / qw.oW) / qw.avg
    for p, r in qw.sort_values('v', ascending=False).iterrows():
        def phw_(k):
            bb = phw.loc[p, ('balls', k)] if ('balls', k) in phw.columns else np.nan
            return None if pd.isna(bb) or bb < 60 else round(100 * phw.loc[p, ('v', k)] / bb, 1)
        bowl_rows.append(dict(fmt=fmt, player=p, team=teams.get(p, ''), span=f'{int(r["first"])}–{int(r["last"])}', matches=int(r.matches),
                              balls=int(r.balls), wkts=int(r.wkts), econ=round(r.econ, 2), avg=None if pd.isna(r.avg) else round(r.avg, 1),
                              rs=round(r.v, 1), rs100=round(r.rs100, 2), rs_pp=phw_('pp'), rs_mid=phw_('mid'), rs_death=phw_('death'),
                              mf_econ=round(r.mf_econ, 2), mf_avg=None if pd.isna(r.mf_avg) else round(r.mf_avg, 2)))
    wy = d[d.bowler.isin(qw.index)].groupby(['bowler', 'year']).agg(v=('v_bowl', 'sum'), balls=('legal', 'sum'), wkts=('bw', 'sum'), conc=('conc', 'sum'))
    wy = wy[wy.balls >= (120 if fmt != 'ODI' else 300)].reset_index()
    wyear_rows += [dict(fmt=fmt, player=r.bowler, year=int(r.year), rs100=round(100 * r.v / r.balls, 2), wkts=int(r.wkts), balls=int(r.balls)) for r in wy.itertuples()]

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

code = open(__file__).read()
meta = [dict(label='wb_model.py', value=code, type='code', lang='python'),
        dict(label='Input', value='Cricsheet ball-by-ball: IPL 2008–2026, men\'s T20Is and ODIs between ICC full members, to Dec 2026'),
        dict(label='Qualification', value='Batters: 500+ balls (T20), 1,500+ (ODI). Bowlers: 480+ balls (T20), 1,200+ (ODI)')]
def clean(rows):
    return [{k: (None if isinstance(v, float) and not np.isfinite(v) else v) for k, v in r.items()} for r in rows]
bat_rows, bowl_rows = clean(bat_rows), clean(bowl_rows)
for name, rows in [('wb_batting', bat_rows), ('wb_bowling', bowl_rows), ('wb_bat_years', year_rows), ('wb_bowl_years', wyear_rows),
                   ('wb_exp_table', et_rows), ('wb_levels', lv_rows)]:
    s_ = json.dumps(dict(rows=rows, meta=meta))
    json.dumps(rows, allow_nan=False)  # fails loudly on any non-finite number
    open(w + '/' + name + '.json', 'w').write(s_)
# sanity: league-wide average value per ball should be ~0
for fmt in ['IPL', 'T20I', 'ODI']:
    d = b[b.fmt == fmt]
    print(fmt, 'mean bat value/100 balls', round(100 * (d.v_striker.sum() + d.v_ns.sum()) / d.faced.sum(), 2),
          'bowl', round(100 * d.v_bowl.sum() / d.legal.sum(), 2), '| E(full,0)=', round(E[fmt][-1, 0], 1))
bt = pd.DataFrame(bat_rows); bw = pd.DataFrame(bowl_rows)
pd.set_option('display.width', 250)
for fmt in ['IPL', 'T20I', 'ODI']:
    print('\n==', fmt, 'batters', (bt.fmt == fmt).sum(), 'bowlers', (bw.fmt == fmt).sum())
    print(bt[bt.fmt == fmt].head(12)[['player', 'team', 'span', 'runs', 'balls', 'sr', 'avg', 'ra', 'ra100', 'ra_pp', 'ra_mid', 'ra_death', 'mf_sr', 'mf_avg']].to_string())
    print(bw[bw.fmt == fmt].head(10)[['player', 'team', 'balls', 'wkts', 'econ', 'avg', 'rs', 'rs100', 'rs_pp', 'rs_mid', 'rs_death', 'mf_econ']].to_string())
