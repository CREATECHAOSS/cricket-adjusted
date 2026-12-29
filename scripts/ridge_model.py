"""Read-only two-model joint ridge for men's Tests (scoring rate + dismissal hazard).

Run: python scripts/ridge_model.py [--raw-dir PATH] [--draws 400] [--out PATH | --no-export]
Dependencies: numpy, scipy (Python >= 3.10). Reads only tests*.zip archives; writes only the export
data/tests/tests_ridge.json ({rows, meta}, players with at least 1,000 legal balls).

Models (both fitted on exact grouped sufficient statistics of legal balls):
  Scoring  : runs off the bat per legal ball. Linear (Gaussian) and log-link (quasi-Poisson) are both
             fitted; the one with better held-out calibration and no negative predictions is used.
  Dismissal: bowler-credited dismissal per legal ball, logistic (Binomial).
Each model uses the same linear predictor:
  intercept + batter + lower-order mean + bowler + part-timer mean
  + match deviation + venue + host country + era (random walk by year) + home advantage
  + innings x phase + pace/spin x host + pace/spin x innings.
Penalties (prior precisions) are estimated by empirical Bayes (MacKay fixed point with a diagonal
Hessian) on development matches only, separately for each model and for each prior group:
specialist batters (median position <= 7) vs lower order, frontline bowlers (>= 60 legal balls per
Test played) vs part-timers, match, venue, host, era increments, pace/spin x host.
Held-out matches (never used for tuning) give out-of-sample metrics and penalty sensitivity checks.

Neutral conditions: match deviation 0, venue/host/era/home/pace-spin conditions at their corpus
ball-weighted mean, opponent = corpus-average opponent, innings x phase averaged with corpus weights.
  Batting  True Avg = neutral runs/ball / (neutral bowler-dismissal hazard + common non-bowler out rate)
  Bowling  True Avg = neutral runs-off-bat conceded/ball / neutral wicket hazard
  100 on the + scales = exposure-weighted average player of that role (tailenders/part-timers included).
Uncertainty: Laplace posterior. Each model's exact penalised Hessian (all 2,965 coefficients, dense) is
Cholesky-factored; joint Gaussian draws of every coefficient are pushed through the full rating
calculation, giving 90% intervals that include prior uncertainty and all covariances.
Conservative = lower 90% bound (batters) / upper 90% bound (bowlers).
Limitations: no ageing curve, phase = over modulo 80 (new-ball proxy), individual run-out
propensity is not modelled, Pakistan in the UAE counts as neutral, archive covers 2001+ only.
"""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np
from scipy import sparse
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import minimize
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from venues import CITY_COUNTRY, TEAM_COUNTRY  # noqa: E402
from bowler_styles import load_styles  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
BOWLER_OUTS = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
NOT_OUTS = {"retired hurt", "retired not out"}
NON_BOWLER_OUTS = {"run out", "obstructing the field", "retired out", "timed out",
                   "handled the ball", "hit the ball twice"}
SPOT_BAT = ["HC Brook", "RR Pant", "SPD Smith", "JE Root", "KC Sangakkara", "V Kohli", "SR Tendulkar",
            "BC Lara", "JH Kallis"]
SPOT_BOWL = ["JJ Bumrah", "DW Steyn", "GD McGrath", "PJ Cummins", "R Ashwin", "OE Robinson", "SM Boland"]
LEAK_BOWL = ["OE Robinson", "JJ Bumrah", "DW Steyn", "GD McGrath", "M Muralitharan", "SM Boland", "R Ashwin"]
LEAK_BAT = ["HC Brook", "JE Root", "SPD Smith", "KC Sangakkara", "V Kohli", "SR Tendulkar"]
SPECIALIST_MAX_POSITION = 7
FRONTLINE_BALLS_PER_TEST = 60
EB_GROUPS = ('bat_spec', 'bat_tail', 'bowl_front', 'bowl_part', 'match', 'venue', 'host', 'era', 'style_host')
PLAYER_GROUPS = ('bat_spec', 'bat_tail', 'bowl_front', 'bowl_part')
CONDITION_GROUPS = ('match', 'venue', 'host', 'era', 'style_host')
FIXED_PENALTY = 1.0  # role means, home, innings x phase, pace/spin x innings: nearly free
CTX = ('match', 'venue', 'host', 'era', 'home')
OPPONENT_BINS = 40
COLLAPSED_SD = 1e-3  # EB prior SD below this = group switched off
STYLE = ('style_host', 'style_inn')


# ----------------------------------------------------------------------------- reading

@dataclass
class Data:
    keys: list            # (match, innings, phase, batter, bowler)
    totals: np.ndarray    # legal balls, runs off bat, runs^2, bowler-credited wickets
    names: dict
    aliases: dict
    batting: dict
    bowling: dict
    audit: Counter
    matches: dict         # match -> date, year, venue, host
    innings_team: dict    # (match, innings) -> batting team
    positions: dict       # player -> batting positions
    appearances: Counter  # player -> Tests in XI
    nonbowler_outs: int = 0
    dates: list = field(default_factory=list)


def host_country(city, venue):
    for place in (city, venue, (venue or '').split(',')[0].strip()):
        if place and place in CITY_COUNTRY:
            return CITY_COUNTRY[place]
    for place, country in CITY_COUNTRY.items():
        if venue and len(place) > 3 and place in venue:
            return country
    return 'Unknown'


def read_archives(paths):
    groups = defaultdict(lambda: np.zeros(4, dtype=np.float64))
    names, aliases, seen = {}, defaultdict(set), {}
    bat, bowl = defaultdict(Counter), defaultdict(Counter)
    audit, matches, innings_team = Counter(), {}, {}
    positions, appearances = defaultdict(list), Counter()
    for path in sorted(paths):
        with zipfile.ZipFile(path) as archive:
            for member in sorted(archive.namelist()):
                if not member.endswith('.json'):
                    continue
                mid = Path(member).stem
                blob = archive.read(member)
                fingerprint = hashlib.sha256(blob).hexdigest()
                if mid in seen:
                    if seen[mid] != fingerprint:
                        raise ValueError(f'Conflicting copies of match {mid}; resolve ZIP versions first')
                    audit['duplicate_matches'] += 1
                    continue
                seen[mid] = fingerprint
                match = json.loads(blob)
                info = match['info']
                if info.get('gender') != 'male' or info.get('match_type') != 'Test':
                    audit['excluded_matches'] += 1
                    continue
                people = info.get('registry', {}).get('people', {})

                def pid(name):
                    if name not in people:
                        raise ValueError(f'Missing registry ID for {name} in {mid}')
                    ident = people[name]
                    names[ident] = name
                    aliases[ident].add(name)
                    return ident

                audit['matches'] += 1
                date = str(info['dates'][0])
                venue = info.get('venue') or 'Unknown'
                host = host_country(info.get('city'), venue)
                audit['unknown_host_matches'] += host == 'Unknown'
                matches[mid] = dict(date=date, year=int(date[:4]), venue=venue.split(',')[0].strip(),
                                    host=host, teams=list(info.get('teams', [])))
                for team_players in info.get('players', {}).values():
                    for name in team_players:
                        appearances[pid(name)] += 1
                for inn_no, innings in enumerate(match.get('innings', []), 1):
                    if innings.get('super_over'):
                        continue
                    inn = min(inn_no, 4)
                    innings_team[(mid, inn)] = innings.get('team')
                    order = {}
                    for over in innings.get('overs', []):
                        age = over['over'] % 80
                        phase = (age >= 10) + (age >= 25) + (age >= 50) + (age >= 70)
                        for ball in over['deliveries']:
                            batter, bowler = pid(ball['batter']), pid(ball['bowler'])
                            order.setdefault(batter, len(order) + 1)
                            if 'non_striker' in ball:
                                order.setdefault(pid(ball['non_striker']), len(order) + 1)
                            extras = ball.get('extras', {})
                            legal = not (extras.get('wides', 0) or extras.get('noballs', 0))
                            runs = ball['runs']['batter']
                            bat[batter]['runs'] += runs
                            bowl[bowler]['runs'] += ball['runs']['total'] - extras.get('byes', 0) - extras.get('legbyes', 0)
                            wkts = 0
                            for wicket in ball.get('wickets', []):
                                kind = wicket['kind']
                                if kind not in BOWLER_OUTS | NON_BOWLER_OUTS | NOT_OUTS:
                                    raise ValueError(f'Unknown dismissal kind {kind!r} in {mid}')
                                audit['dismissal:' + kind] += 1
                                out = pid(wicket['player_out'])
                                if kind in NOT_OUTS:
                                    continue
                                bat[out]['outs'] += 1
                                if legal:
                                    bat[out]['legal_outs'] += 1
                                if kind in BOWLER_OUTS:
                                    if out != batter:
                                        raise ValueError(f'Bowler credited with non-striker wicket in {mid}')
                                    wkts += 1
                                    bowl[bowler]['outs'] += 1
                                    if legal:
                                        bowl[bowler]['legal_outs'] += 1
                                elif legal:
                                    audit['legal_nonbowler_outs'] += 1
                            if not legal:
                                audit['illegal_deliveries'] += 1
                                continue
                            if wkts > 1:
                                raise ValueError(f'Multiple credited wickets on one ball in {mid}')
                            bat[batter]['balls'] += 1
                            bowl[bowler]['balls'] += 1
                            groups[(mid, inn, phase, batter, bowler)] += (1, runs, runs*runs, wkts)
                            audit['legal_balls'] += 1
                    for player, position in order.items():
                        positions[player].append(position)
    if not groups:
        raise ValueError("No legal deliveries from men's Tests found")
    keys = list(groups)
    return Data(keys, np.array(list(groups.values())), names, dict(aliases), dict(bat), dict(bowl), audit,
                matches, innings_team, dict(positions), appearances, audit['legal_nonbowler_outs'],
                [m['date'] for m in matches.values()])


# ----------------------------------------------------------------------------- design

@dataclass
class Design:
    X: sparse.csr_matrix
    X2: sparse.csr_matrix
    blocks: dict          # block -> column slice
    levels: dict          # block -> level labels
    prior: np.ndarray     # prior group per column
    era: slice            # columns whose parameters are random-walk increments
    match_index: np.ndarray
    match_levels: list
    row_style: np.ndarray   # bowler style per row ('Pace', 'Spin', 'Unknown')
    bat_tail: np.ndarray    # per batter level
    bowl_part: np.ndarray   # per bowler level
    bowl_style: np.ndarray  # per bowler level
    parts: dict = field(default_factory=dict, repr=False)      # block -> its columns of X, style -> its rows: filled when first asked for


def batting_roles(data, batters):
    return np.array([not data.positions.get(p) or np.median(data.positions[p]) > SPECIALIST_MAX_POSITION
                     for p in batters])


def bowling_roles(data, bowlers):
    return np.array([data.bowling[p]['balls'] / max(data.appearances.get(p, 0), 1) < FRONTLINE_BALLS_PER_TEST
                     for p in bowlers])


def make_design(data, styles, use_style=True):
    keys = data.keys
    rows = len(keys)
    batters = sorted({k[3] for k in keys})
    bowlers = sorted({k[4] for k in keys})
    bat_tail, bowl_part = batting_roles(data, batters), bowling_roles(data, bowlers)
    bowl_style = np.array([styles.get(p, 'Unknown') for p in bowlers])
    tail_of = dict(zip(batters, bat_tail))
    part_of = dict(zip(bowlers, bowl_part))
    style_of = dict(zip(bowlers, bowl_style))
    info = [data.matches[k[0]] for k in keys]
    years = sorted({m['year'] for m in data.matches.values()})
    row_style = np.array([style_of[k[4]] for k in keys])

    def home_value(k, m):
        team = data.innings_team.get((k[0], k[1]))
        if m['host'] == 'Unknown':
            return 0.
        if TEAM_COUNTRY.get(team) == m['host']:
            return 1.
        others = [t for t in m['teams'] if t != team]
        return -1. if others and TEAM_COUNTRY.get(others[0]) == m['host'] else 0.

    specs = [  # block, per-row level (None = no entry), value, prior group (str or per-level function)
        ('bat', [k[3] for k in keys], None, lambda lv: 'bat_tail' if tail_of[lv] else 'bat_spec'),
        ('bat_role', ['lower_order' if tail_of[k[3]] else None for k in keys], None, 'fixed'),
        ('bowl', [k[4] for k in keys], None, lambda lv: 'bowl_part' if part_of[lv] else 'bowl_front'),
        ('bowl_role', ['part_timer' if part_of[k[4]] else None for k in keys], None, 'fixed'),
        ('match', [k[0] for k in keys], None, 'match'),
        ('venue', [m['venue'] for m in info], None, 'venue'),
        ('host', [m['host'] for m in info], None, 'host'),
        ('era', [m['year'] if m['year'] != years[0] else None for m in info], None, 'era'),
        ('home', ['home' for _ in keys], np.array([home_value(k, m) for k, m in zip(keys, info)]), 'fixed'),
        ('phase', [(k[1], k[2]) for k in keys], None, 'fixed'),
        ('style_host', [(s, m['host']) if use_style and s != 'Unknown' else None for s, m in zip(row_style, info)],
         None, 'style_host'),
        ('style_inn', [(s, k[1]) if use_style and s != 'Unknown' else None for s, k in zip(row_style, keys)],
         None, 'fixed'),
    ]
    blocks, levels, prior = {}, {}, []
    r_idx, c_idx, vals = [], [], []
    offset = 0
    for block, per_row, value, group in specs:
        lv = sorted({v for v in per_row if v is not None}, key=str)
        if block == 'bat':
            lv = batters
        elif block == 'bowl':
            lv = bowlers
        lookup = {v: offset + i for i, v in enumerate(lv)}
        for r, v in enumerate(per_row):
            if v is not None:
                r_idx.append(r)
                c_idx.append(lookup[v])
                vals.append(1. if value is None else value[r])
        blocks[block] = slice(offset, offset + len(lv))
        levels[block] = lv
        prior.extend([group(v) if callable(group) else group for v in lv])
        offset += len(lv)
    X = sparse.csr_matrix((vals, (r_idx, c_idx)), shape=(rows, offset))
    X.eliminate_zeros()
    match_levels = levels['match']
    m_lookup = {m: i for i, m in enumerate(match_levels)}
    return Design(X, X.multiply(X).tocsr(), blocks, levels, np.array(prior), blocks['era'],
                  np.array([m_lookup[k[0]] for k in keys]), match_levels, row_style, bat_tail, bowl_part, bowl_style)


# ----------------------------------------------------------------------------- penalised GLM

def expand(params, era):
    """Model coefficients from parameters: era parameters are random-walk increments."""
    coef = params.copy()
    coef[era] = np.cumsum(params[era])
    return coef


def collapse(grad, era):
    """Chain rule for expand(): reverse cumulative sum over the era block."""
    out = grad.copy()
    out[era] = grad[era][::-1].cumsum()[::-1]
    return out


def link(family, mean):
    if family == 'gaussian':
        return mean
    if family == 'poisson':
        return np.log(mean)
    return np.log(mean / (1 - mean))


def mean_fn(family, eta):
    if family == 'gaussian':
        return eta
    if family == 'poisson':
        return np.exp(eta)
    return expit(eta)


def variance_fn(family, eta):
    if family == 'gaussian':
        return np.ones_like(eta)
    if family == 'poisson':
        return np.exp(eta)
    p = expit(eta)
    return p * (1 - p)


def objective(theta, prob, n, ysum, y2, family, pen, phi):
    """Exact grouped negative log-likelihood / phi + 0.5*sum(pen*params^2); intercept free."""
    params = theta[1:]
    eta = theta[0] + prob.X @ expand(params, prob.era)
    if family == 'gaussian':
        loss = 0.5 * np.sum(y2 - 2 * eta * ysum + n * eta * eta)
        resid = n * eta - ysum
    elif family == 'poisson':
        mu = np.exp(eta)
        loss = np.sum(n * mu - ysum * eta)
        resid = n * mu - ysum
    else:
        loss = np.sum(n * np.logaddexp(0, eta) - ysum * eta)
        resid = n * expit(eta) - ysum
    grad = collapse(prob.X.T @ resid, prob.era)
    f = loss / phi + 0.5 * np.dot(pen * params, params)
    return f, np.concatenate(([resid.sum() / phi], grad / phi + pen * params))


@dataclass
class Fit:
    family: str
    theta: np.ndarray
    phi: float
    iterations: int
    grad_max: float

    @property
    def intercept(self):
        return self.theta[0]

    def coef(self, era):
        return expand(self.theta[1:], era)

    def eta(self, prob):
        return self.theta[0] + prob.X @ self.coef(prob.era)


def hessian_diag(prob, n, eta, family, phi):
    """Diagonal of the data Hessian in parameter space (no penalty)."""
    w = n * variance_fn(family, eta) / phi
    return w.sum(), collapse(prob.X2.T @ w, prob.era)


def fit_glm(prob, n, ysum, y2, family, pen, phi=1., warm=None, gtol=1e-7, maxiter=8000):
    if warm is not None:
        theta0 = warm.theta.copy()
    else:
        mean = max(ysum.sum() / n.sum(), 1e-9)
        theta0 = np.r_[link(family, mean), np.zeros(prob.X.shape[1])]
    eta0 = theta0[0] + prob.X @ expand(theta0[1:], prob.era)
    h0, h = hessian_diag(prob, n, eta0, family, phi)
    scale = 1 / np.sqrt(np.r_[max(h0, 1e-12), np.maximum(h + pen, 1e-12)])

    def scaled(c):
        f, g = objective(c * scale, prob, n, ysum, y2, family, pen, phi)
        return f, g * scale

    res = minimize(scaled, theta0 / scale, jac=True, method='L-BFGS-B',
                   options=dict(maxiter=maxiter, maxcor=30, gtol=gtol, ftol=1e-16))
    grad_max = float(np.abs(scaled(res.x)[1]).max())
    if grad_max > 1e-3:
        print(f'  WARNING: {family} fit stopped with scaled gradient {grad_max:.2e} ({res.message})', flush=True)
    return Fit(family, res.x * scale, phi, int(res.nit), grad_max)


def dispersion(family, n, ysum, y2, eta):
    mu = mean_fn(family, eta)
    if family == 'gaussian':
        return float(np.sum(y2 - 2 * mu * ysum + n * mu * mu) / n.sum())
    if family == 'poisson':
        return float(np.sum((y2 - 2 * mu * ysum + n * mu * mu) / mu) / n.sum())
    return 1.


def penalty_vector(design, lam, overrides=None):
    pen = np.full(design.X.shape[1], FIXED_PENALTY)
    for group, value in lam.items():
        pen[design.prior == group] = value
    for group, value in (overrides or {}).items():
        pen[design.prior == group] = value
    return pen


def eb_tune(design, n, ysum, y2, family, iters=12, label=''):
    """Empirical-Bayes prior precision per prior group (MacKay fixed point, diagonal Hessian)."""
    lam = {g: 10. for g in EB_GROUPS if (design.prior == g).any()}
    phi = dispersion(family, n, ysum, y2, np.full(len(n), link(family, ysum.sum() / n.sum())))
    fit = None
    for it in range(1, iters + 1):
        fit = fit_glm(design, n, ysum, y2, family, penalty_vector(design, lam), phi, warm=fit, gtol=1e-6)
        eta = fit.eta(design)
        _, h = hessian_diag(design, n, eta, family, phi)
        params = fit.theta[1:]
        change = 0.
        for g in lam:
            idx = design.prior == g
            gamma = np.sum(h[idx] / (h[idx] + lam[g]))
            new = float(np.clip(gamma / max(np.dot(params[idx], params[idx]), 1e-12), 1e-3, 1e9))
            if min(new, lam[g]) < COLLAPSED_SD ** -2:  # ignore groups shrinking to zero
                change = max(change, abs(np.log(new / lam[g])))
            lam[g] = new
        phi = dispersion(family, n, ysum, y2, eta)
        if change < .02:
            break
    collapsed = [g for g in lam if lam[g] >= COLLAPSED_SD ** -2]
    print(f'  {label:9} EB {"converged" if change < .02 else "NOT converged"} after {it} rounds '
          f'(max log-change {change:.3f}); dispersion {phi:.4f}; prior SD (link scale): '
          + ', '.join(f'{g}={lam[g]**-.5:.4f}' for g in lam)
          + (f'; collapsed to zero: {", ".join(collapsed)}' if collapsed else ''), flush=True)
    return lam, phi


def coefficient_design(prob):
    """[1, X] with era columns cumulated, so that eta = A @ theta for parameters theta."""
    X = prob.X.tocsc()
    era = prob.era
    parts = [sparse.csc_matrix(np.ones((X.shape[0], 1))), X[:, :era.start]]
    k = era.stop - era.start
    if k:
        parts.append(X[:, era] @ sparse.csc_matrix(np.tril(np.ones((k, k)))))
    parts.append(X[:, era.stop:])
    return sparse.hstack(parts, format='csr')


def posterior_cholesky(prob, n, fit, pen, A=None):
    """Lower Cholesky factor of the penalised Hessian (posterior precision) at the fitted mode."""
    A = coefficient_design(prob) if A is None else A
    w = n * variance_fn(fit.family, fit.eta(prob)) / fit.phi
    H = (A.T @ A.multiply(w[:, None]).tocsr()).toarray()
    H[np.diag_indices_from(H)] += np.r_[0., pen]
    return cholesky(H, lower=True, overwrite_a=True, check_finite=False)


def posterior_variance(chol):
    """Diagonal of the posterior covariance from a lower Cholesky factor of the precision."""
    inv = solve_triangular(chol, np.eye(chol.shape[0]), lower=True, check_finite=False)
    return np.einsum('ij,ij->j', inv, inv)


def posterior_draws(fit, chol, draws, rng):
    """Gaussian draws theta ~ N(mode, H^-1): theta = mode + L^-T z."""
    z = rng.standard_normal((chol.shape[0], draws))
    delta = solve_triangular(chol.T, z, lower=False, check_finite=False)
    return [Fit(fit.family, fit.theta + delta[:, d], fit.phi, 0, 0.) for d in range(draws)]


# ----------------------------------------------------------------------------- evaluation

def holdout_metrics(family, n, ysum, y2, eta):
    mu = mean_fn(family, eta)
    total = n.sum()
    out = {}
    if family == 'binomial':
        p = np.clip(mu, 1e-12, 1 - 1e-12)
        out['logloss'] = float(-np.sum(ysum * np.log(p) + (n - ysum) * np.log(1 - p)) / total)
        out['brier'] = float(np.sum(ysum * (1 - p) ** 2 + (n - ysum) * p ** 2) / total)
    else:
        out['rmse'] = float(np.sqrt(max(np.sum(y2 - 2 * mu * ysum + n * mu * mu) / total, 0)))
        out['negative'] = float(n[mu < 0].sum() / total)
        out['poisson_nll'] = (float(np.sum(n * mu - ysum * np.log(mu)) / total)
                              if np.all(mu > 0) else float('nan'))
    order = np.argsort(mu)
    cum = np.cumsum(n[order]) / total
    bins = np.minimum((cum * 10).astype(int), 9)
    errors = []
    for b in range(10):
        sel = order[bins == b]
        expected = np.sum(n[sel] * mu[sel])
        if expected > 0:
            errors.append((n[sel].sum(), abs(ysum[sel].sum() / expected - 1)))
    w, e = np.array(errors).T
    out['calib_mean'] = float(np.average(e, weights=w))
    out['calib_max'] = float(e.max())
    return out


def fmt_metrics(m):
    return ', '.join(f'{k}={v:.6f}' if k not in ('negative', 'calib_mean', 'calib_max') else f'{k}={v:.2%}'
                     for k, v in m.items())


def contributions(fit, design):
    coef = fit.coef(design.era)
    if 'match' not in design.parts:                      # cut once: the posterior draws ask 800 times
        design.parts.update({b: design.X[:, sl] for b, sl in design.blocks.items()})
    return {b: design.parts[b] @ coef[sl] for b, sl in design.blocks.items()}, coef


def style_means(contrib, design, n):
    total = contrib['style_host'] + contrib['style_inn']
    out = {}
    for style in ('Pace', 'Spin'):
        if style not in design.parts:
            design.parts[style] = np.flatnonzero(design.row_style == style)
        sel = design.parts[style]
        out[style] = float(n[sel] @ total[sel] / n[sel].sum()) if len(sel) else 0.
    out['Unknown'] = 0.
    return out


def opponent_bins(values, n, bins=OPPONENT_BINS):
    """Ball-weighted opponent distribution compressed to quantile bins (value, weight)."""
    order = np.argsort(values)
    w = n[order]
    idx = np.minimum((np.cumsum(w) / w.sum() * bins).astype(int), bins - 1)
    weight = np.bincount(idx, weights=w, minlength=bins)
    keep = weight > 0
    value = np.bincount(idx, weights=w * values[order], minlength=bins)[keep] / weight[keep]
    return value, weight[keep] / w.sum()


def neutral_rates(fit, design, n, role, cache=None):
    """Per-player neutral rate (mean scale): conditions at their corpus mean, integrated over the
    corpus ball-weighted opponent distribution and innings x phase mix (no Jensen bias from tailenders)."""
    contrib, coef = cache or contributions(fit, design)
    W = n.sum()
    m = {b: float(n @ c / W) for b, c in contrib.items()}
    ph = coef[design.blocks['phase']]
    ph_w = np.asarray(design.X[:, design.blocks['phase']].T @ n).ravel() / W
    if role == 'bat':
        base = fit.intercept + sum(m[b] for b in CTX + STYLE)
        opp = contrib['bowl'] + contrib['bowl_role']
        role_coef = coef[design.blocks['bat_role']]
        own = coef[design.blocks['bat']] + (role_coef[0] * design.bat_tail if len(role_coef) else 0)
    else:
        base = fit.intercept + sum(m[b] for b in CTX)
        opp = contrib['bat'] + contrib['bat_role']
        role_coef = coef[design.blocks['bowl_role']]
        smean = style_means(contrib, design, n)
        own = (coef[design.blocks['bowl']] + (role_coef[0] * design.bowl_part if len(role_coef) else 0)
               + np.array([smean[s] for s in design.bowl_style]))
    opp_v, opp_w = opponent_bins(opp, n)
    eta = base + own[:, None, None] + opp_v[None, :, None] + ph[None, None, :]
    return np.einsum('pkf,k,f->p', mean_fn(fit.family, eta), opp_w, ph_w)


def ratings(fit_s, fit_h, design, n, nb_rate, caches=(None, None)):
    """Neutral ratings; the reference (100) is the ball-weighted mean neutral rate of the role."""
    out = {}
    caches = tuple(c or contributions(f, design) for c, f in zip(caches, (fit_s, fit_h)))
    exposure = np.asarray(design.X.T @ n).ravel()
    for role in ('bat', 'bowl'):
        balls = exposure[design.blocks[role]]
        s = neutral_rates(fit_s, design, n, role, caches[0])
        h = neutral_rates(fit_h, design, n, role, caches[1])
        s_ref, h_ref = np.average(s, weights=balls), np.average(h, weights=balls)
        if role == 'bat':
            avg, ref = s / (h + nb_rate), s_ref / (h_ref + nb_rate)
            plus = dict(main=100 * avg / ref, a=100 * (h_ref + nb_rate) / (h + nb_rate), b=100 * s / s_ref)
            raa = (s - s_ref) - ref * (h - h_ref)
        else:
            avg, ref = s / h, s_ref / h_ref
            plus = dict(main=100 * ref / avg, a=100 * h / h_ref, b=100 * s_ref / s)
            raa = (s_ref - s) + ref * (h - h_ref)
        out[role] = dict(s=s, h=h, avg=avg, ref=ref, s_ref=s_ref, h_ref=h_ref, raa_ball=raa, **plus)
    return out


def decompose(fit_s, fit_h, design, n, rated, nb_rate, role, level, caches):
    """Context faced by one player, as its effect on his raw average (runs)."""
    col = design.blocks[role].start + level
    rows = design.X[:, col].nonzero()[0]
    w = n[rows]
    s, h, avg = rated[role]['s'][level], rated[role]['h'][level], rated[role]['avg'][level]
    opp = ('bowl', 'bowl_role') if role == 'bat' else ('bat', 'bat_role')
    parts = [('Opponents', opp), ('Match dev', ('match',)), ('Era', ('era',)), ('Venue+host', ('venue', 'host')),
             ('Home', ('home',)), ('Pace/spin', STYLE), ('Phase', ('phase',))]
    out = {}
    W = n.sum()
    for label, blocks in parts:
        delta = []
        for fit, (contrib, _) in zip((fit_s, fit_h), caches):
            own = sum(contrib[b][rows] for b in blocks)
            if label == 'Pace/spin' and role == 'bowl':
                ref = style_means(contrib, design, n)[design.bowl_style[level]]
            else:
                ref = sum(float(n @ contrib[b] / W) for b in blocks)
            delta.append(float(np.average(own, weights=w)) - ref)
        d_log_s = delta[0] if fit_s.family == 'poisson' else delta[0] / s
        d_log_h = (1 - h) * delta[1] * (h / (h + nb_rate) if role == 'bat' else 1.)
        out[label] = avg * (d_log_s - d_log_h)
    return out


# ----------------------------------------------------------------------------- driver

def raw_avg(stats):
    return stats['runs'] / stats['outs'] if stats.get('outs') else np.nan


def print_rank_table(title, rows, role):
    print('\n' + title)
    a, b, main = ('Surv+', 'Score+', 'Bat+') if role == 'bat' else ('Wkts+', 'Econ+', 'Bowl+')
    print(f'{"Player":20} {"Balls":>7} {"RawAvg":>7} {"TrueAvg":>8} {"90% CI":>15} {"Consrv":>7} '
          f'{a:>6} {b:>6} {main:>6} {"CareerRAA":>10}')
    for r in rows:
        print(f'{r["player"]:20} {r["balls"]:7,d} {r["raw"]:7.2f} {r["avg"]:8.2f} '
              f'{f"[{r["lo"]:.1f}, {r["hi"]:.1f}]":>15} {r["cons"]:7.2f} {r["a"]:6.1f} {r["b"]:6.1f} '
              f'{r["main"]:6.1f} {r["raa"]:+10.1f}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--raw-dir', type=Path, default=ROOT / 'raw')
    parser.add_argument('--holdout', type=float, default=.15, help='Untouched match holdout fraction')
    parser.add_argument('--draws', type=int, default=400, help='Laplace posterior draws for the 90%% intervals')
    parser.add_argument('--top', type=int, default=15, help='Rows in the printed leaderboards')
    parser.add_argument('--export-min-balls', type=int, default=1000)
    parser.add_argument('--out', type=Path, default=ROOT / 'data' / 'tests' / 'tests_ridge.json')
    parser.add_argument('--no-export', action='store_true', help='Print only; write nothing')
    parser.add_argument('--eb-iter', type=int, default=25)
    parser.add_argument('--scoring', choices=['auto', 'linear', 'poisson'], default='auto')
    parser.add_argument('--no-style', action='store_true', help='Drop pace/spin x condition effects')
    parser.add_argument('--min-bat-balls', type=int, default=2000)
    parser.add_argument('--min-bowl-balls', type=int, default=2000)
    parser.add_argument('--seed', type=int, default=2718)
    args = parser.parse_args(argv)
    if not 0 < args.holdout < .5 or args.draws < 20:
        parser.error('Use 0 < holdout < 0.5 and draws >= 20')
    start = time.perf_counter()
    paths = list(args.raw_dir.glob('tests*.zip'))
    if not paths:
        parser.error(f'No tests*.zip archives in {args.raw_dir}')
    print('TWO-MODEL JOINT RIDGE TEST PROTOTYPE (read-only)', flush=True)
    data = read_archives(paths)
    styles = load_styles()
    design = make_design(data, styles, use_style=not args.no_style)
    n, runs, runs2, wkts = data.totals.T
    nb_rate = data.nonbowler_outs / n.sum()
    print(f'Input: {data.audit["matches"]} matches, {min(data.dates)} to {max(data.dates)}; '
          f'{data.audit["duplicate_matches"]} duplicate copies skipped; {data.audit["excluded_matches"]} excluded; '
          f'{data.audit["unknown_host_matches"]} matches with unknown host.')
    print(f'{data.audit["legal_balls"]:,} legal balls -> {len(data.keys):,} exact groups; '
          f'design {design.X.shape}, {design.X.nnz:,} nonzeros.')
    print('Blocks: ' + ', '.join(f'{b}={len(v)}' for b, v in design.levels.items()))
    print(f'Roles: {int((~design.bat_tail).sum())} specialist / {int(design.bat_tail.sum())} lower-order batters '
          f'(median position <= {SPECIALIST_MAX_POSITION}); {int((~design.bowl_part).sum())} frontline / '
          f'{int(design.bowl_part.sum())} part-time bowlers (>= {FRONTLINE_BALLS_PER_TEST} legal balls per Test).')
    styled = np.isin(design.bowl_style, ['Pace', 'Spin'])
    print(f'Bowling style join: {styled.sum()}/{len(styled)} bowlers '
          f'({n[np.isin(design.row_style, ["Pace", "Spin"])].sum()/n.sum():.2%} of legal balls) have Pace/Spin.')
    print(f'Common non-bowler out rate: {nb_rate:.6f} per legal ball.')

    rng = np.random.default_rng(args.seed)
    n_match = len(design.match_levels)
    test_match = np.zeros(n_match, bool)
    test_match[rng.permutation(n_match)[:int(round(args.holdout * n_match))]] = True
    test = test_match[design.match_index]
    dev_w = (~test).astype(float)
    print(f'Tuning on {int((~test_match).sum())} development matches; '
          f'{int(test_match.sum())} untouched holdout matches.', flush=True)

    def sub(mask):
        return n[mask], runs[mask], runs2[mask], wkts[mask]

    def predict(fit, mask):
        return fit.eta(design)[mask]

    print('\nEMPIRICAL-BAYES PENALTIES (development matches only)')
    tuned = {}
    for label, family, y in [('linear', 'gaussian', runs), ('poisson', 'poisson', runs), ('hazard', 'binomial', wkts)]:
        if label != 'hazard' and args.scoring not in ('auto', label):
            continue
        y2 = runs2 if family != 'binomial' else wkts
        tuned[label] = eb_tune(design, n * dev_w, y * dev_w, y2 * dev_w, family, args.eb_iter, label)

    print('\nOUT-OF-SAMPLE (holdout matches; unseen match deviations = 0)')
    dev_fits, metrics = {}, {}
    for label in tuned:
        family = {'linear': 'gaussian', 'poisson': 'poisson', 'hazard': 'binomial'}[label]
        y, y2 = (wkts, wkts) if family == 'binomial' else (runs, runs2)
        lam, phi = tuned[label]
        dev_fits[label] = fit_glm(design, n * dev_w, y * dev_w, y2 * dev_w, family, penalty_vector(design, lam), phi)
        tn, ty, ty2 = n[test], y[test], y2[test]
        metrics[label] = holdout_metrics(family, tn, ty, ty2, predict(dev_fits[label], test))
        const = (y * dev_w).sum() / (n * dev_w).sum()
        c_eta = np.full(test.sum(), link(family, const))
        print(f'  {label:8} model: {fmt_metrics(metrics[label])}')
        print(f'  {label:8} const: {fmt_metrics(holdout_metrics(family, tn, ty, ty2, c_eta))}')
    candidates = [k for k in ('linear', 'poisson') if k in metrics and metrics[k]['negative'] == 0]
    scoring = min(candidates or [k for k in ('poisson', 'linear') if k in metrics],
                  key=lambda k: (metrics[k]['calib_mean'], metrics[k]['rmse']))
    print(f'Scoring model chosen: {scoring} (best held-out calibration among models without negative predictions).')
    s_family = 'gaussian' if scoring == 'linear' else 'poisson'

    print('\nPENALTY SENSITIVITY (development fit -> holdout; multipliers on EB precisions)')
    for label, family, y, y2 in [(scoring, s_family, runs, runs2), ('hazard', 'binomial', wkts, wkts)]:
        lam, phi = tuned[label]
        key = 'logloss' if family == 'binomial' else 'rmse'
        base = metrics[label][key]
        line = []
        for name, groups, mult in [('players x0.5', PLAYER_GROUPS, .5), ('players x2', PLAYER_GROUPS, 2.),
                                   ('conditions x0.5', CONDITION_GROUPS, .5), ('conditions x2', CONDITION_GROUPS, 2.),
                                   ('no pace/spin', ('style_host',), None)]:
            over = {g: (lam[g] * mult if mult else 1e10) for g in groups if g in lam}
            pen = penalty_vector(design, lam, over)
            if mult is None:
                pen[design.blocks['style_inn']] = 1e10
            fit = fit_glm(design, n * dev_w, y * dev_w, y2 * dev_w, family, pen, phi, warm=dev_fits[label])
            value = holdout_metrics(family, n[test], y[test], y2[test], predict(fit, test))[key]
            line.append(f'{name} {value - base:+.2e}')
        print(f'  {label:8} {key} at EB = {base:.7f}; change: ' + '; '.join(line))
    print('  (positive change = worse than the EB penalties)')

    print('\nFINAL FITS (all matches, EB penalties from development matches)', flush=True)
    fit_s = fit_glm(design, n, runs, runs2, s_family, penalty_vector(design, tuned[scoring][0]), tuned[scoring][1])
    fit_h = fit_glm(design, n, wkts, wkts, 'binomial', penalty_vector(design, tuned['hazard'][0]), 1.)
    print(f'  scoring: {fit_s.iterations} iterations, scaled gradient {fit_s.grad_max:.1e}; '
          f'hazard: {fit_h.iterations} iterations, scaled gradient {fit_h.grad_max:.1e}')
    caches = (contributions(fit_s, design), contributions(fit_h, design))
    rated = ratings(fit_s, fit_h, design, n, nb_rate, caches)
    exposure = np.asarray(design.X.T @ n).ravel()
    for role in ('bat', 'bowl'):
        rated[role]['balls'] = exposure[design.blocks[role]]
    print(f'Reference (average player) True Avg: batting {rated["bat"]["ref"]:.2f}, bowling {rated["bowl"]["ref"]:.2f}. '
          f'Raw corpus: batting {sum(s["runs"] for s in data.batting.values())/sum(s.get("outs", 0) for s in data.batting.values()):.2f}, '
          f'bowling {sum(s["runs"] for s in data.bowling.values())/sum(s.get("outs", 0) for s in data.bowling.values()):.2f} (includes extras).')
    era = fit_s.coef(design.era)[design.era], fit_h.coef(design.era)[design.era]
    years = design.levels['era']
    print('Era (vs first year, link scale) scoring/hazard: ' + ', '.join(
        f'{y}:{a:+.3f}/{b:+.3f}' for y, a, b in zip(years, *era) if y % 3 == 0 or y == years[-1]))
    print(f'Home advantage (link scale): scoring {fit_s.coef(design.era)[design.blocks["home"]][0]:+.4f}, '
          f'hazard {fit_h.coef(design.era)[design.blocks["home"]][0]:+.4f} (batting side at home = +1).')

    print(f'\nLAPLACE POSTERIOR: {args.draws} joint draws per model from the exact penalised Hessian...', flush=True)
    t0 = time.perf_counter()
    A = coefficient_design(design)
    chol_s = posterior_cholesky(design, n, fit_s, penalty_vector(design, tuned[scoring][0]), A)
    chol_h = posterior_cholesky(design, n, fit_h, penalty_vector(design, tuned['hazard'][0]), A)
    del A
    draws = {role: np.empty((args.draws, len(design.levels[role]))) for role in ('bat', 'bowl')}
    for d, (ds, dh) in enumerate(zip(posterior_draws(fit_s, chol_s, args.draws, rng),
                                     posterior_draws(fit_h, chol_h, args.draws, rng))):
        r = ratings(ds, dh, design, n, nb_rate)
        for role in draws:
            draws[role][d] = r[role]['avg']
    del chol_s, chol_h
    print(f'  done in {time.perf_counter()-t0:.1f}s', flush=True)

    names = data.names
    tables = {}
    for role, raw in (('bat', data.batting), ('bowl', data.bowling)):
        rows = []
        R = rated[role]
        for i, pid in enumerate(design.levels[role]):
            lo, hi = np.percentile(draws[role][:, i], [5, 95])
            rows.append(dict(id=pid, player=names[pid], aliases=sorted(data.aliases[pid]), balls=int(R['balls'][i]),
                             raw=raw_avg(raw[pid]), avg=R['avg'][i], lo=lo, hi=hi,
                             cons=lo if role == 'bat' else hi, a=R['a'][i], b=R['b'][i], main=R['main'][i],
                             raa=R['raa_ball'][i] * R['balls'][i], level=i))
        tables[role] = rows

    print('\nERA-LEAK CHECK: context faced, as its effect on the raw average (runs).')
    print('Positive = context inflated the raw average (easier batting / harder bowling); True Avg removes it.')
    for role, spot in (('bowl', LEAK_BOWL), ('bat', LEAK_BAT)):
        lookup = {a: r for r in tables[role] for a in r['aliases']}
        print(f'{"Player":17} {"RawAvg":>7} {"TrueAvg":>7} ' + ' '.join(f'{p:>10}' for p in
              ['Opponents', 'Match dev', 'Era', 'Venue+host', 'Home', 'Pace/spin', 'Phase']))
        for name in spot:
            if name not in lookup:
                print(f'{name}: absent')
                continue
            r = lookup[name]
            d = decompose(fit_s, fit_h, design, n, rated, nb_rate, role, r['level'], caches)
            print(f'{name:17} {r["raw"]:7.2f} {r["avg"]:7.2f} ' + ' '.join(f'{v:+10.2f}' for v in d.values()))
        print()

    for role, title, minimum in (('bat', 'BATTERS', args.min_bat_balls), ('bowl', 'BOWLERS', args.min_bowl_balls)):
        eligible = [r for r in tables[role] if r['balls'] >= minimum]
        eligible.sort(key=lambda r: -r['cons'] if role == 'bat' else r['cons'])
        print_rank_table(f'TOP {args.top} {title} by conservative bound (at least {minimum:,} legal balls)',
                         eligible[:args.top], role)
    for role, spot in (('bat', SPOT_BAT), ('bowl', SPOT_BOWL)):
        lookup = {a: r for r in tables[role] for a in r['aliases']}
        print_rank_table('SPOT CHECK: ' + role.upper(), [lookup[x] for x in spot if x in lookup], role)
        for x in spot:
            if x not in lookup:
                print(f'{x}: absent from raw archive')
    print('\nNotes: intervals are 5th-95th percentiles of Laplace posterior draws (penalties fixed at their EB '
          'values). Bowling Raw Avg includes extras conceded; True Avg uses runs off the bat only. '
          'Archive starts 2001: earlier careers are partial.')
    if args.no_export:
        print(f'Runtime: {time.perf_counter()-start:.1f}s. Nothing written.', flush=True)
        return
    export(args.out, tables, rated, args.export_min_balls, data, design, tuned, scoring, metrics, args.draws)
    print(f'Runtime: {time.perf_counter()-start:.1f}s.', flush=True)


def export(path, tables, rated, min_balls, data, design, tuned, scoring, metrics, draws):
    """Write {rows, meta} in the repo's data-file convention."""
    def r2(x):
        return None if x is None or not np.isfinite(x) else round(float(x), 2)

    rows = []
    for role in ('bat', 'bowl'):
        a, b, main_key = ('surv_plus', 'score_plus', 'true_bat_plus') if role == 'bat' else \
            ('wkts_plus', 'econ_plus', 'true_bowl_plus')
        for r in sorted(tables[role], key=lambda r: -r['cons'] if role == 'bat' else r['cons']):
            if r['balls'] < min_balls:
                continue
            rows.append({'role': role, 'id': r['id'], 'name': r['player'], 'balls': r['balls'],
                         'raw_avg': r2(r['raw']), 'true_avg': r2(r['avg']), 'ci_low': r2(r['lo']),
                         'ci_high': r2(r['hi']), 'conservative': r2(r['cons']), main_key: round(float(r['main']), 1),
                         a: round(float(r['a']), 1), b: round(float(r['b']), 1),
                         'career_true_raa': round(float(r['raa']), 1)})
    first, last = min(data.dates), max(data.dates)
    meta = [dict(label='ridge_model.py', value=Path(__file__).read_text(encoding='utf-8'), type='code', lang='python'),
            dict(label='Input', value=f"Cricsheet ball-by-ball men's Tests, {data.audit['matches']} matches, "
                                      f'{first} to {last}; {int(data.audit["legal_balls"]):,} legal balls'),
            dict(label='Reference', value=f'Average player True Avg: batting {rated["bat"]["ref"]:.2f}, '
                                          f'bowling {rated["bowl"]["ref"]:.2f}',
                 bat_ref=r2(rated['bat']['ref']), bowl_ref=r2(rated['bowl']['ref'])),
            dict(label='Models', value=f'Scoring: {scoring} (holdout calibration {metrics[scoring]["calib_mean"]:.2%}); '
                                       f'dismissal: logistic (holdout log-loss {metrics["hazard"]["logloss"]:.5f})'),
            dict(label='Prior SDs (link scale)', value='; '.join(
                f'{label}: ' + ', '.join(f'{g} {lam[g] ** -.5:.4f}' for g in lam)
                for label, (lam, _) in tuned.items() if label in (scoring, 'hazard'))),
            dict(label='Intervals', value=f'90% Laplace posterior intervals from {draws} joint draws; '
                                          'Conservative = lower bound (batting) or upper bound (bowling)'),
            dict(label='Qualification', value=f'At least {min_balls:,} legal balls')]
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as out:
        json.dump(dict(rows=rows, meta=meta), out, separators=(',', ':'))
    print(f'Wrote {path} ({sum(r["role"] == "bat" for r in rows)} batters, '
          f'{sum(r["role"] == "bowl" for r in rows)} bowlers).', flush=True)


if __name__ == '__main__':
    main()
