"""Win Probability Added (WPA) for white-ball cricket: IPL, men's T20Is and ODIs between full members and in men's World Cups.

    python scripts/wb_wpa.py [--raw raw] [--formats IPL T20I ODI] [--top 15]
    python scripts/wb_wpa.py --no-check --export data/white-ball

Reads the Cricsheet ZIPs with the match filters of parse_wb.py / wb_model.py, fits one win probability (WP) model per
format and prints its held-out calibration and the biggest single-match WPA. With --export it also appends a `wpa`
column (percentage points, 1 decimal; null for a no-result) and a `v_gt` column to the bat and bowl rows of
wb_ml_<fmt>.json. Run that after every wb_model.py rebuild, from the same ZIPs.

The model, per format
  par       typical first-innings total for the match: the season's other matches plus a shrunk venue effect.
  mu(b, w)  runs (extras included) a side adds from b legal balls with w wickets in hand; a non-negative least squares
            fit on monotone bases, so it can only rise with balls and wickets.
  chase     logistic in monotone transforms of (runs needed, balls left, wickets in hand), every slope >= 0, so WP
            strictly falls with runs needed and cannot fall with balls or wickets. Runs needed are scaled by par.
  setting   the chase model averaged over the final total still possible, runs so far + X, X ~ Normal(mu, sd), with
            sd widened by one fitted factor. The two innings therefore agree exactly at the break.

Credit
  Every delivery moves WP by d = WP after - WP before, for the batting side. The striker gets d on balls faced; a run-out
  non-striker is charged the wicket's share. The bowler gets -d on every ball bowled, wides and no-balls included,
  except the share of a wicket that isn't the bowler's (run outs and the like), as in Runs Added.
  Leverage is the swing a typical ball would cause from that state, so it does not depend on what the player did.

Garbage time (`v_gt`, used only by the page's Balanced Match Impact)
  A chasing ball is confirmed garbage time when the chase was already decided and stayed decided to the end:
  WP before < 2% and WP never again reaches 10%, or WP before > 98% and WP never again drops below 90% (WP before and
  after every later ball of the innings, the result included). First-innings balls never are. Balanced uses
  live Runs Added = Runs Added - v_gt, where v_gt = (1 - GARBAGE_WEIGHT) x the Runs Added the player earned on those
  balls, batting or bowling; so garbage-time balls count 0.2x. Runs Added itself (`v`) and `wpa` are unchanged.
  Per-ball Runs Added is rebuilt here with wb_model.py's recipe and checked against each row's `v` before export.
"""
import argparse
import json
import pickle
import sys
from array import array
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import lsq_linear, nnls
from scipy.special import expit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packed  # noqa: E402
from cricsheet_io import FULL_MEMBERS, eligible, matches as read_matches  # noqa: F401

ZIPS = {'IPL': 'ipl_json.zip', 'T20I': 't20s_json.zip', 'ODI': 'odis_json.zip'}
BALLS = {'IPL': 120, 'T20I': 120, 'ODI': 300}
BOWLER_KINDS = {'bowled', 'caught', 'lbw', 'stumped', 'caught and bowled', 'hit wicket'}
NOT_OUT = {'retired hurt', 'retired not out'}
VENUE_PRIOR = 10.0                       # matches' worth of "no venue effect"
TAUS = (3.0, 8.0, 20.0, 45.0, 100.0, 300.0)
SPREADS = (1.0, 1.15, 1.3, 1.45, 1.6, 1.8, 2.0, 2.25)
GARBAGE_WEIGHT = 0.2                     # a confirmed garbage-time ball's share of Runs Added in Balanced
DEAD, DEAD_CEIL, LOCK, LOCK_FLOOR = 0.02, 0.10, 0.98, 0.90
RA_K = 150.0                             # wb_model.py's match-factor prior, in runs
RA_TOLERANCE = 0.05                      # largest gap allowed between rebuilt and exported Runs Added per row
NODES, WEIGHTS = np.polynomial.hermite_e.hermegauss(21)
WEIGHTS = WEIGHTS / WEIGHTS.sum()

INTS = ['m', 'inn', 'over', 'legal_before', 'length', 'score', 'wk_down', 'runs', 'r_bat', 'extras_bowl', 'legal', 'wide',
        'nw', 'nw_bowler', 'ns_out', 'striker', 'non_striker', 'bowler', 'bat_team', 'target', 'ra_len']


# ---------------------------------------------------------------- reading

def venue_key(venue):
    return (venue or 'Unknown').split(',')[0].strip()


def read_format(src, fmt):
    """Per-delivery arrays plus one record per match. Super overs are dropped."""
    cols = {c: array('i') for c in INTS}
    names, code, teams, tcode, matches = [], {}, [], {}, []

    def player(n):
        k = code.get(n)
        if k is None:
            k = code[n] = len(names)
            names.append(n)
        return k

    def team(n):
        k = tcode.get(n)
        if k is None:
            k = tcode[n] = len(teams)
            teams.append(n)
        return k

    for stem, d in read_matches(src):
        info = d['info']
        sides = info.get('teams', [])
        if info.get('gender') != 'male':
            continue
        if not eligible(info, fmt):
            continue
        if fmt != 'IPL' and info.get('match_type') != ('T20' if fmt == 'T20I' else 'ODI'):
            continue
        innings = [x for x in d.get('innings', []) if not x.get('super_over')][:2]
        if not innings:
            continue
        sched = info.get('overs') or (50 if fmt == 'ODI' else 20)
        bpo = info.get('balls_per_over', 6)
        full = min(int(round(sched * bpo)), BALLS[fmt])
        outcome = info.get('outcome', {})
        second = innings[1] if len(innings) > 1 else {}
        tgt = second.get('target', {})
        chase_len = min(int(round((tgt.get('overs') or sched) * bpo)), full)
        # innings length as parse_wb.py / wb_model.py take it (no first-innings rain cut), for rebuilding Runs Added
        ra_len = [int(round(sched * bpo)), int(round((tgt.get('overs') or sched) * bpo))]
        if fmt != 'ODI':
            ra_len = [min(x, 120) for x in ra_len]
        m = len(matches)
        rec = dict(mid=fmt + ':' + stem, date=str(info['dates'][0]), venue=venue_key(info.get('venue')),
                   teams=tuple(sides), winner=outcome.get('winner'), result=outcome.get('result'),
                   method=outcome.get('method'), full=full, chase_len=chase_len, first_total=None, first_balls=0,
                   first_wk=0, bat1=innings[0].get('team'), event=(info.get('event') or {}).get('name', ''))
        first_total = None
        for n, inn in enumerate(innings, 1):
            bat = inn['team']
            target = 0
            if n == 2:
                target = int(inn.get('target', {}).get('runs') or first_total + 1)
            score = down = legal_n = 0
            start = len(cols['m'])
            for ov in inn.get('overs', []):
                for dl in ov['deliveries']:
                    ex = dl.get('extras', {})
                    wide, nb = int('wides' in ex), int('noballs' in ex)
                    outs = [w for w in dl.get('wickets', []) if w['kind'] not in NOT_OUT]
                    bowlers_wk = sum(w['kind'] in BOWLER_KINDS for w in outs)
                    ns_out = int(any(w['player_out'] == dl['non_striker'] for w in outs)
                                 and not any(w['player_out'] == dl['batter'] for w in outs))
                    legal = int(not (wide or nb))
                    row = (m, n, ov['over'], legal_n, full if n == 1 else chase_len, score, down, dl['runs']['total'],
                           dl['runs']['batter'], dl['runs']['extras'] - ex.get('byes', 0) - ex.get('legbyes', 0), legal, wide, len(outs),
                           bowlers_wk, ns_out, player(dl['batter']), player(dl['non_striker']), player(dl['bowler']),
                           team(bat), target, ra_len[n - 1])
                    for c, v in zip(INTS, row):
                        cols[c].append(int(v))
                    score += dl['runs']['total']
                    down += len(outs)
                    legal_n += legal
            if n == 1:
                first_total = score
                rec.update(first_total=score, first_balls=legal_n, first_wk=down)
                # a first innings cut short by rain had fewer balls than scheduled
                if (tgt.get('overs') or sched) < sched and down < 10 and legal_n < full:
                    for i in range(start, len(cols['m'])):
                        cols['length'][i] = legal_n
                    rec['full'] = legal_n
        matches.append(rec)
    a = {c: np.frombuffer(v, dtype=np.int32).astype(np.int64) for c, v in cols.items()}
    a['wk_in'] = np.clip(10 - a['wk_down'], 0, 10)
    a['balls_left'] = np.clip(a['length'] - a['legal_before'], 0, None)
    return a, pd.DataFrame(matches), names, teams


def clean_matches(M, fmt):
    """Full-length matches with a decided or tied result: the ones the model learns from."""
    full = M.method.isna() & (M.full == BALLS[fmt]) & (M.chase_len == BALLS[fmt])
    return (full & (M.winner.notna() | (M.result == 'tie'))).to_numpy()


def completed_first(M, fmt):
    return (M.method.isna() & (M.full == BALLS[fmt]) & ((M.first_balls >= BALLS[fmt]) | (M.first_wk >= 10))).to_numpy()


def match_par(M, fmt):
    """Typical first-innings total for each match, from other matches only: season level plus shrunk venue effect."""
    done = completed_first(M, fmt)
    year = M.date.str[:4].astype(int).to_numpy()
    tot = M.first_total.to_numpy(float)
    level = np.empty(len(M))
    for y in np.unique(year):
        for width in (0, 1, 2, 50):          # widen until there are enough matches
            pool = done & (np.abs(year - y) <= width)
            if pool.sum() >= 30:
                break
        for i in np.flatnonzero(year == y):
            own = pool[i]
            level[i] = (tot[pool].sum() - own * tot[i]) / (pool.sum() - own)
    resid = pd.Series(np.where(done, tot - level, 0.0))
    by = pd.DataFrame(dict(v=M.venue.to_numpy(), r=resid, n=done.astype(float))).groupby('v')[['r', 'n']].transform('sum')
    own_r = resid.to_numpy()
    effect = (by.r.to_numpy() - own_r) / (by.n.to_numpy() - done + VENUE_PRIOR)
    return level + effect


# ---------------------------------------------------------------- the model

class Resources:
    """mu(b, w) and its spread: runs still to come with b legal balls and w wickets in hand, at reference par."""

    def __init__(self, L, balls_left, wk_in, rest):
        d = pd.DataFrame(dict(b=balls_left, w=wk_in, y=rest))
        d = d[(d.b > 0) & (d.w > 0)]
        cell = d.groupby(['b', 'w']).y.agg(['mean', 'var', 'count']).reset_index()
        b, w, n = cell.b.to_numpy(float), cell.w.to_numpy(int), cell['count'].to_numpy(float)
        basis = self._basis(b, L)
        X = np.concatenate([basis * (w >= j)[:, None] for j in range(1, 11)], axis=1)
        sw = np.sqrt(n)
        coef, _ = nnls(X * sw[:, None], cell['mean'].to_numpy() * sw, maxiter=20000)
        # a small floor on every term keeps the surface strictly rising in balls and in wickets
        coef = coef.reshape(10, -1) + 1e-3
        grid_b = np.arange(L + 1, dtype=float)
        cum = np.cumsum(coef, axis=0)
        self.mu_grid = np.zeros((L + 1, 11))
        self.mu_grid[:, 1:] = self._basis(grid_b, L) @ cum.T
        self.L = L
        # spread: variance rises as a power of the mean
        use = cell['count'] >= 30
        mu = self.mu(b[use], w[use])
        v = np.maximum((cell['var'][use] + (cell['mean'][use] - mu) ** 2).to_numpy(), 0.25)
        A = np.column_stack([np.ones(use.sum()), np.log(mu + 1)])
        sw = np.sqrt(n[use.to_numpy()])
        self.var_coef = np.linalg.lstsq(A * sw[:, None], np.log(v) * sw, rcond=None)[0]

    @staticmethod
    def _basis(b, L):
        return np.column_stack([1 - np.exp(-b / t) for t in TAUS] + [b / L])

    def mu(self, balls_left, wk_in):
        return self.mu_grid[np.clip(np.asarray(balls_left).astype(int), 0, self.L), np.asarray(wk_in).astype(int)]

    def sd(self, mu):
        a, k = self.var_coef
        return np.where(mu > 0, np.sqrt(np.exp(a) * (mu + 1) ** k), 0.0)


def chase_features(res, need, balls_left, wk_in, shape):
    """Columns that each fall (weakly) as `need` rises and rise (weakly) with balls and wickets."""
    m0, k, a, chase_drag = shape
    # Chasing sides get less out of a long innings than sides setting a total, so a large mu is trimmed. The trim is a
    # function of mu alone and rises with it for any drag below 0.5, so balls and wickets stay monotone.
    mu = res.mu(balls_left, wk_in)
    mu = mu * (1 - chase_drag * mu / res.mu_grid[res.L, 10])
    need = np.asarray(need, float)
    z = (mu - need) / (mu + m0) ** k                 # 0 <= k <= 1 keeps this monotone in mu
    u = np.log((mu + a) / (need + a))
    rr = need / (np.asarray(balls_left, float) + 2)  # required runs per ball
    balls = np.asarray(balls_left, float)
    wk = np.asarray(wk_in, float)
    easy = [np.maximum(0, 1 - need / (c * balls + 1)) for c in (0.7, 1.2, 2.0)]     # finishes at a gentle rate
    return np.column_stack([np.ones(len(z)), z, np.tanh(z), np.tanh(3 * z), u, np.tanh(u), np.tanh(3 * u),
                            -rr, -np.log1p(rr), wk / 10, *easy,
                            np.log((balls + 1) / (need + 0.5)), -np.log(need + 0.5),
                            *[-need * np.exp(-balls / t) for t in (2.0, 6.0, 15.0)],     # runs matter more late
                            *[-np.maximum(0, need - c * balls) / np.sqrt(balls + 1) for c in (0.5, 1.0, 1.5, 2.0, 3.0)],
                            *[np.tanh((c * balls - need) / np.sqrt(balls + 1)) for c in (0.6, 1.0, 1.4, 1.8, 2.4)],
                            *[(mu - need) / (mu + m0) ** p for p in (0.0, 1.0)],
                            # wickets in hand matter more the longer there is left to bat
                            *[np.minimum(wk, c) / c * balls / res.L for c in (3, 6, 10)],
                            *[np.minimum(wk, c) / c * np.minimum(balls, 36) / 36 for c in (3, 6)]])


def fit_logistic(X, y, ridge=1e-6):
    """Logistic regression with a free intercept and every other coefficient >= 0, solved to the optimum: (coefficients, loss).

    Newton's method, each step a small least-squares problem under the same bounds. The features overlap so much that
    L-BFGS-B stalls short of the (unique) optimum, at a point that depends on the machine's rounding, which gave the same
    matches a different chase shape and WPA on different computers."""
    n, k = X.shape
    scale = np.maximum(X.std(axis=0), 1e-9)
    scale[0] = 1.0
    Z = X / scale
    penalty = np.full(k, ridge)
    penalty[0] = 0
    low = np.zeros(k)
    low[0] = -np.inf
    low[1] = 1e-3                                    # the z term stays on, so WP is strictly monotone

    def loss(beta):
        eta = Z @ beta
        return (np.logaddexp(0, eta) - y * eta).sum() / n + (penalty * beta ** 2).sum()

    beta = np.zeros(k)
    beta[1] = 0.5
    now = loss(beta)
    for _ in range(100):
        p = expit(Z @ beta)
        g = Z.T @ (p - y) / n + 2 * penalty * beta
        free = (beta > low) | (g < 0)                # a coefficient held at its bound may keep a positive slope
        if np.abs(g[free]).max() < 1e-10:
            break
        H = (Z * (p * (1 - p))[:, None]).T @ Z / n + np.diag(2 * penalty + 1e-14)
        R = np.linalg.cholesky(H).T
        step = lsq_linear(R, -np.linalg.solve(R.T, g), (np.minimum(low - beta, 0), np.inf), method='bvls', tol=1e-14).x
        size = 1.0
        while size > 1e-8:
            trial = np.maximum(beta + size * step, low)
            after = loss(trial)
            if after <= now + 1e-4 * size * min(g @ step, 0) + 1e-15:
                break
            size /= 2
        else:
            raise RuntimeError('fit_logistic: no downhill step')
        beta, now = trial, after
    else:
        raise RuntimeError(f'fit_logistic did not converge (slope {np.abs(g[free]).max():.1e})')
    return beta / scale, now


class WinModel:
    def __init__(self, L, a, M, par, par_ref, train):
        """Fit on the matches flagged in `train` (a boolean per match)."""
        self.L, self.par_ref = L, par_ref
        done = completed_first(M, M.mid.iloc[0].split(':')[0]) & train
        first = (a['inn'] == 1) & done[a['m']]
        rest = M.first_total.to_numpy(float)[a['m'][first]] - a['score'][first]
        scale = par_ref / par[a['m'][first]]
        self.res = Resources(L, a['balls_left'][first], a['wk_in'][first], rest * scale)

        clean = clean_matches(M, M.mid.iloc[0].split(':')[0]) & train
        second = (a['inn'] == 2) & clean[a['m']] & (a['balls_left'] > 0) & (a['wk_in'] > 0)
        need = (a['target'][second] - a['score'][second]) * par_ref / par[a['m'][second]]
        second_idx = np.flatnonzero(second)[need > 0]
        need = need[need > 0]
        y = outcome_for(a, M, second_idx)
        bl, wk = a['balls_left'][second_idx], a['wk_in'][second_idx]
        def score(shape):
            return fit_logistic(chase_features(self.res, need[::4], bl[::4], wk[::4], shape), y[::4])[1]

        m0, k, al, _ = min([(m0, k, al, 0.05) for m0 in (3.0, 10.0) for k in (0.5, 0.7, 0.9) for al in (5.0, 20.0)],
                           key=score)
        self.shape = min([(m0, k, al, c) for c in (0.0, 0.05, 0.1, 0.15, 0.2)], key=score)
        self.beta, _ = fit_logistic(chase_features(self.res, need, bl, wk, self.shape), y)
        # chance of the chasing side at the start, tabulated so the setting innings can average over it
        self.start_need = np.linspace(0, 700 if L == 300 else 450, 2801)
        full = np.full(len(self.start_need), L)
        self.start_wp = expit(chase_features(self.res, self.start_need, full, np.full(len(full), 10), self.shape) @ self.beta)
        # how wide the range of final totals really is, pitch uncertainty included: fitted on first innings balls
        i = np.flatnonzero((a['inn'] == 1) & clean[a['m']] & (a['balls_left'] > 0) & (a['wk_in'] > 0))[::5]
        y1 = outcome_for(a, M, i)
        losses = []
        for spread in SPREADS:
            self.spread = spread
            q = np.clip(self.setting(a['score'][i], a['balls_left'][i], a['wk_in'][i], par[a['m'][i]]), 1e-6, 1 - 1e-6)
            losses.append(-(y1 * np.log(q) + (1 - y1) * np.log(1 - q)).mean())
        self.spread = SPREADS[int(np.argmin(losses))]

    def chase(self, need, balls_left, wk_in, par):
        """P(chasing side wins). `need` <= 0 is a win; out of balls or wickets is a loss, or half for a tie."""
        need = np.asarray(need, float)
        balls_left, wk_in = np.asarray(balls_left), np.asarray(wk_in)
        out = np.empty(len(need))
        won = need <= 0
        over = ~won & ((balls_left <= 0) | (wk_in <= 0))
        live = ~won & ~over
        out[won] = 1.0
        out[over] = np.where(need[over] == 1, 0.5, 0.0)
        scaled = need[live] * self.par_ref / np.asarray(par, float)[live]
        out[live] = expit(chase_features(self.res, scaled, balls_left[live], wk_in[live], self.shape) @ self.beta)
        return out

    def setting(self, score, balls_left, wk_in, par):
        """P(side batting first wins)."""
        score, par = np.asarray(score, float), np.asarray(par, float)
        alive = (np.asarray(balls_left) > 0) & (np.asarray(wk_in) > 0)
        mu = np.where(alive, self.res.mu(balls_left, wk_in), 0.0)
        sd = self.res.sd(mu) * self.spread
        scale = par / self.par_ref
        out = np.zeros(len(score))
        for node, weight in zip(NODES, WEIGHTS):
            final = score + np.maximum(mu + node * sd, 0) * scale
            out += weight * (1 - np.interp((final + 1) / scale, self.start_need, self.start_wp))
        return out


def outcome_for(a, M, idx):
    """1 if the side batting on this ball won the match, 0.5 for a tie, else 0."""
    winner = M.winner.to_numpy()[a['m'][idx]]
    tie = (M.result == 'tie').to_numpy()[a['m'][idx]]
    chaser = np.array([t[1] if t[0] == b else t[0] for t, b in zip(M.teams, M.bat1)], dtype=object)
    team = np.where(a['inn'][idx] == 1, M.bat1.to_numpy()[a['m'][idx]], chaser[a['m'][idx]])
    return np.where(tie, 0.5, (winner == team).astype(float))


# ---------------------------------------------------------------- states and credit

def wp_of(model, a, par, idx, score_add, balls_used, wk_lost):
    """Batting side's WP after `score_add` runs, `balls_used` balls and `wk_lost` wickets from the state before idx."""
    score = a['score'][idx] + score_add
    bl = np.maximum(a['balls_left'][idx] - balls_used, 0)
    wk = np.maximum(a['wk_in'][idx] - wk_lost, 0)
    p = par[a['m'][idx]]
    first = a['inn'][idx] == 1
    out = np.empty(len(idx))
    if first.any():
        out[first] = model.setting(score[first], bl[first], wk[first], p[first])
        end = first & ((bl <= 0) | (wk <= 0))        # innings over: exactly the chase from here
        out[end] = 1 - model.chase(score[end] + 1, np.full(end.sum(), model.L), np.full(end.sum(), 10), p[end])
    s = ~first
    if s.any():
        out[s] = model.chase(a['target'][idx][s] - score[s], bl[s], wk[s], p[s])
    return out


def typical_balls(a):
    """Outcome shares of a legal ball by phase: (runs, wicket, probability)."""
    out = {}
    legal = a['legal'] == 1
    third = np.minimum(a['legal_before'] * 3 // np.maximum(a['length'], 1), 2)
    for ph in range(3):
        d = pd.DataFrame(dict(r=np.minimum(a['runs'][legal & (third == ph)], 6),
                              w=np.minimum(a['nw'][legal & (third == ph)], 1)))
        share = d.value_counts(normalize=True)
        out[ph] = [(int(r), int(w), float(p)) for (r, w), p in share.items() if p >= 0.002]
    return out, third


def ball_values(model, a, par, chunk=100_000):
    """WP before and after every delivery, the wicket's share of the move, and the state's leverage."""
    n = len(a['m'])
    before, after, wicket, lev = (np.empty(n) for _ in range(4))
    outcomes, third = typical_balls(a)
    for lo in range(0, n, chunk):
        idx = np.arange(lo, min(lo + chunk, n))
        zero = np.zeros(len(idx), int)
        before[idx] = wp_of(model, a, par, idx, zero, zero, zero)
        after[idx] = wp_of(model, a, par, idx, a['runs'][idx], a['legal'][idx], a['nw'][idx])
        wicket[idx] = 0.0
        w = idx[a['nw'][idx] > 0]
        if len(w):
            wicket[w] = after[w] - wp_of(model, a, par, w, a['runs'][w], a['legal'][w], np.zeros(len(w), int))
        for ph, shares in outcomes.items():
            g = idx[third[idx] == ph]
            total = np.zeros(len(g))
            weight = sum(p for _, _, p in shares)
            for r, wk, p in shares:
                fill = np.full(len(g), 1)
                total += p * np.abs(wp_of(model, a, par, g, r * fill, fill, wk * fill) - before[g])
            lev[g] = total / weight
    return before, after, wicket, lev


def credit(a, before, after, wicket, lev):
    """Per player-match batting and bowling WPA, in percentage points."""
    d = 100 * (after - before)
    w = 100 * wicket
    faced = (a['wide'] == 0).astype(int)
    ns = a['ns_out'] == 1
    bat = pd.DataFrame(dict(m=a['m'], p=a['striker'], team=a['bat_team'], v=np.where(ns, d - w, d) * 1.0, n=faced,
                            lev=100 * lev * faced, runs=a['r_bat'], out=((a['nw'] > 0) & ~ns).astype(int)))
    bat.loc[bat.n == 0, 'v'] = 0.0                   # wides are the bowler's business
    off = pd.DataFrame(dict(m=a['m'][ns], p=a['non_striker'][ns], team=a['bat_team'][ns], v=w[ns], n=0, lev=0.0,
                            runs=0, out=1))
    bat = pd.concat([bat, off]).groupby(['m', 'p', 'team'], as_index=False).sum()
    others = np.where(a['nw'] > a['nw_bowler'], w, 0.0)      # run outs and the like are not the bowler's
    bowl = pd.DataFrame(dict(m=a['m'], p=a['bowler'], v=-(d - others), n=1, balls=a['legal'], lev=100 * lev,
                             conc=a['r_bat'] + a['extras_bowl'], wk=a['nw_bowler']))
    bowl = bowl.groupby(['m', 'p'], as_index=False).sum()
    return bat, bowl


def player_matches(bat, bowl):
    t = bat.rename(columns={'v': 'bat', 'n': 'bat_n', 'lev': 'bat_lev'}).merge(
        bowl.rename(columns={'v': 'bowl', 'n': 'bowl_n', 'lev': 'bowl_lev'}), on=['m', 'p'], how='outer')
    for c in ['bat', 'bat_n', 'bat_lev', 'bowl', 'bowl_n', 'bowl_lev']:
        t[c] = t[c].fillna(0.0)
    t['wpa'] = t.bat + t.bowl
    t['avg_leverage'] = (t.bat_lev + t.bowl_lev) / np.maximum(t.bat_n + t.bowl_n, 1)
    return t


# ---------------------------------------------------------------- Runs Added per ball and garbage time

def runs_added(a, fmt):
    """Per-ball Runs Added, rebuilt with wb_model.py's recipe (run expectancy, leave-one-out match factor, centring by
    phase): the striker's value, the run-out non-striker's, and the bowler's. Summed per player-match it matches `v`."""
    from scipy.optimize import curve_fit
    L = BALLS[fmt]
    key = a['m'] * 2 + a['inn'] - 1
    nw = a['nw']
    w_before = np.minimum(a['wk_down'], 9)
    w_after = np.minimum(w_before + nw, 10)
    b_before = np.maximum(a['ra_len'] - a['legal_before'], 0)
    b_after = np.maximum(b_before - a['legal'], 0)
    r_bat = a['r_bat']
    # run expectancy, fitted to completed first innings: Z * (1 - exp(-b / T)) per wickets-down count
    n_key = int(key.max()) + 1
    used = np.bincount(key, a['legal'], n_key)
    down = np.bincount(key, nw, n_key)
    total = np.bincount(key, r_bat, n_key)
    length = np.zeros(n_key)
    length[key] = a['ra_len']
    done = (np.arange(n_key) % 2 == 0) & ((down >= 10) | (used >= length))
    r_rem = total[key] - pd.Series(r_bat).groupby(key).cumsum().to_numpy() + r_bat
    fit = done[key] & (a['legal'] == 1)
    cnt = pd.DataFrame(dict(b_before=b_before[fit], w_before=w_before[fit], r_rem=r_rem[fit])).groupby(
        ['b_before', 'w_before']).r_rem.agg(['mean', 'count']).reset_index()
    grid = np.zeros((L + 1, 11))
    bs = np.arange(L + 1)
    for ww in range(10):
        c = cnt[(cnt.w_before == ww) & (cnt['count'] >= 15) & (cnt.b_before <= L)]
        f = lambda x, Z, T: Z * (1 - np.exp(-x / T))
        Z0 = max(c['mean'].max(), 1) * 1.3 if len(c) else 10
        try:
            (Z, T), _ = curve_fit(f, c.b_before, c['mean'], p0=[Z0, L], sigma=1 / np.sqrt(c['count']),
                                  bounds=([1, 5], [2000, 5000]), maxfev=20000)
        except Exception:
            Z, T = grid[L, ww - 1] * 0.7 if ww else 100, L
        grid[:, ww] = f(bs, Z, T)
    for ww in range(1, 10):
        grid[:, ww] = np.minimum(grid[:, ww], grid[:, ww - 1])
    grid[:, 10] = 0
    grid[0, :] = 0
    E = lambda bb, ww: grid[np.clip(bb, 0, L), ww]
    e_before, e_after, e_nowkt = E(b_before, w_before), E(b_after, w_after), E(b_after, w_before)
    xr = e_before - e_after
    # match conditions factor, leaving out the player being valued
    A = np.bincount(a['m'], r_bat)
    X = np.bincount(a['m'], xr)

    def loo(who):
        g = pd.DataFrame(dict(p=who, m=a['m'], r=r_bat, x=xr)).groupby(['p', 'm'])[['r', 'x']].transform('sum')
        return ((A[a['m']] - g.r + RA_K) / (X[a['m']] - g.x + RA_K)).to_numpy()
    m_bat, m_bowl = loo(a['striker']), loo(a['bowler'])
    d_nowkt, d_wkt = e_nowkt - e_before, e_after - e_nowkt
    ns = a['ns_out'] == 1
    striker_out = (nw > 0) & ~ns
    v_bat = r_bat + m_bat * d_nowkt + np.where(striker_out, m_bat * d_wkt, 0.0)
    v_ns = np.where(ns, m_bat * d_wkt, 0.0)
    v_bowl = -(r_bat + m_bowl * d_nowkt) - np.where(a['nw_bowler'] > 0, m_bowl * d_wkt, 0.0) - a['extras_bowl']
    # centre per phase, so 0 = an average batter or bowler
    cuts = (9, 39) if fmt == 'ODI' else (5, 14)
    phase = (a['over'] > cuts[0]).astype(int) + (a['over'] > cuts[1])
    faced = (a['wide'] == 0).astype(float)
    for ph in range(3):
        s = phase == ph
        v_bat[s] -= faced[s] * (v_bat[s].sum() + v_ns[s].sum()) / max(faced[s].sum(), 1)
        v_bowl[s] -= a['legal'][s] * v_bowl[s].sum() / max(a['legal'][s].sum(), 1)
    return v_bat, v_ns, v_bowl


def garbage_time(a, before, after):
    """True for a chasing ball in confirmed garbage time: the chase was already decided and stayed decided."""
    key = (a['m'] * 2 + a['inn'])[::-1]
    hi = pd.Series(np.maximum(before, after)[::-1]).groupby(key, sort=False).cummax().to_numpy()[::-1]
    lo = pd.Series(np.minimum(before, after)[::-1]).groupby(key, sort=False).cummin().to_numpy()[::-1]
    dead = (before < DEAD) & (hi < DEAD_CEIL)
    lock = (before > LOCK) & (lo > LOCK_FLOOR)
    return (a['inn'] == 2) & (dead | lock)


def garbage_cut(a, v_bat, v_ns, v_bowl, garbage):
    """Per player-match: Runs Added (rebuilt) and the part Balanced takes off for garbage time, batting and bowling."""
    cut = 1 - GARBAGE_WEIGHT
    ns = a['ns_out'] == 1
    bat = pd.DataFrame(dict(m=np.concatenate([a['m'], a['m'][ns]]), p=np.concatenate([a['striker'], a['non_striker'][ns]]),
                            v=np.concatenate([v_bat, v_ns[ns]]),
                            gt=cut * np.concatenate([v_bat * garbage, (v_ns * garbage)[ns]])))
    bowl = pd.DataFrame(dict(m=a['m'], p=a['bowler'], v=v_bowl, gt=cut * v_bowl * garbage))
    bat = bat.groupby(['m', 'p'])[['v', 'gt']].sum()
    bowl = bowl.groupby(['m', 'p'])[['v', 'gt']].sum()
    return bat, bowl


# ---------------------------------------------------------------- held-out checks

def predictions(model, a, M, par, test):
    """Batting-side WP before each legal ball of the test matches, against the result."""
    fmt = M.mid.iloc[0].split(':')[0]
    ok = clean_matches(M, fmt) & test
    idx = np.flatnonzero(ok[a['m']] & (a['legal'] == 1) & (a['balls_left'] > 0) & (a['wk_in'] > 0)
                         & ((a['inn'] == 1) | (a['target'] > a['score'])))
    zero = np.zeros(len(idx), int)
    p = wp_of(model, a, par, idx, zero, zero, zero)
    return pd.DataFrame(dict(p=p, y=outcome_for(a, M, idx), inn=a['inn'][idx], balls_left=a['balls_left'][idx],
                             m=a['m'][idx], start=a['legal_before'][idx] == 0))


def brier(d):
    return float(((d.p - d.y) ** 2).mean())


def log_loss(d):
    p = d.p.clip(1e-6, 1 - 1e-6)
    return float(-(d.y * np.log(p) + (1 - d.y) * np.log(1 - p)).mean())


def calibration(fmt, d, label):
    print(f'\n{fmt} held-out calibration, {label}')
    L = BALLS[fmt]
    for name, s in [('batting first', d[d.inn == 1]), ('chasing', d[d.inn == 2]),
                    ('chasing, last quarter', d[(d.inn == 2) & (d.balls_left <= L // 4)])]:
        base = float(((s.y.mean() - s.y) ** 2).mean())
        print(f'  {name:<22} Brier {brier(s):.4f} (no-skill {base:.4f})  log loss {log_loss(s):.4f}  '
              f'balls {len(s):,}  matches {s.m.nunique():,}')
    for inn, name in [(1, 'batting first'), (2, 'chasing')]:
        s = d[d.inn == inn]
        bins = np.minimum((s.p * 10).astype(int), 9)
        g = s.groupby(bins).agg(pred=('p', 'mean'), actual=('y', 'mean'), n=('y', 'size'))
        print(f'  {name} deciles (predicted -> actual %, balls):')
        for i, r in g.iterrows():
            print(f'    {10 * i:>3}-{10 * i + 10:<3} {100 * r.pred:5.1f} -> {100 * r.actual:5.1f}   {int(r.n):>7,}')


def cross_validate(L, a, M, par, par_ref, folds=5, seed=7):
    fold = np.random.default_rng(seed).integers(0, folds, len(M))
    parts = [predictions(WinModel(L, a, M, par, par_ref, fold != k), a, M, par, fold == k) for k in range(folds)]
    return pd.concat(parts, ignore_index=True)


def monotonicity_report(model, fmt):
    """Count violations on a dense grid of states."""
    L = model.L
    need = np.arange(1, 6 * 50 + 1 if L == 300 else 6 * 40 + 1)
    balls = np.arange(1, L + 1)
    wk = np.arange(1, 11)
    N, B, W = np.meshgrid(need, balls, wk, indexing='ij')
    par = np.full(N.size, model.par_ref)
    p = model.chase(N.ravel(), B.ravel(), W.ravel(), par).reshape(N.shape)
    bad = [int((np.diff(p, axis=0) > 0).sum()), int((np.diff(p, axis=1) < -1e-12).sum()),
           int((np.diff(p, axis=2) < -1e-12).sum())]
    print(f'{fmt} chase grid of {p.size:,} states: violations  runs needed {bad[0]}, balls left {bad[1]}, wickets {bad[2]}')
    score = np.arange(0, 451 if L == 300 else 281)
    S, B, W = np.meshgrid(score, balls[::5] if L == 300 else balls, wk, indexing='ij')
    q = model.setting(S.ravel(), B.ravel(), W.ravel(), np.full(S.size, model.par_ref)).reshape(S.shape)
    print(f'{fmt} setting grid of {q.size:,} states: violations  runs on the board {int((np.diff(q, axis=0) < -1e-12).sum())}, '
          f'wickets {int((np.diff(q, axis=2) < -1e-12).sum())} (largest {max(0.0, -float(np.diff(q, axis=2).min())):.4f})')


# ---------------------------------------------------------------- export

def add_wpa(doc, fmt, a, M, names, teams, t, gt):
    """Append `wpa` and `v_gt` to a wb_ml document in place. Its match index is the position in the sorted list of
    matches that have deliveries (wb_model.py). Every match and every row is checked against the ZIP before anything is
    changed, the rebuilt Runs Added included."""
    order = sorted(set(a['m'].tolist()), key=lambda m: M.mid.iat[m])
    stale = f'{fmt}: wb_ml_{fmt}.json and the ZIP disagree; rebuild it with wb_model.py from the same ZIPs. '
    if len(order) != len(doc['matches']):
        raise SystemExit(stale + f'{len(doc["matches"])} matches in the JSON, {len(order)} in the ZIP.')
    mc = {c: i for i, c in enumerate(doc['match_cols'])}
    for m, row in zip(order, doc['matches']):
        pair = {doc['teams'][row[mc['t1']]], doc['teams'][row[mc['t2']]]}
        if row[mc['date']] != M.date.iat[m] or pair != set(M.teams.iat[m]):
            raise SystemExit(stale + f'Match {M.mid.iat[m]} is {M.date.iat[m]} {M.teams.iat[m]}, the JSON has {row}.')

    faced = pd.DataFrame(dict(m=a['m'], p=a['striker'], runs=a['r_bat'], n=(a['wide'] == 0).astype(int)))
    faced = faced.groupby(['m', 'p'])[['runs', 'n']].sum()
    bowled = pd.DataFrame(dict(m=a['m'], p=a['bowler'], balls=a['legal'], conc=a['r_bat'] + a['extras_bowl']))
    bowled = bowled.groupby(['m', 'p'])[['balls', 'conc']].sum()
    code = {n: i for i, n in enumerate(names)}
    value = {(int(r.m), int(r.p)): (r.bat, r.bowl) for r in t.itertuples()}
    worst = 0.0
    for side, which, have, fields in [('bat', 0, faced, ('runs', 'balls')), ('bowl', 1, bowled, ('balls', 'conc'))]:
        cols = doc[side + '_cols']
        c = {name: i for i, name in enumerate(cols)}
        have = {k: (int(x), int(y)) for k, x, y in zip(have.index, have.iloc[:, 0], have.iloc[:, 1])}
        ra = gt[which]
        ra = {k: (float(v), float(g)) for k, v, g in zip(ra.index, ra['v'], ra['gt'])}
        out = []
        for row in doc[side]:
            row = row[:c['wpa']] if 'wpa' in c else row          # wpa and v_gt are always the last columns
            m, p = order[row[c['m']]], code.get(doc['players'][row[c['p']]])
            if (row[c[fields[0]]], row[c[fields[1]]]) != have.get((m, p), (0, 0)):
                raise SystemExit(stale + f'{side} row for {doc["players"][row[c["p"]]]} in {M.mid.iat[m]} does not match.')
            v = value.get((m, p))
            mine, cut = ra.get((m, p), (0.0, 0.0))
            worst = max(worst, abs(mine - row[c['v']]))
            if abs(mine - row[c['v']]) > RA_TOLERANCE:
                raise SystemExit(f'{fmt}: rebuilt Runs Added {mine:.3f} for {doc["players"][row[c["p"]]]} ({side}) in '
                                 f'{M.mid.iat[m]} differs from v = {row[c["v"]]}; wb_model.py and runs_added() disagree.')
            out.append(row + [None if v is None else round(float(v[which]), 1) + 0.0,   # + 0.0 turns -0.0 into 0.0
                              round(cut, 2) + 0.0])
        doc[side] = out
        del cols[c.get('wpa', len(cols)):]
        cols += ['wpa', 'v_gt']
    print(f'{fmt}: rebuilt Runs Added matches every row\'s v to within {worst:.4f}')
    return doc


def export(folder, fmt, a, M, names, teams, t, gt):
    path = Path(folder) / f'wb_ml_{fmt}.json'
    doc = add_wpa(packed.load(path), fmt, a, M, names, teams, t, gt)
    packed.save(path, doc)
    known = [r[-2] for r in doc['bat'] + doc['bowl'] if r[-2] is not None]
    cut = sum(r[-1] != 0 for r in doc['bat'] + doc['bowl'])
    print(f'{fmt}: wrote wpa and v_gt to {path}: {len(known):,} rows, {len(doc["bat"]) + len(doc["bowl"]) - len(known):,} '
          f'without a result, {cut:,} with a garbage-time cut')


# ---------------------------------------------------------------- printing

def describe(r):
    figs = []
    if not np.isnan(r.runs):
        figs.append(f"{int(r.runs)}{'' if r.out else '*'} ({int(r.bat_n)})")
    if not np.isnan(r.wk):
        figs.append(f'{int(r.wk)}/{int(r.conc)} ({int(r.balls) // 6}.{int(r.balls) % 6})')
    return ' & '.join(figs)


def outcome_word(m, own):
    if m.result == 'tie':
        return 'tie'
    if m.winner is None or pd.isna(m.winner):
        return 'n/r'
    return 'won' if m.winner == own else 'lost'


def table(rows, M, names, side, ranks=None):
    print(f"{'#':>5}  {'player':<18} {'WPA':>7} {'bat':>6} {'bowl':>6} {'lev':>5}  {'figures':<28} match")
    for i, r in enumerate(rows.itertuples(), 1):
        m = M.iloc[r.m]
        own = side[(r.m, r.p)]
        opp = next(t for t in m.teams if t != own)
        dls = ' DLS' if isinstance(m.method, str) else ''
        rank = ranks[i - 1] if ranks is not None else i
        print(f'{rank:>5}  {names[r.p]:<18} {r.wpa:+6.1f}% {r.bat:+6.1f} {r.bowl:+6.1f} {r.avg_leverage:5.1f}  '
              f'{describe(r):<28} {own} v {opp}, {m.venue}, {m.date} ({outcome_word(m, own)}{dls})')


def report(fmt, t, M, names, side, top):
    print(f'\n{fmt}: top {top} single-match WPA (percentage points of win probability)')
    table(t.nlargest(top, 'wpa'), M, names, side)
    if fmt == 'IPL' or 'V Kohli' not in names:
        return
    mine = t[t.p == names.index('V Kohli')].copy()
    mine['rank'] = mine.wpa.rank(ascending=False, method='min').astype(int)
    best = mine.nlargest(10, 'wpa')
    print(f'\n{fmt}: Virat Kohli, top 10 of {len(mine)} matches by WPA (# = rank within his own matches)')
    table(best, M, names, side, ranks=list(best['rank']))
    t_rank = t.wpa.rank(ascending=False, method='min')
    marks = {'ODI': [('2012-02-28', 'Hobart 133*')], 'T20I': [('2022-10-23', 'MCG 82*')]}.get(fmt, [])
    for date, label in marks:
        hit = mine[M.date.to_numpy()[mine.m.to_numpy()] == date]
        if len(hit):
            r = hit.iloc[0]
            print(f'\n  {label}: WPA {r.wpa:+.1f}%, leverage {r.avg_leverage:.1f}; rank {int(r["rank"])} of {len(mine)} '
                  f'for Kohli, {int(t_rank[hit.index[0]])} of {len(t):,} among all {fmt} player-matches')
    runs = mine.runs.fillna(0)
    hundreds = mine[runs >= 100].sort_values('wpa', ascending=False)
    print(f'\n  Kohli {fmt} hundreds by WPA:')
    table(hundreds, M, names, side, ranks=list(hundreds['rank']))


def run(raw, fmt, top, check=True):
    a, M, names, teams = read_format(Path(raw) / ZIPS[fmt], fmt)
    L = BALLS[fmt]
    par = match_par(M, fmt)
    par_ref = float(par.mean())
    clean = clean_matches(M, fmt)
    print(f'\n=== {fmt}: {len(M):,} matches ({clean.sum():,} used to fit), {len(a["m"]):,} deliveries, '
          f'{M.date.min()} to {M.date.max()}, mean par {par_ref:.0f} ===')
    everything = np.ones(len(M), bool)
    if check:
        calibration(fmt, cross_validate(L, a, M, par, par_ref), '5-fold by match')
        cut = f'{int(M.date.max()[:4]) - 2}-01-01'
        old = (M.date < cut).to_numpy()
        later = predictions(WinModel(L, a, M, par, par_ref, old), a, M, par, ~old)
        for inn, name in [(1, 'batting first'), (2, 'chasing')]:
            s = later[later.inn == inn]
            print(f'  fit before {cut}, test after: {name:<14} Brier {brier(s):.4f}  mean predicted '
                  f'{100 * s.p.mean():.1f}% v actual {100 * s.y.mean():.1f}%  ({s.m.nunique()} matches)')
    model = WinModel(L, a, M, par, par_ref, everything)
    monotonicity_report(model, fmt)
    print(f'{fmt}: chase shape (m0, k, a, early drag) {model.shape}, final-total spread x{model.spread}')
    before, after, wicket, lev = ball_values(model, a, par)
    bat, bowl = credit(a, before, after, wicket, lev)
    t = player_matches(bat, bowl)
    t = t[M.winner.notna().to_numpy()[t.m] | (M.result == 'tie').to_numpy()[t.m]].reset_index(drop=True)
    side = {}                                        # (match, player) -> the player's team
    for m, p, bt in zip(a['m'], a['bowler'], a['bat_team']):
        side[(int(m), int(p))] = next(x for x in M.teams.iat[m] if x != teams[bt])
    for key in ('striker', 'non_striker'):
        for m, p, bt in zip(a['m'], a[key], a['bat_team']):
            side[(int(m), int(p))] = teams[bt]
    chased = (a['inn'] == 2) & (a['legal'] == 1)
    print(f'{fmt}: mean WPA per player-match {t.wpa.mean():+.2f}, sd {t.wpa.std():.1f}; mean leverage '
          f'setting {100 * lev[a["inn"] == 1].mean():.2f}, chasing {100 * lev[chased].mean():.2f}')
    report(fmt, t, M, names, side, top)
    a['v_bat'], a['v_ns'], a['v_bowl'] = runs_added(a, fmt)
    a['garbage'] = garbage_time(a, before, after)
    a['wp_before'], a['wp_after'] = before, after
    g = a['garbage'][chased]
    print(f'{fmt}: garbage time {100 * g.mean():.1f}% of legal chasing balls, in '
          f'{len(np.unique(a["m"][a["garbage"]])):,} of {len(M):,} matches')
    gt = garbage_cut(a, a['v_bat'], a['v_ns'], a['v_bowl'], a['garbage'])
    return a, M, names, teams, t, gt


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--raw', default='raw', help='folder holding the Cricsheet ZIPs')
    ap.add_argument('--formats', nargs='+', default=list(ZIPS), choices=list(ZIPS))
    ap.add_argument('--top', type=int, default=15)
    ap.add_argument('--no-check', action='store_true', help='skip the held-out calibration')
    ap.add_argument('--export', metavar='DIR', help='folder holding wb_ml_<fmt>.json to append wpa to')
    ap.add_argument('--keep', type=Path, help="leave the IPL's win probabilities here, for ball_matches.py")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf-8')
    for fmt in args.formats:
        result = run(args.raw, fmt, args.top, check=not args.no_check)
        if args.keep and fmt == 'IPL':
            args.keep.write_bytes(pickle.dumps((result[0]['m'], result[1], result[0]['wp_before'], result[0]['wp_after'])))
        if args.export:
            export(args.export, fmt, *result)


if __name__ == '__main__':
    main()
