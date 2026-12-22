"""Cross-league T20 "True Talent" joint ridge: IPL + 10 other men's 20-over leagues, and the T20 Leagues page's data.

Run: python scripts/t20_global_ridge.py --raw-dir raw [--cache-dir DIR] [--inventory | --export]
Reads raw/ipl_json.zip and raw/leagues/<code>_male_json.zip (Cricsheet). Without --export it only prints the audit.
--export (skips the transfer test) writes data/leagues/, and stops rather than write a NaN:
  t20_global.json   the league ladder and Model B ratings of every batter and bowler with >= 300 balls
  lg_<CODE>.json    per new league: Runs Added leaderboards with phase splits, and its 25 best single matches.
                    Runs Added here is wb_model.py's: the league's own run expectancy, each match scaled to its scoring
                    (leave-one-out, 150-run prior), centred so 0 = that league's average in each phase. It is not
                    adjusted for opponents and is not comparable between leagues. Checked on the IPL against wb_ml_IPL.json.

Everything is wb_ridge_model.py (ball values, one pooled run-expectancy grid, roles, venue, season walk, home, game state,
pace/spin terms, empirical-Bayes x held-out penalties, side terms, exact Gaussian posterior) plus:
  league         fixed effect on runs per ball, IPL = 0: the scoring ENVIRONMENT of the league for given players.
                 It is not strength: weaker batters against weaker bowlers cancel in the scoring rate.
  Model A        literal specification: league effect only, every player shrunk to one worldwide role mean.
  Model B        also a talent mean per league for batters and for bowlers (IPL = 0). A player's prior is the average of
                 his leagues' means, weighted by his balls there. League strength is identified only by players who
                 appear in several leagues; under A's single prior mean those gaps are shrunk with the players.
                 And a league x season deviation (random), because leagues do not share one scoring trend.
League strength = ball-weighted mean True Talent of the players on the field there, relative to the IPL.
The transfer test hides IPL balls of players who also play elsewhere and predicts them from the other leagues.
Limitations: talent is constant over a career (no ageing), and players who change league are not a random sample.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy import sparse
from scipy.linalg import cholesky

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wb_ridge_model as wb  # noqa: E402
from bowler_styles import load_styles  # noqa: E402

LEAGUES = {   # label -> archive under --raw-dir; the first is the anchor
    'IPL': 'ipl_json.zip', 'BBL': 'leagues/bbl_male_json.zip', 'PSL': 'leagues/psl_male_json.zip',
    'CPL': 'leagues/cpl_male_json.zip', 'SA20': 'leagues/sat_male_json.zip', 'ILT20': 'leagues/ilt_male_json.zip',
    'MLC': 'leagues/mlc_male_json.zip', 'Blast': 'leagues/ntb_male_json.zip', 'BPL': 'leagues/bpl_male_json.zip',
    'LPL': 'leagues/lpl_male_json.zip', 'SMAT': 'leagues/sma_male_json.zip',
}
NAMES = list(LEAGUES)
TEAM_SPELLING = {'Himachal': 'Himachal Pradesh', 'Keralam': 'Kerala', 'Sharjah Warriors': 'Sharjah Warriorz'}   # one side, two spellings
GROUPS = wb.RANDOM_GROUPS + ('league_season',)
MODEL_A = {'bat_pool': wb.OFF, 'bowl_pool': wb.OFF, 'league_season': wb.OFF}
Z90 = wb.Z90
SAME_GROUND = {'Etihad Stadium': 'Marvel Stadium', 'Sydney Showground Stadium': 'ENGIE Stadium',
               'Heritage Bank Stadium': 'Metricon Stadium', 'GMHBA Stadium': 'Geelong Cricket Ground',
               'Beausejour Stadium': 'Darren Sammy National Cricket Stadium',
               'Vidarbha Cricket Association Ground': 'VCA Ground (Civil Lines)'}


# ----------------------------------------------------------------------------- reading

def read_league(path, cache_dir):
    """One league through wb_ridge_model's reader ('IPL' = no eligibility filter), keeping the full venue string."""
    wb.norm_venue = lambda v: v or 'Unknown'   # normalised in venue_keys(), where all leagues are visible
    return wb.load_balls(path, 'IPL', cache_dir)


def venue_keys(matches):
    """wb.norm_venue plus the town for grounds whose short name exists in several towns (County Ground, ...)."""
    short, town = [], []
    for m in matches:
        name = ' '.join(m['venue'].split(',')[0].replace('.', ' ').split())
        short.append(wb.VENUE_ALIASES.get(name, name))
        parts = [p.strip() for p in m['venue'].split(',')]
        town.append(parts[-1] if len(parts) > 1 else m['city'])
    generic = {'County Ground', 'National Stadium', 'National Cricket Stadium', 'Sports Ground', 'Cricket Ground',
               'The County Ground', 'Riverside Ground'}
    return [f'{s}, {t}' if s in generic and t else SAME_GROUND.get(s, s) for s, t in zip(short, town)]


def infer_home(matches, sides):
    """Home side for leagues without a home-city table: a ground is a team's home in a season when the team plays at
    least 30% of its matches there and features in at least 60% of the matches staged there. Hub leagues stay neutral."""
    team_n, ground_n, both = Counter(), Counter(), Counter()
    for m, ts in zip(matches, sides):
        season = (m['league'], m['season'])
        ground_n[season, m['venue']] += 1
        for t in ts:
            team_n[season, t] += 1
            both[season, t, m['venue']] += 1
    for m, ts in zip(matches, sides):
        if m['league'] == 0 or len(ts) != 2:
            continue
        s, v = (m['league'], m['season']), m['venue']
        at_home = [both[s, t, v] >= .3 * team_n[s, t] and both[s, t, v] >= .6 * ground_n[s, v] and ground_n[s, v] >= 2
                   for t in ts]
        side = int(at_home[0]) - int(at_home[1])
        m['home'] = [side, -side]


def innings_teams(path):
    """(first-innings side, second-innings side) and Cricsheet season per match."""
    out = {}
    for stem, d in wb.read_matches(path):
        first = d['innings'][0]['team'] if d.get('innings') else d['info']['teams'][0]
        t = d['info']['teams']
        out[stem] = ([first, t[1] if first == t[0] else t[0]], str(d['info'].get('season')))
    return out


def parse_one(job):
    path, cache_dir = job
    return read_league(path, cache_dir), innings_teams(path)


def load_all(raw_dir, cache_dir, workers):
    jobs = [(raw_dir / p, cache_dir) for p in LEAGUES.values()]
    with ProcessPoolExecutor(workers) as pool:
        parts = list(pool.map(parse_one, jobs))
    code, ids, names = {}, [], []
    positions, appearances = defaultdict(list), Counter()
    cols = {c: [] for c in wb.INT_COLS}
    matches, sides, alias = [], [], defaultdict(Counter)
    for lg, (B, info) in enumerate(parts):
        remap = np.empty(len(B.ids) + 1, np.int32)
        remap[-1] = -1
        balls = np.bincount(B['bat'], minlength=len(B.ids)) + np.bincount(B['bowl'], minlength=len(B.ids))
        for k, ident in enumerate(B.ids):
            if ident not in code:
                code[ident] = len(ids)
                ids.append(ident)
            g = remap[k] = code[ident]
            alias[g][B.names[k]] += int(balls[k]) + 1
            if k in B.positions:
                positions[g] += B.positions[k]
            appearances[g] += B.appearances.get(k, 0)
        for c in wb.INT_COLS:
            v = B[c]
            cols[c].append(remap[v] if c in ('bat', 'ns', 'bowl', 'o1', 'o2') else v + len(matches) if c == 'match' else v)
        for m in B.matches:
            teams, season = info[m['id']]
            sides.append(teams)
            matches.append(dict(m, league=lg, season=season, sides=[TEAM_SPELLING.get(t, t) for t in teams]))
        parts[lg] = None
    for m, v in zip(matches, venue_keys(matches)):
        m['raw_venue'], m['venue'] = m['venue'], v
    infer_home(matches, sides)
    names = [alias[g].most_common(1)[0][0] for g in range(len(ids))]
    return wb.Balls('T20', {c: np.concatenate(v) for c, v in cols.items()}, names,
                    [sorted(alias[g]) for g in range(len(ids))], ids, matches, dict(positions), dict(appearances), {})


# ----------------------------------------------------------------------------- inventory

def inventory(B, lg_ball):
    styles = load_styles()
    listed = np.array([i in styles for i in B.ids])
    known = np.array([styles.get(i, 'Unknown') in wb.STYLE_CODE for i in B.ids])
    legal = B['legal'] == 1
    print('\n1. INVENTORY (men, 20-over, super overs excluded)')
    print(f'  {"League":7} {"Matches":>7} {"Years":>10} {"Legal balls":>12} {"In styles":>10} {"Pace/spin":>10} {"Batters":>8} {"Bowlers":>8} {"Home/away":>10}')
    for g in list(range(len(NAMES))) + [None]:
        s = legal if g is None else legal & (lg_ball == g)
        ms = [m for m in B.matches if g is None or m['league'] == g]
        home = np.mean([m['home'][0] != 0 for m in ms])
        bw = B['bowl'][s]
        print(f'  {"ALL" if g is None else NAMES[g]:7} {len(ms):7,d} {min(m["year"] for m in ms)}-{max(m["year"] for m in ms)} '
              f'{s.sum():12,d} {listed[bw].mean():10.1%} {known[bw].mean():10.1%} '
              f'{len(np.unique(B["bat"][s])):8,d} {len(np.unique(bw)):8,d} {home:10.0%}')


# ----------------------------------------------------------------------------- model

_gram = {}


def fit_pcg(design, n, s1, s2, family, pen, phi=1., warm=None, gtol=1e-7, maxiter=5000):
    """Same penalised Gaussian mode as ridge_model.fit_glm, from the normal equations by preconditioned conjugate
    gradients (H = X'NX / phi + penalty). X'NX is cached per weight vector, which makes the tuning grid fast."""
    key = (id(design), float(n.sum()), float(n @ np.arange(len(n))))
    if key not in _gram:
        _gram.clear()
        G = wb.theta_hessian(design, n, 1., np.zeros(design.X.shape[1])).tocsr()
        _gram[key] = (G, G.diagonal())
    G, d = _gram[key]
    g = design.X.T @ s1
    era = design.era
    g[era] = np.cumsum(g[era][::-1])[::-1]
    b = np.r_[s1.sum(), g] / phi
    p0 = np.r_[0., pen]
    M = 1 / np.maximum(d / phi + p0, 1e-12)
    x = warm.theta.copy() if warm is not None else np.zeros(len(b))
    r = b - (G @ x) / phi - p0 * x
    z = M * r
    q, rz = z.copy(), r @ z
    stop = 1e-9 * np.sqrt(b @ (M * b))
    it = 0
    while np.sqrt(rz) > stop and it < maxiter:
        Hq = (G @ q) / phi + p0 * q
        a = rz / (q @ Hq)
        x += a * q
        r -= a * Hq
        z = M * r
        rz, old = r @ z, rz
        q = z + (rz / old) * q
        it += 1
    if np.sqrt(rz) > stop:
        print(f'  WARNING: conjugate gradients stopped after {it} iterations', flush=True)
    return wb.Fit('gaussian', x, phi, it, float(np.abs(r * np.sqrt(M)).max()))


wb.fit_glm = fit_pcg   # wb.eb_tune resolves it at call time


def shares(player, league, n, P):
    """Players x leagues: share of each player's balls."""
    S = np.bincount(player * len(NAMES) + league, weights=n, minlength=P * len(NAMES)).reshape(P, -1)
    return S / np.maximum(S.sum(1, keepdims=True), 1e-12), S


def global_design(G, C, n_share):
    """wb_ridge_model's design plus league, league talent means and league x season. n_share: balls defining shares."""
    d = wb.make_design(G, C['venue'], C['year'], C['home'], C['tail'], C['part'], C['style'], C['vnames'])
    lg = C['league'][G.match]
    rows, L = len(G.n), len(NAMES)
    ls_lab, ls_idx = np.unique(lg * 10000 + C['year'][G.match], return_inverse=True)
    r = np.arange(rows)
    extra = [('league', sparse.csr_matrix((np.ones(rows), (r, lg)), (rows, L))[:, 1:], NAMES[1:], 'fixed'),
             ('league_season', sparse.csr_matrix((np.ones(rows), (r, ls_idx)), (rows, len(ls_lab))), list(ls_lab), 'league_season')]
    pool = {}
    for role, who in (('bat', G.bat), ('bowl', G.bowl)):
        pool[role] = shares(who, lg, n_share, C['P'])[0]
        extra.append((role + '_pool', sparse.csr_matrix(pool[role][who][:, 1:]), NAMES[1:], role + '_pool'))
    off, prior = d.X.shape[1], [d.prior]
    for name, M, labels, pri in extra:
        d.blocks[name] = slice(off, off + M.shape[1])
        d.levels[name] = labels
        prior.append(np.full(M.shape[1], pri, dtype=object))
        off += M.shape[1]
    d.X = sparse.hstack([d.X] + [M for _, M, _, _ in extra], format='csr')
    d.X2 = d.X.multiply(d.X).tocsr()
    d.prior = np.concatenate([np.asarray(p, dtype=object) for p in prior])
    d.pool = pool
    return d


def tune(d, n, s1, s2, test, over, label, iters=25):
    """Empirical-Bayes penalties on development matches, then wb_ridge_model's two multipliers on held-out ones."""
    dev = (~test).astype(float)
    base = {g: v for g, v in over.items()}
    # penalties switched off for this model are held at OFF inside the EB loop
    pv = wb.penalty_vector
    wb.penalty_vector = lambda des, lam, o=None: pv(des, lam, {**base, **(o or {})})
    try:
        lam, phi = wb.eb_tune(d, n * dev, s1 * dev, s2 * dev, iters, label,
                              tuple(g for g in GROUPS if g not in over))
    finally:
        wb.penalty_vector = pv
    best, warm = None, None
    const = wb.residual_var(n[test], s1[test], s2[test], np.full(test.sum(), (s1 * dev).sum() / (n * dev).sum()))
    for pm in wb.PM:
        for cm in wb.CM:
            tr = {g: v * (pm if g in wb.PLAYER_GROUPS else cm) for g, v in lam.items()}
            tr.update(over)
            warm = fit_pcg(d, n * dev, s1 * dev, s2 * dev, 'gaussian', wb.penalty_vector(d, tr), phi, warm=warm)
            e = wb.mse(warm, d, n, s1, s2, test)
            if best is None or e < best[0]:
                best = (e, pm, cm, tr)
    e, pm, cm, lam = best
    print(f'  {label}: held-out MSE {e:.6f} (constant {const:.6f}, skill {100 * (1 - e / const):.3f}%); '
          f'CV multipliers players x{pm}, conditions x{cm}')
    print('    prior SD, runs/100: ' + ', '.join(f'{g} {100 * v ** -.5:.2f}' for g, v in lam.items() if v < wb.COLLAPSED), flush=True)
    return lam, phi


def talent_contrasts(d, n, role):
    """wb.rating_contrasts plus the player's league-mix prior mean. Returns D (params x levels), balls per level."""
    D, _, balls = wb.rating_contrasts(d, n, role)
    codes = d.bat_codes if role == 'bat' else d.bowl_codes
    sl = d.blocks[role + '_pool']
    P = sparse.coo_matrix(d.pool[role][codes][:, 1:].T)
    D = D + sparse.csc_matrix((P.data, (P.row + 1 + sl.start, P.col)), shape=D.shape)
    return D.tocsc(), balls


def schur_cholesky(d, n, phi, pen):
    """wb.schur_cholesky with one Fortran-ordered matrix factored in place (about half the memory)."""
    H = wb.theta_hessian(d, n, phi, pen)
    groups = wb.match_param_groups(d)
    is_m = np.zeros(H.shape[0], bool)
    is_m[np.concatenate(groups)] = True
    keep = np.flatnonzero(~is_m)
    pos = np.full(H.shape[0], -1)
    pos[keep] = np.arange(len(keep))
    S = H[keep][:, keep].toarray(order='F')
    for cols in groups:
        K = H[:, cols].tocoo()
        rows, inv = np.unique(K.row, return_inverse=True)
        D = np.zeros((len(rows), len(cols)))
        D[inv, K.col] = K.data
        m = is_m[rows]
        order = np.searchsorted(rows[m], cols)
        A, idx = D[~m], pos[rows[~m]]
        S[np.ix_(idx, idx)] -= A @ np.linalg.solve(D[m][order], A.T)
    return cholesky(S, lower=True, overwrite_a=True, check_finite=False), keep


def side_terms(B, V):
    """Run-out cost per batter and wides + no-balls per bowler, as in wb.run_format. Returns post, var (runs/ball)."""
    P, c = len(B.names), V['contest']
    N = float(c.sum())
    out = {}
    has = V['ro_player'] >= 0
    tot = np.bincount(V['ro_player'][has], weights=V['ro_cost'][has], minlength=P)
    balls = np.bincount(B['bat'][c], minlength=P).astype(float)
    out['bat'] = wb.eb_rate(tot, balls, float(np.sum(V['ro_cost'] ** 2)), N)[:2]
    tot = np.bincount(B['bowl'], weights=V['pen_ex'], minlength=P)
    balls = np.bincount(B['bowl'][c], minlength=P).astype(float)
    out['bowl'] = wb.eb_rate(tot, balls, float(np.sum(V['pen_ex'] ** 2)), N)[:2]
    return out


def solve_model(d, n, s1, s2, lam, phi, side, G, lg, min_balls, with_sd=True):
    """Ratings (runs/100, 0 = ball-weighted average of the 11 leagues), CIs, and league mean talent vs the IPL."""
    pen = wb.penalty_vector(d, lam)
    fit = fit_pcg(d, n, s1, s2, 'gaussian', pen, phi)
    phi = wb.residual_var(n, s1, s2, fit.eta(d))
    chol = keep = None
    if with_sd:
        chol, keep = schur_cholesky(d, n, phi, pen)
    out = dict(fit=fit, phi=phi, coef=fit.coef(d.era))
    gaps = {}
    for role, sign in (('bat', 1.), ('bowl', -1.)):
        D, balls = talent_contrasts(d, n, role)
        codes = d.bat_codes if role == 'bat' else d.bowl_codes
        post, var = side[role]
        val = sign * (D.T @ fit.theta + post[codes])
        w = balls / balls.sum()
        sd = np.full(len(codes), np.nan)
        lev = np.searchsorted(codes, G.bat if role == 'bat' else G.bowl)
        W = np.bincount(lev * len(NAMES) + lg, weights=n, minlength=len(codes) * len(NAMES)).reshape(-1, len(NAMES))
        Wn = W / W.sum(0)
        gap = Wn - Wn[:, :1]                    # league mean minus IPL mean, players x leagues
        gsd = np.full(len(NAMES), np.nan)
        if with_sd:
            q = np.flatnonzero(balls >= min_balls)
            ubar = D @ w
            for part in np.array_split(q, max(len(q) // 400, 1)):
                sd[part] = wb.contrast_sd(chol, keep, D[:, part], ubar)
            sd = np.sqrt(sd ** 2 + var[codes])
            gaps[role] = D @ gap
            gsd = wb.contrast_sd(chol, keep, sparse.csc_matrix(gaps[role]), np.zeros(D.shape[0]))
        out[role] = dict(codes=codes, balls=balls, by_league=W, true=100 * (val - w @ val), sd=100 * sd,
                         level=100 * (val @ gap), level_sd=100 * gsd, row=lev)
    if with_sd:   # strength = mean of batting and bowling (runs saved); conditions = what is left of the league's scoring
        sd = lambda M: 100 * wb.contrast_sd(chol, keep, sparse.csc_matrix(M), np.zeros(M.shape[0]))
        out['strength_sd'] = sd((gaps['bat'] - gaps['bowl']) / 2)
        out['conditions_sd'] = sd(gaps['bat'] + gaps['bowl'])
    return out


# ----------------------------------------------------------------------------- transfer test

def transfer_test(G, C, lams, rng, folds=3, min_balls=120, known_mix=False):
    """Hide all IPL balls of a third of the players who also play elsewhere, predict them, and compare models.

    bias = observed minus predicted value (runs/100, from the hidden player's side: + = he did better than predicted)."""
    lg = C['league'][G.match]
    n, s1, s2 = G.n, G.s1, G.s2
    ipl = lg == 0
    fold = {}
    for role, who in (('bat', G.bat), ('bowl', G.bowl)):
        a = np.bincount(who, weights=n * ipl, minlength=C['P'])
        b = np.bincount(who, weights=n * ~ipl, minlength=C['P'])
        bridge = np.flatnonzero((a >= min_balls) & (b >= min_balls))
        f = np.full(C['P'], -1)
        f[bridge] = rng.permutation(len(bridge)) % folds
        fold[role] = (who, f, b, len(bridge))
    acc = {m: [] for m in lams}
    for k in range(folds):
        hide = {r: ipl & (w_[0] >= 0) & (w_[1][w_[0]] == k) for r, w_ in fold.items()}
        train = (~(hide['bat'] | hide['bowl'])).astype(float)
        d = global_design(G, C, n if known_mix else n * train)
        for m, (lam, phi) in lams.items():
            f = fit_pcg(d, n * train, s1 * train, s2 * train, 'gaussian', wb.penalty_vector(d, lam), phi)
            eta = f.eta(d)
            for role, sign in (('bat', 1.), ('bowl', -1.)):
                h = hide[role] & ~hide['bowl' if role == 'bat' else 'bat']   # opponent not hidden too
                who = fold[role][0][h]
                acc[m].append((role, who, n[h], sign * (s1[h] - n[h] * eta[h]), s2[h] - 2 * eta[h] * s1[h] + n[h] * eta[h] ** 2))
        del d
    print(f'\n2c. TRANSFER TEST: IPL balls hidden for bridge players (>= {min_balls} balls on both sides: '
          f'{fold["bat"][3]} batters, {fold["bowl"][3]} bowlers), predicted from other leagues; {folds} folds; '
          + ('league mix known (that he reached the IPL), results hidden' if known_mix else 'league mix hidden too'))
    smat = NAMES.index('SMAT')
    for role in ('bat', 'bowl'):
        who_all = fold[role][0]
        by = shares(who_all, lg, n * ~ipl, C['P'])[0]
        for m in lams:
            parts = [x for x in acc[m] if x[0] == role]
            who, nn, res, sq = (np.concatenate([p[i] for p in parts]) for i in (1, 2, 3, 4))
            txt = []
            for lab, s in (('all', np.ones(len(who), bool)), ('SMAT-based', by[who, smat] > .5), ('others', by[who, smat] <= .5)):
                P = C['P']
                bn = np.bincount(who[s], weights=nn[s], minlength=P)
                br = np.bincount(who[s], weights=res[s], minlength=P)
                has = bn > 0
                bias = br.sum() / bn.sum()
                se = np.sqrt(np.sum((br[has] - bias * bn[has]) ** 2)) / bn.sum()
                txt.append(f'{lab} {100 * bias:+.2f} +/- {164.5 * se:.2f} (n={has.sum()})')
            print(f'  {role:4} {m}: MSE {sq.sum() / nn.sum():.6f}; bias ' + '; '.join(txt))


def direct_bridge(G, C, min_balls=60):
    """League strength without the ridge: each bridge player's margin over the league-season average (same innings,
    phase and wickets bucket), IPL margin minus margin elsewhere. If he stands out more elsewhere, the league's average
    batter (bowler) is that much weaker. Assumes his talent is the same in both. Returns {role: (gap, se, players)}."""
    lg = C['league'][G.match]
    cell = np.unique((lg * 10000 + C['year'][G.match]) * 18 + (G.inn - 1) * 9 + G.phase * 3 + G.wb, return_inverse=True)[1]
    mean = np.bincount(cell, weights=G.s1) / np.bincount(cell, weights=G.n)
    res = G.s1 - G.n * mean[cell]
    L, out = len(NAMES), {}
    for role, who, sign in (('bat', G.bat, 1.), ('bowl', G.bowl, -1.)):
        k = who * L + lg
        nn = np.bincount(k, weights=G.n, minlength=C['P'] * L).reshape(-1, L)
        m = sign * np.bincount(k, weights=res, minlength=C['P'] * L).reshape(-1, L) / np.maximum(nn, 1)
        gap, se, cnt = np.zeros(L), np.zeros(L), np.zeros(L, int)
        for g in range(1, L):
            s = (nn[:, 0] >= min_balls) & (nn[:, g] >= min_balls)
            x = 100 * (m[s, 0] - m[s, g])
            w = 1 / (237. ** 2 * (1 / nn[s, 0] + 1 / nn[s, g]) + 10. ** 2)   # ball noise + 10 runs/100 player-by-league noise
            gap[g] = w @ x / w.sum()
            se[g] = np.sqrt(np.sum((w * (x - gap[g])) ** 2)) / w.sum()
            cnt[g] = s.sum()
        out[role] = (gap, se, cnt)
    return out


# ----------------------------------------------------------------------------- report

def leagues_text(w):
    order = [i for i in np.argsort(-w) if w[i] >= 1]
    return ', '.join(f'{NAMES[i]} {int(w[i])}' for i in order[:6]) + (f' +{len(order) - 6}' if len(order) > 6 else '')


def table(title, T, B, idx, last, extra=None, head=''):
    print('\n' + title)
    print(f'  {"#":>2} {"Player":22} {"Balls":>6} {"True/100":>8} {"90% CI":>15} {"Floor":>6} {"IPL":>5} {"Last":>4}{head}  Leagues (balls)')
    for k, i in enumerate(idx, 1):
        lo, hi = T['true'][i] - Z90 * T['sd'][i], T['true'][i] + Z90 * T['sd'][i]
        ci = f'[{lo:+.1f}, {hi:+.1f}]'
        print(f'  {k:2} {B.names[T["codes"][i]][:22]:22} {int(T["balls"][i]):6,d} {T["true"][i]:+8.1f} {ci:>15} {lo:+6.1f} '
              f'{int(T["by_league"][i, 0]):5,d} {last[T["codes"][i]]:4d}{extra(i) if extra else ""}  {leagues_text(T["by_league"][i])}')


def run(B, args):
    t0 = time.perf_counter()
    rng = np.random.default_rng(2718)
    V = wb.ball_values(B)
    G = wb.contest_groups(B, V)
    tail, part, style = wb.player_roles(B, 'IPL')
    vnames = sorted({m['venue'] for m in B.matches})
    code = {v: i for i, v in enumerate(vnames)}
    C = dict(P=len(B.names), tail=tail, part=part, style=style, vnames=vnames,
             venue=np.array([code[m['venue']] for m in B.matches]), year=np.array([m['year'] for m in B.matches]),
             home=np.array([m['home'] for m in B.matches], float), league=np.array([m['league'] for m in B.matches]))
    n, s1, s2 = G.n, G.s1, G.s2
    lg = C['league'][G.match]
    d = global_design(G, C, n)
    print(f'\n2. MODEL: {int(n.sum()):,} contest balls in {len(n):,} groups; {d.X.shape[1]:,} parameters. '
          f'Pooled run expectancy, full innings: {V["grid"][-1, 0]:.1f}')
    test_m = np.zeros(len(B.matches), bool)
    test_m[rng.permutation(len(B.matches))[:int(round(.15 * len(B.matches)))]] = True
    test = test_m[G.match]
    lams = {}
    for label, over in (('A literal', MODEL_A), ('B league priors', {})):
        lams[label] = tune(d, n, s1, s2, test, over, label)
    print(f'  [{time.perf_counter() - t0:.0f}s]', flush=True)
    side = side_terms(B, V)
    res = {}
    for label, (lam, phi) in lams.items():
        res[label] = solve_model(d, n, s1, s2, lam, phi, side, G, lg, args.min_gem, with_sd=label.startswith('B') or args.sd_a)
    if args.check_solver:
        from ridge_model import fit_glm
        lam, phi = lams['B league priors']
        f = fit_glm(d, n, s1, s2, 'gaussian', wb.penalty_vector(d, lam), res['B league priors']['phi'],
                    warm=res['B league priors']['fit'])
        print(f'  Solver check: largest coefficient change against ridge_model.fit_glm '
              f'{100 * np.abs(f.theta - res["B league priors"]["fit"].theta).max():.4f} runs/100')
    print(f'  [{time.perf_counter() - t0:.0f}s]', flush=True)

    # ---- bridges and ladder
    R = res['B league priors']
    print('\n2b. BRIDGES: players with >= 120 balls both in the league and in the IPL / in any other of the 11')
    for role in ('bat', 'bowl'):
        W = R[role]['by_league']
        print(f'  {role:4} ' + '; '.join(
            f'{NAMES[g]} {((W[:, g] >= 120) & (W[:, 0] >= 120)).sum()}/{((W[:, g] >= 120) & (np.delete(W, g, 1).max(1) >= 120)).sum()}'
            for g in range(1, len(NAMES))))
    if not args.no_transfer:
        for known in (True, False):
            transfer_test(G, C, lams, np.random.default_rng(1), known_mix=known)
    direct = direct_bridge(G, C)
    print('\n2d. LEAGUE STRENGTH, ridge against the direct bridge estimate (no priors; runs/100 vs IPL, +/- 90%)')
    print(f'  {"League":7} {"Bat A":>7} {"Bat B":>7} {"Bat direct":>18}   {"Bowl A":>7} {"Bowl B":>7} {"Bowl direct":>18}')
    a_, b_ = res['A literal'], res['B league priors']
    for g in range(1, len(NAMES)):
        cells = [f'{a_[r]["level"][g]:+7.1f} {b_[r]["level"][g]:+7.1f} {direct[r][0][g]:+6.1f} +/-{Z90 * direct[r][1][g]:4.1f} n={direct[r][2][g]:<3}'
                 for r in ('bat', 'bowl')]
        print(f'  {NAMES[g]:7} ' + '   '.join(cells))
    lg_ball = C['league'][B['match']]
    runs = np.bincount(lg_ball, weights=B['r_bat'] + B['pen_ex'])
    legal = np.bincount(lg_ball, weights=B['legal'])
    rpo = 6 * runs / legal
    nl = np.bincount(lg, weights=n)
    for label in lams:
        R = res[label]
        level = R['bat']['level'], R['bowl']['level']
        raw = 100 * np.bincount(lg, weights=s1) / nl
        own = {r: np.asarray(d.X[:, d.blocks[r]] @ R['coef'][d.blocks[r]]) for r in
               ('bat', 'bat_role', 'bat_pool', 'bowl', 'bowl_role', 'bowl_pool')}
        bat = 100 * np.bincount(lg, weights=n * (own['bat'] + own['bat_role'] + own['bat_pool'])) / nl
        bowl = 100 * np.bincount(lg, weights=n * (own['bowl'] + own['bowl_role'] + own['bowl_pool'])) / nl
        env = raw - bat - bowl
        R['env'] = env - env[0]
        print(f'\n3.1 LEAGUE LADDER, model {label} (runs/100 balls vs IPL = 0; bowling + = better)')
        print(f'  {"League":7} {"Batters":>8} {"90% CI":>15} {"Bowlers":>8} {"90% CI":>15} {"Strength":>8} | {"RPO":>5} '
              f'{"Raw scoring":>11} = {"batters":>7} + {"bowlers":>7} + {"conditions":>10} | {"fixed eff":>9}')
        fe = np.r_[0., 100 * R['coef'][d.blocks['league']]]
        for g in np.argsort(-(level[0] + level[1])):
            ci = []
            for r in ('bat', 'bowl'):
                h = Z90 * R[r]['level_sd'][g]
                ci.append(f'[{R[r]["level"][g] - h:+.1f}, {R[r]["level"][g] + h:+.1f}]' if g and np.isfinite(h) else '')
            print(f'  {NAMES[g]:7} {level[0][g]:+8.2f} {ci[0]:>15} {level[1][g]:+8.2f} {ci[1]:>15} '
                  f'{(level[0][g] + level[1][g]) / 2:+8.2f} | {rpo[g]:5.2f} {raw[g] - raw[0]:+11.2f} = {bat[g] - bat[0]:+7.2f} + '
                  f'{bowl[g] - bowl[0]:+7.2f} + {env[g] - env[0]:+10.2f} | {fe[g]:+9.2f}')

    # ---- player tables (model B)
    R = res['B league priors']
    last = np.zeros(C['P'], int)
    for who in (G.bat, G.bowl):
        np.maximum.at(last, who, C['year'][G.match])
    eta = d.X @ R['coef'] + R['fit'].intercept
    for role, name in (('bat', 'BATTERS'), ('bowl', 'BOWLERS')):
        T = R[role]
        floor = np.where(np.isfinite(T['sd']), T['true'] - Z90 * T['sd'], -np.inf)
        order = np.argsort(-floor)
        table(f'3.2 GLOBAL TOP 20 {name} by Proven Floor (>= {args.min_top} balls; {(T["balls"] >= args.min_top).sum()} qualify)', T, B,
              [i for i in order if T['balls'][i] >= args.min_top][:20], last)
    for role, name in (('bat', 'BATTERS'), ('bowl', 'BOWLERS')):
        T = R[role]
        floor = np.where(np.isfinite(T['sd']), T['true'] - Z90 * T['sd'], -np.inf)
        order = np.argsort(-floor)
        gems = [i for i in order if T['balls'][i] >= args.min_gem and T['by_league'][i, 0] < 300]
        table(f'3.3 TOP 15 {name} with < 300 IPL balls (>= {args.min_gem} balls overall)', T, B, gems[:15], last)
        smat = NAMES.index('SMAT')
        dom = [i for i in gems if T['by_league'][i, smat] > .5 * T['balls'][i] and last[T['codes'][i]] >= 2025]
        table(f'3.3b SMAT-based {name}, active since 2025, < 300 IPL balls', T, B, dom[:8], last)
    for g in range(1, len(NAMES)):
        need = 300 if nl[g] > 60000 else 150
        for role in ('bat', 'bowl'):
            T, sign = R[role], 1. if role == 'bat' else -1.
            s = lg == g
            r = np.bincount(T['row'][s], weights=sign * (s1[s] - n[s] * eta[s]), minlength=len(T['true']))
            here = T['true'] + 100 * r / np.maximum(T['by_league'][:, g], 1)
            floor = np.where(np.isfinite(T['sd']), T['true'] - Z90 * T['sd'], -np.inf)
            idx = [i for i in np.argsort(-floor) if T['by_league'][i, g] >= need][:5]
            table(f'3.4 {NAMES[g]} {"BATTERS" if role == "bat" else "BOWLERS"} (>= {need} balls there)', T, B, idx, last,
                  extra=lambda i: f' {here[i]:+8.1f}', head=f' {"In-lge":>8}')
            # best inside the league: adjusted rate on its balls only, shrunk to the league's mean talent
            w = T['by_league'][:, g]
            mu, prior = w @ T['true'] / w.sum(), (100 * lams['B league priors'][0]['bat_spec' if role == 'bat' else 'bowl_front'] ** -.5) ** 2
            noise = 1e4 * R['phi'] / np.maximum(w, 1)
            post, sd = mu + prior / (prior + noise) * (here - mu), np.sqrt(prior * noise / (prior + noise))
            best = [i for i in np.argsort(-(post - Z90 * sd)) if w[i] >= need][:5]
            print('  Best on this league\'s balls alone (floor, balls): '
                  + ', '.join(f'{B.names[T["codes"][i]]} {post[i] - Z90 * sd[i]:+.1f} ({int(w[i])})' for i in best))
    # ---- agreement with the published IPL-only ratings (read only)
    old = wb.ROOT / 'data' / 'white-ball' / 'wb_ridge_IPL.json'
    if old.exists():
        rows = json.loads(old.read_text(encoding='utf-8'))['rows']
        for role in ('bat', 'bowl'):
            T = R[role]
            at = {B.ids[c]: i for i, c in enumerate(T['codes'])}
            pairs = [(r['true_raa_100'], T['true'][at[r['id']]], r['name'], r['balls'], T['by_league'][at[r['id']], 0])
                     for r in rows if r['role'] == role and r['id'] in at and r['balls'] >= 500]
            x, y = np.array([q[0] for q in pairs]), np.array([q[1] for q in pairs])
            d_ = y - x - np.median(y - x)
            far = np.argsort(-np.abs(d_))[:5]
            print(f'\nAGREEMENT with wb_ridge_IPL.json, {role}, >= 500 balls: n={len(pairs)}, r={np.corrcoef(x, y)[0, 1]:.3f}, median shift '
                  f'{np.median(y - x):+.1f}, ball counts differ for {sum(q[3] != int(q[4]) for q in pairs)}; largest moves after the shift: '
                  + ', '.join(f'{pairs[k][2]} {d_[k]:+.1f}' for k in far))
    print(f'\nTotal {time.perf_counter() - t0:.0f}s')
    return dict(d=d, G=G, C=C, res=res, lams=lams, V=V, rpo=rpo, last=last)


# ----------------------------------------------------------------------------- export

def num(x, digits=1):
    """A finite rounded number; anything else stops the export."""
    x = float(x)
    if not np.isfinite(x):
        raise ValueError('Refusing to export a NaN or infinite value')
    return round(x, digits) + 0.


def export_global(B, out):
    """Ladder and Model B ratings. Player leagues are [league index, balls], most balls first."""
    R, V, C = out['res']['B league priors'], out['V'], out['C']
    P, c, ph = C['P'], V['contest'], V['phase']
    lg_ball = C['league'][B['match']]
    legal = np.bincount(lg_ball, weights=B['legal'])
    ladder = []
    for g, name in enumerate(NAMES):
        years = C['year'][C['league'] == g]
        bat, bowl = R['bat']['level'][g], R['bowl']['level'][g]
        ladder.append(dict(
            code=name, matches=len(years), first=int(years.min()), last=int(years.max()), legal_balls=int(legal[g]),
            rpo=num(out['rpo'][g], 2), bat=num(bat), bat_moe=num(Z90 * R['bat']['level_sd'][g]),
            bowl=num(bowl), bowl_moe=num(Z90 * R['bowl']['level_sd'][g]),
            strength=num((bat + bowl) / 2), strength_moe=num(Z90 * R['strength_sd'][g]),
            conditions=num(R['env'][g]), conditions_moe=num(Z90 * R['conditions_sd'][g])))
    # raw RAA: the same ball values, centred by phase over the 11 leagues, nothing else adjusted (as wb.run_format)
    has = V['ro_player'] >= 0
    n_ph = np.bincount(ph[c], minlength=3)
    mean_bat = (np.bincount(ph[c], weights=V['y'][c], minlength=3) + np.bincount(ph[has], weights=V['ro_cost'][has], minlength=3)) / n_ph
    mean_bowl = -(np.bincount(ph[c], weights=V['y'][c], minlength=3) + np.bincount(ph, weights=V['pen_ex'], minlength=3)) / n_ph
    raw = dict(bat=np.bincount(B['bat'][c], weights=V['y'][c] - mean_bat[ph[c]], minlength=P)
               + np.bincount(V['ro_player'][has], weights=V['ro_cost'][has], minlength=P),
               bowl=np.bincount(B['bowl'][c], weights=-V['y'][c] - mean_bowl[ph[c]], minlength=P)
               - np.bincount(B['bowl'], weights=V['pen_ex'], minlength=P))
    rows = []
    for role in ('bat', 'bowl'):
        T = R[role]
        lo, hi = T['true'] - Z90 * T['sd'], T['true'] + Z90 * T['sd']
        for i in np.argsort(-np.where(np.isfinite(lo), lo, -np.inf), kind='stable'):
            if T['balls'][i] < 300:
                continue
            k, w = T['codes'][i], T['by_league'][i]
            rows.append(dict(role=role, id=B.ids[k], name=B.names[k], balls=int(T['balls'][i]), raw=num(100 * raw[role][k] / T['balls'][i]),
                             true=num(T['true'][i]), lo=num(lo[i]), hi=num(hi[i]), floor=num(lo[i]), ipl_balls=int(w[0]),
                             last=int(out['last'][k]), lg=[[int(g), int(w[g])] for g in np.argsort(-w, kind='stable') if w[g] >= 1]))
    tell_apart(rows, 'name', 'id', lambda r: NAMES[r['lg'][0][0]])
    dates = [m['date'] for m in B.matches]
    meta = dict(script='scripts/t20_global_ridge.py --export', model='Model B (talent means per league, league x season deviations)',
                input=f'Cricsheet ball-by-ball, {len(B.matches)} matches, {min(dates)} to {max(dates)}', min_balls=300,
                units='runs per 100 balls; ratings: 0 = ball-weighted average of the 11 leagues; ladder: IPL = 0; bowling + = runs saved; _moe = 90% margin')
    return dict(leagues=NAMES, ladder=ladder, players=rows, meta=meta)   # not 'rows': dash.js would then drop the ladder


def runs_added(B, sel):
    """wb_model.py's per-ball values for one league's deliveries (mask sel): dict of arrays over those balls."""
    cols = {k: v[sel] for k, v in B.cols.items()}
    S = wb.Balls('T20', cols, B.names, B.aliases, B.ids, B.matches, {}, {}, {})
    st, grid = wb.innings_state(S), wb.fit_expectancy(S)
    E = lambda b, w: grid[np.clip(b, 0, 120), w]
    before, stay, after = E(st['b_before'], st['w_before']), E(st['b_after'], st['w_before']), E(st['b_after'], st['w_after'])
    r, xr, m = S['r_bat'].astype(float), before - after, S['match']
    M = len(B.matches)
    A, X = np.bincount(m, weights=r, minlength=M), np.bincount(m, weights=xr, minlength=M)

    def factor(who):   # match conditions without this player, shrunk by 150 runs
        _, k = np.unique(who.astype(np.int64) * M + m, return_inverse=True)
        a, x = np.bincount(k, weights=r)[k], np.bincount(k, weights=xr)[k]
        return (A[m] - a + 150.) / (X[m] - x + 150.)

    Mb, Mw = factor(S['bat']), factor(S['bowl'])
    out1, out2 = S['k1'] != wb.K_RETIRED, S['k2'] != wb.K_RETIRED
    s_out = ((S['o1'] == S['bat']) & out1) | ((S['o2'] == S['bat']) & out2)
    n_out = (((S['o1'] == S['ns']) & out1) | ((S['o2'] == S['ns']) & out2)) & ~s_out
    wkt = S['k1'] == wb.K_BOWLER
    conc = S['r_bat'] + S['pen_ex']
    v = r + Mb * (stay - before) + np.where(s_out, Mb * (after - stay), 0.)
    v_ns = np.where(n_out, Mb * (after - stay), 0.)
    v_bowl = -(r + Mw * (stay - before)) - np.where(wkt, Mw * (after - stay), 0.) - S['pen_ex']
    phase = (S['over'] >= 6).astype(int) + (S['over'] >= 15)
    faced, legal = (S['wide'] == 0).astype(int), S['legal']
    v -= faced * (np.bincount(phase, weights=v + v_ns) / np.bincount(phase, weights=faced))[phase]
    v_bowl -= legal * (np.bincount(phase, weights=v_bowl) / np.bincount(phase, weights=legal))[phase]
    return dict(S=S, v=v, v_ns=v_ns, v_bowl=v_bowl, phase=phase, faced=faced, legal=legal, conc=conc, wkt=wkt.astype(int))


def player_matches(B, sel):
    """{(player, match): totals} for batting and bowling. v and b are [powerplay, middle, death]."""
    Q = runs_added(B, sel)
    S, M = Q['S'], len(B.matches)

    def collect(who, mask, **sums):
        key = who[mask].astype(np.int64) * M + S['match'][mask]
        u, inv = np.unique(key, return_inverse=True)
        return u, {k: np.bincount(inv, weights=np.broadcast_to(v, who.shape)[mask]) for k, v in sums.items()}

    every = np.ones(len(S['bat']), bool)
    ph = {p: (Q['phase'] == p).astype(float) for p in range(3)}
    bat = defaultdict(Counter)
    parts = [collect(S['bat'], every, balls=Q['faced'], runs=S['r_bat'], inn=S['inn'] * 1., rows=1., **{f'v{p}': Q['v'] * ph[p] for p in ph},
                     **{f'b{p}': Q['faced'] * ph[p] for p in ph}),
             collect(S['ns'], Q['v_ns'] != 0, inn=S['inn'] * 1., rows=1., **{f'v{p}': Q['v_ns'] * ph[p] for p in ph})]
    parts += [collect(S[o], (S[o] >= 0) & (S[k] != wb.K_RETIRED), outs=1., inn=S['inn'] * 1., rows=1.) for o, k in (('o1', 'k1'), ('o2', 'k2'))]
    bowl = defaultdict(Counter)
    for store, group in ((bat, parts), (bowl, [collect(
            S['bowl'], every, balls=Q['legal'], conc=Q['conc'], wkts=Q['wkt'], inn=S['inn'] * 1., rows=1., **{f'v{p}': Q['v_bowl'] * ph[p] for p in ph},
            **{f'b{p}': Q['legal'] * ph[p] for p in ph})])):
        for u, sums in group:
            for j, key in enumerate(u):
                store[int(key // M), int(key % M)].update({k: float(x[j]) for k, x in sums.items()})
    return bat, bowl


def check_ipl(B, lg_ball):
    """The IPL rebuilt with this code must match the published wb_ml_IPL.json, player-match by player-match (paired by
    name and date). The only accepted gaps are 5-run penalties, which wb_model.py charges to the bowler and this doesn't."""
    J = json.loads((wb.ROOT / 'data' / 'white-ball' / 'wb_ml_IPL.json').read_text(encoding='utf-8'))
    for role, ours in zip(('bat', 'bowl'), player_matches(B, lg_ball == 0)):
        col = J[role + '_cols'].index('v')
        want = {(J['players'][r[0]], J['matches'][r[1]][1]): r[col] for r in J[role]}
        gaps = []
        for (p, m), x in ours.items():
            hit = next((want[a, B.matches[m]['date']] for a in B.aliases[p] if (a, B.matches[m]['date']) in want), None)
            if hit is not None:
                gaps.append(abs(x['v0'] + x['v1'] + x['v2'] - hit))
        gaps = np.array(gaps)
        off = int((gaps > .01).sum())
        print(f'IPL check, {role}: {len(gaps):,} of {len(want):,} published player-matches paired; {off} differ by more than 0.01 runs'
              + (f' (largest {gaps.max():.2f})' if off else ''))
        if len(gaps) < .99 * len(want) or off > max(5, .001 * len(want)) or gaps.max() > 5.01:
            raise ValueError('Runs Added does not reproduce wb_ml_IPL.json')


def tell_apart(rows, name, ident, tag):
    """Namesakes (one display name, several ids) in a file get their main league or team in brackets."""
    ids = defaultdict(set)
    for r in rows:
        ids[r[name]].add(r[ident])
    for r in rows:
        if len(ids[r[name]]) > 1:
            r[name] = f'{r[name]} ({tag(r)})'


MIN_ROWS = 60      # balls to be listed in a league file
MIN_PHASE = 30     # balls in a phase before its rate is given (else null)


def export_leagues(B):
    lg_ball = np.array([m['league'] for m in B.matches])[B['match']]
    check_ipl(B, lg_ball)
    files = {}
    for g, name in enumerate(NAMES):
        if g == 0:
            continue
        bat, bowl = player_matches(B, lg_ball == g)
        side = lambda x, m, bowling: B.matches[m]['sides'][(int(round(x['inn'] / x['rows'])) - 1) ^ bowling]
        payload = dict(code=name)
        for role, store in (('bat', bat), ('bowl', bowl)):
            tot, teams, years = defaultdict(Counter), defaultdict(Counter), defaultdict(set)
            for (p, m), x in store.items():
                tot[p].update(x)
                tot[p]['inns'] += 1
                teams[p][side(x, m, role == 'bowl')] += 1
                years[p].add(B.matches[m]['year'])
            rows = []
            for p, x in tot.items():
                if x['balls'] < MIN_ROWS:
                    continue
                ra, dis = x['v0'] + x['v1'] + x['v2'], x['outs'] if role == 'bat' else x['wkts']
                r = x['runs'] if role == 'bat' else x['conc']
                rows.append([B.ids[p], B.names[p], [t for t, _ in teams[p].most_common()], min(years[p]), max(years[p]), int(x['inns']), int(x['balls']),
                             int(r if role == 'bat' else dis), num(r / dis, 2) if dis else None,
                             num(100 * r / x['balls'] if role == 'bat' else 6 * r / x['balls'], 2 if role == 'bowl' else 1),
                             num(ra), num(100 * ra / x['balls'])]
                            + [num(100 * x[f'v{q}'] / x[f'b{q}']) if x[f'b{q}'] >= MIN_PHASE else None for q in range(3)])
            rows.sort(key=lambda r: -r[10])
            tell_apart(rows, 1, 0, lambda r: r[2][0])
            payload[role + '_cols'] = ['id', 'name', 'teams', 'first', 'last', 'inns', 'balls'] + (
                ['runs', 'avg', 'sr'] if role == 'bat' else ['wkts', 'avg', 'econ']) + ['ra', 'ra100', 'pp', 'mid', 'death']
            payload[role] = rows
        games = []
        for key in bat.keys() | bowl.keys():
            x, y = bat.get(key, Counter()), bowl.get(key, Counter())
            a, b = x['v0'] + x['v1'] + x['v2'], y['v0'] + y['v1'] + y['v2']
            games.append((a + b, a, b, key, x, y))
        games.sort(key=lambda q: (-q[0], q[3]))
        top = []
        for total, a, b, (p, m), x, y in games[:25]:
            M = B.matches[m]
            team = side(x, m, False) if x else side(y, m, True)
            top.append(dict(name=B.names[p], team=team, opp=next(t for t in M['sides'] if t != team), date=M['date'], venue=M['venue'],
                            ra=num(total), bat_ra=num(a), bowl_ra=num(b),
                            bat=[int(x['runs']), int(x['balls']), int(x['outs'])] if x['balls'] or x['outs'] else None,
                            bowl=[int(y['wkts']), int(y['conc']), int(y['balls'])] if y['balls'] else None))
        ms = [m for m in B.matches if m['league'] == g]
        payload.update(top=top, meta=dict(script='scripts/t20_global_ridge.py --export', matches=len(ms), first=min(m['date'] for m in ms),
                       last=max(m['date'] for m in ms), min_balls=MIN_ROWS, min_phase_balls=MIN_PHASE,
                       note='Runs Added against this league\'s own average; not comparable between leagues'))
        files['lg_' + name.upper()] = payload
    return files


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw-dir', type=Path, default=wb.ROOT / 'raw')
    ap.add_argument('--cache-dir', type=Path, default=None)
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--inventory', action='store_true', help='Stop after the inventory table')
    ap.add_argument('--min-top', type=int, default=500)
    ap.add_argument('--min-gem', type=int, default=300)
    ap.add_argument('--no-transfer', action='store_true')
    ap.add_argument('--sd-a', action='store_true', help='Also compute intervals for model A')
    ap.add_argument('--check-solver', action='store_true')
    ap.add_argument('--export', action='store_true', help='Write data/leagues/*.json')
    ap.add_argument('--out-dir', type=Path, default=wb.ROOT / 'data' / 'leagues')
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    B = load_all(args.raw_dir, args.cache_dir, args.workers)
    m_league = np.array([m['league'] for m in B.matches])
    print(f'Read {len(B.matches):,} matches, {len(B["match"]):,} deliveries, {len(B.ids):,} players in {time.perf_counter() - t0:.0f}s')
    inventory(B, m_league[B['match']])
    if args.inventory:
        return B
    if args.export:
        args.no_transfer = True
        files = export_leagues(B)   # first: it stops if the IPL check fails
        files['t20_global'] = export_global(B, run(B, args))
        for name, payload in files.items():
            wb.write_json(args.out_dir / f'{name}.json', payload)   # allow_nan=False
            print(f'Wrote {args.out_dir / name}.json ({(args.out_dir / (name + ".json")).stat().st_size / 1024:.0f} KB)')
        return files
    return run(B, args)


if __name__ == '__main__':
    main()
