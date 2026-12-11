"""Read-only white-ball "True Talent" joint ridge (IPL; men's T20Is and ODIs between ICC full members).

Run: python scripts/wb_ridge_model.py [--formats IPL T20I ODI] [--raw-dir raw] [--cache-dir DIR] [--no-export]
Dependencies: numpy, scipy (Python >= 3.10). Reads raw/ipl_json.zip, t20s_json.zip, odis_json.zip and
data/bowler_styles.csv. Prints rankings and diagnostics, and writes data/white-ball/wb_ridge_<fmt>.json ({rows, meta}:
batters and bowlers with at least 250 balls in T20 formats / 500 in ODIs, plus venue scoring effects in meta).
Each row also carries labels for the page's filters (teams, bat_role, bowl_style, bowl_type; see player_labels).
--meta-only refreshes just those labels in the existing files, without refitting. --cache-dir keeps a parse cache.

Target (one Gaussian ridge per format, exact grouped sufficient statistics, sample weight = balls):
  Runs Added per ball, from the contest between striker and bowler, using wb_model.py's run-expectancy grid
  E(balls left, wickets down) (same curve fit, same match filters):
      y = runs off the bat + [E(b', w) - E(b, w)] + [E(b', w+1) - E(b', w)] if the bowler took the wicket
  Unlike wb_model.py there is no match-conditions multiplier: the model estimates conditions itself.
  Rows are deliveries the batter faced (wides excluded, except a stumping off a wide). Two small per-player terms
  sit beside the joint model, each a normal-normal empirical-Bayes rate:
      batters: cost of non-bowler dismissals (run outs etc., striker or non-striker, charged to whoever is out);
      bowlers: wide and no-ball runs conceded.
  So bowlers never carry run outs and batters never carry wides.
Linear predictor:
  intercept + batter + lower-order mean + bowler + part-timer mean
  + match deviation + venue + season (random walk by year) + home advantage
  + innings (setting/chasing) x phase (PP/middle/death) x wickets down (0-2, 3-5, 6+)
  + spin-vs-pace x innings x phase + pace/spin x venue + pace/spin x match.
Prior precisions are empirical Bayes (MacKay fixed point, diagonal Hessian) on development matches, separately
for specialist batters (median position <= 7) vs lower order, frontline bowlers (>= 2 overs per T20 / 5 overs per
ODI appearance) vs part-timers, match, venue, season increments, pace/spin x venue and pace/spin x match;
then one multiplier for all player groups and one for all condition groups is chosen on held-out matches
(the diagonal-Hessian EB tends to under-shrink correlated condition effects).
Held-out checks: untouched matches (players, venues, seasons) and held-out deliveries inside known matches (the
only test that can reward match-level terms). A pace/spin x venue or x match term is kept only if it improves
its held-out error.
True RAA/100 balls: own coefficient (+ role mean, + the corpus mean of the bowler's pace/spin effect), centred so
0 = the ball-weighted average player of that role, plus the centred side term. Bowling is flipped: positive = runs
saved. The model is Gaussian, so the Laplace posterior is exact: match-level parameters are integrated out with a
block Schur complement and the remaining penalised Hessian is Cholesky-factored, giving each rating's posterior
SD including prior and covariance uncertainty (penalties fixed at their EB values). 90% CI = mean +/- 1.645 SD;
Proven Floor = lower bound.
Limitations: no ageing curve, no chase-pressure (required rate) term, individual run-out propensity is a
batter-only shrunk rate, venue names are normalised only for common renames.
"""

from __future__ import annotations

import argparse
from array import array
from collections import Counter, defaultdict
from dataclasses import dataclass, field
import json
from pathlib import Path
import sys
import time

import numpy as np
from scipy import sparse
from scipy.linalg import cholesky, solve_triangular
from scipy.optimize import curve_fit

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ridge_model import Fit, fit_glm, hessian_diag  # noqa: E402  (same exact grouped penalised GLM as Tests)
from venues import venue_side  # noqa: E402
from bowler_styles import SUBTYPE_FAMILY, load_styles, load_subtypes  # noqa: E402
from cricsheet_io import matches as read_matches  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
FULL = {'Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan',
        'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe'}
ARCHIVES = {'IPL': 'ipl_json.zip', 'T20I': 't20s_json.zip', 'ODI': 'odis_json.zip'}
BOWLER_OUTS = {'bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket'}
NOT_OUTS = {'retired hurt', 'retired not out'}
KNOWN_OUTS = BOWLER_OUTS | NOT_OUTS | {'run out', 'obstructing the field', 'retired out', 'timed out',
                                       'handled the ball', 'hit the ball twice'}
K_NONE, K_BOWLER, K_OTHER, K_RETIRED = 0, 1, 2, 3
INT_COLS = ('match', 'inn', 'over', 'legal_before', 'length', 'bat', 'ns', 'bowl', 'r_bat', 'pen_ex',
            'legal', 'wide', 'noball', 'o1', 'k1', 'o2', 'k2')
STYLE_CODE = {'Pace': 0, 'Spin': 1}
PHASES = ('PP', 'Mid', 'Death')
SPECIALIST_MAX_POSITION = 7
FRONTLINE_BALLS = {'IPL': 12, 'T20I': 12, 'ODI': 30}   # legal balls per appearance
MIN_BALLS = {'IPL': 500, 'T20I': 500, 'ODI': 1200}
FIXED_PENALTY = 1.0
OFF = 1e12
COLLAPSED = 1e6   # prior precision above this (SD < 0.1 runs/100 balls) = group shrunk to zero
RANDOM_GROUPS = ('bat_spec', 'bat_tail', 'bowl_front', 'bowl_part', 'match', 'venue', 'era',
                 'style_venue', 'style_match')
PLAYER_GROUPS = ('bat_spec', 'bat_tail', 'bowl_front', 'bowl_part')
CONDITION_GROUPS = ('match', 'venue', 'era', 'style_venue', 'style_match')
PM, CM = (.5, 1., 2.), (.5, 1., 2., 4.)   # CV multipliers on EB precisions: players, conditions
Z90 = 1.6448536269514722
SPOT = {
    'IPL': ['AB de Villiers', 'DA Warner', 'CH Gayle', 'V Kohli', 'SA Yadav', 'AD Russell', 'JJ Bumrah',
            'SP Narine', 'SL Malinga', 'Rashid Khan', 'YS Chahal'],
    'T20I': ['SA Yadav', 'V Kohli', 'JC Buttler', 'RG Sharma', 'JJ Bumrah', 'Rashid Khan', 'A Zampa'],
    'ODI': ['V Kohli', 'AB de Villiers', 'RG Sharma', 'MS Dhoni', 'JJ Bumrah', 'MA Starc', 'Mohammed Shami',
            'Kuldeep Yadav'],
}
COHORTS = {'IPL': [2008, 2013, 2018, 2023], 'T20I': [2005, 2013, 2018, 2023], 'ODI': [2002, 2009, 2015, 2021]}
VENUE_ALIASES = {
    'Punjab Cricket Association IS Bindra Stadium': 'Punjab Cricket Association Stadium',
    'Feroz Shah Kotla': 'Arun Jaitley Stadium',
    'Sardar Patel Stadium': 'Narendra Modi Stadium',
    'Sheikh Zayed Stadium': 'Zayed Cricket Stadium',
    'Dr Y S Rajasekhara Reddy ACA-VDCA Cricket Stadium': 'Dr YS Rajasekhara Reddy ACA-VDCA Cricket Stadium',
    'Maharashtra Cricket Association Stadium': 'MCA Stadium',
    'Subrata Roy Sahara Stadium': 'MCA Stadium',
    'Vidarbha Cricket Association Stadium': 'VCA Stadium',
    'Sydney Cricket Ground': 'SCG', 'Melbourne Cricket Ground': 'MCG',
}


# renamed IPL franchises are one team in the page's Team filter (Deccan Chargers and Sunrisers are different clubs)
TEAM_ALIASES = {
    'Delhi Daredevils': 'Delhi Capitals', 'Kings XI Punjab': 'Punjab Kings',
    'Royal Challengers Bangalore': 'Royal Challengers Bengaluru', 'Rising Pune Supergiants': 'Rising Pune Supergiant',
}
# batting-role buckets: highest position in each
BAT_ROLES = ((2, 'Opener (1–2)'), (4, 'Top order (3–4)'), (7, 'Middle / Finisher (5–7)'), (11, 'Lower order (8–11)'))


def norm_venue(venue):
    name = ' '.join((venue or 'Unknown').split(',')[0].replace('.', ' ').split())
    return VENUE_ALIASES.get(name, name)


def kind_code(kind):
    if kind in BOWLER_OUTS:
        return K_BOWLER
    if kind in NOT_OUTS:
        return K_RETIRED
    return K_OTHER


# ----------------------------------------------------------------------------- reading

@dataclass
class Balls:
    fmt: str
    cols: dict          # column -> int32 array, one entry per delivery in file order
    names: list         # player code -> display name (most common Cricsheet name)
    aliases: list       # player code -> all names seen
    ids: list           # player code -> Cricsheet registry id
    matches: list       # match code -> dict(id, date, year, venue, home=[inn1, inn2])
    positions: dict     # player code -> batting positions
    appearances: dict   # player code -> matches in the XI
    audit: dict
    teams: dict = field(default_factory=dict)   # player code -> {team: matches in the XI}

    def __getitem__(self, col):
        return self.cols[col]


def read_format(path, fmt):
    """Deliveries of one format with the filters of parse_wb.py (men; full members for T20I/ODI; no super overs)."""
    cols = {c: array('i') for c in INT_COLS}
    code_of, ids, name_count = {}, [], []
    matches, positions, appearances, audit = [], defaultdict(list), Counter(), Counter()
    played_for = defaultdict(Counter)
    for stem, d in read_matches(path):
        info = d['info']
        teams = info.get('teams', [])
        if (info.get('gender') != 'male' or len(teams) != 2
                or (fmt != 'IPL' and not (teams[0] in FULL and teams[1] in FULL))
                or (fmt == 'T20I' and info.get('match_type') != 'T20')
                or (fmt == 'ODI' and info.get('match_type') != 'ODI')):
            audit['excluded_matches'] += 1
            continue
        people = info.get('registry', {}).get('people', {})
        local = {}

        def pc(name):
            k = local.get(name)
            if k is None:
                ident = people.get(name) or 'name:' + name
                k = code_of.get(ident)
                if k is None:
                    k = code_of[ident] = len(ids)
                    ids.append(ident)
                    name_count.append(Counter())
                name_count[k][name] += 1
                local[name] = k
            return k

        m = len(matches)
        date = str(info['dates'][0])
        city = info.get('city') or ''
        venue = info.get('venue') or 'Unknown'
        place = city or venue
        sched = info.get('overs') or (50 if fmt == 'ODI' else 20)
        bpo = info.get('balls_per_over', 6)
        home = [0, 0]
        for side, plist in info.get('players', {}).items():
            for name in plist:
                k = pc(name)
                appearances[k] += 1
                played_for[k][TEAM_ALIASES.get(side, side)] += 1
        inn_no = 0
        for inn in d.get('innings', []):
            if inn.get('super_over'):
                continue
            inn_no += 1
            if inn_no > 2:
                break
            team = inn.get('team')
            opp = teams[1] if team == teams[0] else teams[0]
            home[inn_no - 1] = {'home': 1, 'away': -1}.get(venue_side(fmt, team, opp, place), 0)
            length = int(round((inn.get('target', {}).get('overs') or sched) * bpo))
            if fmt != 'ODI':
                length = min(length, 120)
            order, legal_n = {}, 0
            for over in inn.get('overs', []):
                for dl in over['deliveries']:
                    bat, ns, bowl = pc(dl['batter']), pc(dl['non_striker']), pc(dl['bowler'])
                    order.setdefault(bat, len(order) + 1)
                    order.setdefault(ns, len(order) + 1)
                    ex = dl.get('extras', {})
                    wide, nb = int('wides' in ex), int('noballs' in ex)
                    legal = int(not (wide or nb))
                    wk = dl.get('wickets', [])
                    outs = [(pc(w['player_out']), kind_code(w['kind'])) for w in wk[:2]]
                    for w in wk:
                        audit['dismissal:' + w['kind']] += 1
                        audit['unknown_kinds'] += w['kind'] not in KNOWN_OUTS
                    outs += [(-1, K_NONE)] * (2 - len(outs))
                    row = (m, inn_no, over['over'], legal_n, length, bat, ns, bowl, dl['runs']['batter'],
                           ex.get('wides', 0) + ex.get('noballs', 0), legal, wide, nb,
                           outs[0][0], outs[0][1], outs[1][0], outs[1][1])
                    for c, v in zip(INT_COLS, row):
                        cols[c].append(v)
                    legal_n += legal
            for p, pos in order.items():
                positions[p].append(pos)
        matches.append(dict(id=stem, date=date, year=int(date[:4]), venue=norm_venue(venue), city=city, home=home))
        audit['matches'] += 1
    if not matches:
        raise ValueError(f'No {fmt} matches read from {path}')
    names = [c.most_common(1)[0][0] for c in name_count]
    return Balls(fmt, {c: np.frombuffer(v, dtype=np.int32).copy() for c, v in cols.items()}, names,
                 [sorted(c) for c in name_count], ids, matches, dict(positions), dict(appearances), dict(audit),
                 {k: dict(c) for k, c in played_for.items()})


def load_balls(path, fmt, cache_dir=None):
    """read_format with an optional cache keyed on the archive's size and modification time."""
    if cache_dir is None:
        return read_format(path, fmt)
    stat = Path(path).stat()
    tag = f'v3_{fmt}_{stat.st_size}_{int(stat.st_mtime)}'
    npz, meta = Path(cache_dir) / f'wb_ridge_{tag}.npz', Path(cache_dir) / f'wb_ridge_{tag}.json'
    if npz.exists() and meta.exists():
        with np.load(npz) as z:
            cols = {c: z[c] for c in INT_COLS}
        m = json.loads(meta.read_text(encoding='utf-8'))
        return Balls(fmt, cols, m['names'], m['aliases'], m['ids'], m['matches'],
                     {int(k): v for k, v in m['positions'].items()},
                     {int(k): v for k, v in m['appearances'].items()}, m['audit'],
                     {int(k): v for k, v in m['teams'].items()})
    B = read_format(path, fmt)
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    np.savez_compressed(npz, **B.cols)
    meta.write_text(json.dumps(dict(names=B.names, aliases=B.aliases, ids=B.ids, matches=B.matches,
                                    positions=B.positions, appearances=B.appearances, audit=B.audit,
                                    teams=B.teams)),
                    encoding='utf-8')
    return B


# ----------------------------------------------------------------------------- run expectancy and ball values

def innings_state(B):
    """Wickets down / balls left before and after each delivery (as wb_model.py)."""
    nw = (((B['o1'] >= 0) & (B['k1'] != K_RETIRED)).astype(np.int64)
          + ((B['o2'] >= 0) & (B['k2'] != K_RETIRED)).astype(np.int64))
    key = B['match'].astype(np.int64) * 2 + B['inn'] - 1
    start = np.r_[True, key[1:] != key[:-1]]
    inn_id = np.cumsum(start) - 1
    cum = np.cumsum(nw)
    before = cum - nw
    w_before = np.minimum(before - before[start][inn_id], 9)
    w_after = np.minimum(w_before + nw, 10)
    b_before = np.maximum(B['length'] - B['legal_before'], 0).astype(np.int64)
    b_after = np.maximum(b_before - B['legal'], 0)
    return dict(nw=nw, inn_id=inn_id, start=start, w_before=w_before, w_after=w_after,
                b_before=b_before, b_after=b_after)


def fit_expectancy(B, S=None):
    """wb_model.py's grid: per wickets-down count, E(b) = Z (1 - exp(-b / T)) fitted to complete first innings."""
    S = S or innings_state(B)
    L = 300 if B.fmt == 'ODI' else 120
    r = B['r_bat'].astype(float)
    tot = np.bincount(S['inn_id'], weights=r)
    cum = np.cumsum(r)
    bat_cum = cum - (cum - r)[S['start']][S['inn_id']]
    r_rem = tot[S['inn_id']] - bat_cum + r
    used = np.bincount(S['inn_id'], weights=B['legal'])
    wk = np.bincount(S['inn_id'], weights=S['nw'])
    first = B['inn'][S['start']] == 1
    length = B['length'][S['start']]
    complete = first & ((wk >= 10) | (used >= length))
    sel = complete[S['inn_id']] & (B['legal'] == 1) & (S['b_before'] <= L)
    bb, ww, rr = S['b_before'][sel], S['w_before'][sel], r_rem[sel]
    cell = bb * 11 + ww
    cnt = np.bincount(cell, minlength=(L + 1) * 11)
    sm = np.bincount(cell, weights=rr, minlength=(L + 1) * 11)
    grid = np.zeros((L + 1, 11))
    bs = np.arange(L + 1)

    def f(x, Z, T):
        return Z * (1 - np.exp(-x / T))

    for w in range(10):
        b_ok = np.flatnonzero(cnt[w::11] >= 15)
        mean = sm[w::11][b_ok] / np.maximum(cnt[w::11][b_ok], 1)
        Z0 = max(mean.max(), 1) * 1.3 if len(b_ok) else 10
        try:
            (Z, T), _ = curve_fit(f, b_ok, mean, p0=[Z0, L], sigma=1 / np.sqrt(cnt[w::11][b_ok]),
                                  bounds=([1, 5], [2000, 5000]), maxfev=20000)
        except Exception:
            Z, T = (grid[L, w - 1] * 0.7 if w else 100), L
        grid[:, w] = f(bs, Z, T)
    for w in range(1, 10):
        grid[:, w] = np.minimum(grid[:, w], grid[:, w - 1])
    grid[:, 10] = 0
    grid[0, :] = 0
    return grid


def ball_values(B, grid=None):
    """Per-delivery contest value (batter +, bowler -), side terms, phase and wickets-down bucket."""
    S = innings_state(B)
    grid = fit_expectancy(B, S) if grid is None else grid
    L = grid.shape[0] - 1

    def E(b, w):
        return grid[np.clip(b, 0, L), w]

    e_before = E(S['b_before'], S['w_before'])
    e_after_nowkt = E(S['b_after'], S['w_before'])
    d_ball = e_after_nowkt - e_before
    d_wkt = E(S['b_after'], S['w_after']) - e_after_nowkt
    bowler_wkt = B['k1'] == K_BOWLER
    contest = (B['wide'] == 0) | bowler_wkt
    y = B['r_bat'] + d_ball + np.where(bowler_wkt, d_wkt, 0.)
    other = np.where(B['k1'] == K_OTHER, B['o1'], np.where(B['k2'] == K_OTHER, B['o2'], -1))
    ro_player = np.where(bowler_wkt, -1, other)
    ro_cost = np.where(ro_player >= 0, d_wkt, 0.)
    over = B['over']
    cuts = (10, 40) if B.fmt == 'ODI' else (6, 15)
    phase = (over >= cuts[0]).astype(np.int64) + (over >= cuts[1])
    wb = (S['w_before'] >= 3).astype(np.int64) + (S['w_before'] >= 6)
    return dict(grid=grid, y=y, contest=contest, ro_player=ro_player, ro_cost=ro_cost,
                pen_ex=B['pen_ex'].astype(float), phase=phase, wb=wb)


# ----------------------------------------------------------------------------- grouping and design

@dataclass
class Groups:
    match: np.ndarray
    inn: np.ndarray
    phase: np.ndarray
    wb: np.ndarray
    bat: np.ndarray
    bowl: np.ndarray
    n: np.ndarray
    s1: np.ndarray
    s2: np.ndarray


def group_rows(match, inn, phase, wb, bat, bowl, y):
    """Exact sufficient statistics (balls, sum y, sum y^2) per (match, innings, phase, wkts bucket, batter, bowler)."""
    dims = (int(match.max()) + 1, 2, 3, 3, int(max(bat.max(), bowl.max())) + 1, int(max(bat.max(), bowl.max())) + 1)
    flat = np.ravel_multi_index((match, inn - 1, phase, wb, bat, bowl), dims)
    uniq, inv = np.unique(flat, return_inverse=True)
    n = np.bincount(inv).astype(float)
    s1 = np.bincount(inv, weights=y)
    s2 = np.bincount(inv, weights=y * y)
    k = np.unravel_index(uniq, dims)
    return Groups(k[0], k[1] + 1, k[2], k[3], k[4], k[5], n, s1, s2)


def contest_groups(B, V):
    c = V['contest']
    return group_rows(B['match'][c].astype(np.int64), B['inn'][c].astype(np.int64), V['phase'][c], V['wb'][c],
                      B['bat'][c].astype(np.int64), B['bowl'][c].astype(np.int64), V['y'][c])


@dataclass
class Design:
    X: sparse.csr_matrix
    X2: sparse.csr_matrix
    era: slice
    blocks: dict
    levels: dict
    prior: np.ndarray
    bat_codes: np.ndarray
    bowl_codes: np.ndarray
    bat_tail: np.ndarray
    bowl_part: np.ndarray
    bowl_style: np.ndarray    # per bowler level: 0 pace, 1 spin, 2 unknown
    row_match: np.ndarray     # per row: match level
    row_style: np.ndarray
    match_codes: np.ndarray


def player_roles(B, fmt):
    """Per player code: lower-order batter (median position > 7), part-time bowler, pace/spin/unknown."""
    P = len(B.names)
    tail = np.ones(P, bool)
    for p, pos in B.positions.items():
        tail[int(p)] = np.median(pos) > SPECIALIST_MAX_POSITION
    legal = np.bincount(B['bowl'], weights=B['legal'], minlength=P)
    apps = np.array([max(B.appearances.get(p, 0), 1) for p in range(P)], float)
    part = legal / apps < FRONTLINE_BALLS[fmt]
    styles = load_styles()
    style = np.array([STYLE_CODE.get(styles.get(i, 'Unknown'), 2) for i in B.ids])
    return tail, part, style


def bat_role(positions):
    """The role a player has batted in most often. Positions 1 and 2 are counted together (openers swap ends); a tie
    goes to the role of the median position."""
    def role(pos):
        return next((label for top, label in BAT_ROLES if pos <= top), BAT_ROLES[-1][1])   # 12 = concussion substitute

    counts = Counter(role(p) for p in positions)
    best = max(counts.values())
    tied = [label for _, label in BAT_ROLES if counts[label] == best]
    middle = role(float(np.median(positions)))
    return middle if middle in tied else tied[0]


def player_labels(B):
    """Per player code: the labels the page filters on. They describe players and never enter the model."""
    subtypes = load_subtypes()
    out = []
    for k, ident in enumerate(B.ids):
        pos = B.positions.get(k)
        sub = subtypes.get(ident, 'Unknown')
        out.append(dict(
            teams=sorted(B.teams.get(k, {}), key=lambda t: (-B.teams[k][t], t)),   # most matches first
            bat_role=bat_role(pos) if pos else None,
            bowl_style=SUBTYPE_FAMILY.get(sub),
            bowl_type=sub if sub in SUBTYPE_FAMILY else None))
    return out


def make_design(G, match_venue, match_year, match_home, tail, part, style, venue_names=None):
    """Sparse design for grouped rows G. match_* are per match code; tail/part/style per player code."""
    rows = len(G.n)
    specs = []   # block, per-row level index (-1 = none), level labels, prior per level, values or None

    def levels_of(values):
        u = np.unique(values)
        return u, np.searchsorted(u, values)

    bat_codes, bat_idx = levels_of(G.bat)
    bowl_codes, bowl_idx = levels_of(G.bowl)
    match_codes, m_idx = levels_of(G.match)
    v_of_row = match_venue[G.match]
    venue_codes, v_idx = levels_of(v_of_row)
    years = match_year[G.match]
    uy, y_idx = levels_of(years)
    st = style[G.bowl]
    nm, nv = len(match_codes), len(venue_codes)
    vlabels = [venue_names[v] if venue_names is not None else v for v in venue_codes]
    specs.append(('bat', bat_idx, list(bat_codes), ['bat_tail' if tail[c] else 'bat_spec' for c in bat_codes], None))
    specs.append(('bat_role', np.where(tail[G.bat], 0, -1), ['lower_order'], ['fixed'], None))
    specs.append(('bowl', bowl_idx, list(bowl_codes),
                  ['bowl_part' if part[c] else 'bowl_front' for c in bowl_codes], None))
    specs.append(('bowl_role', np.where(part[G.bowl], 0, -1), ['part_timer'], ['fixed'], None))
    specs.append(('match', m_idx, list(match_codes), ['match'] * nm, None))
    specs.append(('venue', v_idx, vlabels, ['venue'] * nv, None))
    specs.append(('era', y_idx - 1, list(uy[1:]), ['era'] * (len(uy) - 1), None))
    specs.append(('home', np.zeros(rows, np.int64), ['home'], ['fixed'], match_home[G.match, G.inn - 1].astype(float)))
    specs.append(('state', (G.inn - 1) * 9 + G.phase * 3 + G.wb,
                  [(i, PHASES[p], w) for i in (1, 2) for p in range(3) for w in ('0-2', '3-5', '6+')],
                  ['fixed'] * 18, None))
    # spin minus pace by innings x phase (pace and unknown are the baseline, so it is identified next to 'state')
    specs.append(('style_ctx', np.where(st == 1, (G.inn - 1) * 3 + G.phase, -1),
                  [('Spin', i, PHASES[p]) for i in (1, 2) for p in range(3)], ['fixed'] * 6, None))
    specs.append(('style_venue', np.where(st < 2, st * nv + v_idx, -1),
                  [(s, v) for s in ('Pace', 'Spin') for v in vlabels], ['style_venue'] * (2 * nv), None))
    specs.append(('style_match', np.where(st < 2, st * nm + m_idx, -1),
                  [(s, m) for s in ('Pace', 'Spin') for m in match_codes], ['style_match'] * (2 * nm), None))
    r_all, c_all, v_all = [], [], []
    blocks, levels, prior = {}, {}, []
    offset = 0
    for block, idx, labels, pri, vals in specs:
        keep = idx >= 0
        r_all.append(np.flatnonzero(keep))
        c_all.append(offset + idx[keep])
        v_all.append(np.ones(keep.sum()) if vals is None else vals[keep])
        blocks[block] = slice(offset, offset + len(labels))
        levels[block] = labels
        prior.extend(pri)
        offset += len(labels)
    X = sparse.csr_matrix((np.concatenate(v_all), (np.concatenate(r_all), np.concatenate(c_all))),
                          shape=(rows, offset))
    X.eliminate_zeros()
    return Design(X, X.multiply(X).tocsr(), blocks['era'], blocks, levels, np.array(prior), bat_codes, bowl_codes,
                  tail[bat_codes], part[bowl_codes], style[bowl_codes], m_idx, st, match_codes)


# ----------------------------------------------------------------------------- fitting

def penalty_vector(design, lam, overrides=None):
    pen = np.full(design.X.shape[1], FIXED_PENALTY)
    for group, value in {**lam, **(overrides or {})}.items():
        pen[design.prior == group] = value
    return pen


def residual_var(n, s1, s2, eta):
    return float(np.sum(s2 - 2 * eta * s1 + n * eta * eta) / n.sum())


def eb_tune(design, n, s1, s2, iters=25, label='', groups=RANDOM_GROUPS):
    """Empirical-Bayes prior precision per group (MacKay fixed point, diagonal Hessian), Gaussian likelihood."""
    lam = {g: 10. for g in groups if (design.prior == g).any()}
    phi = residual_var(n, s1, s2, np.full(len(n), s1.sum() / n.sum()))
    fit, change, it = None, np.inf, 0
    for it in range(1, iters + 1):
        fit = fit_glm(design, n, s1, s2, 'gaussian', penalty_vector(design, lam), phi, warm=fit, gtol=1e-6)
        eta = fit.eta(design)
        _, h = hessian_diag(design, n, eta, 'gaussian', phi)
        params = fit.theta[1:]
        change, mover = 0., ''
        for g in lam:
            idx = design.prior == g
            gamma = np.sum(h[idx] / (h[idx] + lam[g]))
            new = float(np.clip(gamma / max(np.dot(params[idx], params[idx]), 1e-12), 1e-3, 1e10))
            if min(new, lam[g]) < COLLAPSED:   # groups collapsing to zero do not hold up convergence
                if abs(np.log(new / lam[g])) > change:
                    change, mover = abs(np.log(new / lam[g])), g
            lam[g] = new
        phi = residual_var(n, s1, s2, eta)
        if change < .02:
            break
    collapsed = [g for g in lam if lam[g] >= COLLAPSED]
    print(f'  {label} EB {"converged" if change < .02 else "NOT converged"} after {it} rounds '
          f'(max log-change {change:.3f}{" in " + mover if mover else ""}); residual SD {phi ** .5:.3f} runs/ball'
          + (f'; shrunk to zero: {", ".join(collapsed)}' if collapsed else ''), flush=True)
    return lam, phi


def mse(fit, design, n, s1, s2, mask):
    eta = fit.eta(design)[mask]
    return residual_var(n[mask], s1[mask], s2[mask], eta)


# ----------------------------------------------------------------------------- exact Laplace posterior

def theta_hessian(design, n, phi, pen):
    """Penalised Hessian of the Gaussian objective in parameter space (intercept first, era as increments)."""
    rows, p = design.X.shape
    X1 = sparse.hstack([sparse.csr_matrix(np.ones((rows, 1))), design.X], format='csr')
    G = (X1.T @ X1.multiply((n / phi)[:, None]).tocsr()).tocsr()
    era = design.era
    k = era.stop - era.start
    if k:
        T = sparse.identity(p + 1, format='lil')
        T[1 + era.start:1 + era.stop, 1 + era.start:1 + era.stop] = np.tril(np.ones((k, k)))
        T = T.tocsr()
        G = (T.T @ G @ T).tocsr()
    return (G + sparse.diags(np.r_[0., pen])).tocsc()


def match_param_groups(design):
    """Per match level, the parameter indices (1-based for the intercept) of its match-level effects."""
    nm = len(design.match_codes)
    ms, sm = design.blocks['match'], design.blocks['style_match']
    groups = [[1 + ms.start + i] for i in range(nm)]
    if sm.stop - sm.start == 2 * nm:
        for i in range(nm):
            groups[i] += [1 + sm.start + i, 1 + sm.start + nm + i]
    return groups


def schur_cholesky(design, n, phi, pen):
    """Integrate out match-level parameters (block-diagonal) and Cholesky-factor the rest.

    Returns (L, keep) where keep are parameter indices and L L^T = Schur complement = their posterior precision."""
    H = theta_hessian(design, n, phi, pen)
    groups = match_param_groups(design)
    is_m = np.zeros(H.shape[0], bool)
    is_m[np.concatenate(groups)] = True
    keep = np.flatnonzero(~is_m)
    pos = np.full(H.shape[0], -1)
    pos[keep] = np.arange(len(keep))
    S = H[keep][:, keep].toarray()
    for cols in groups:
        D = H[:, cols].toarray()
        rows = np.flatnonzero(np.any(D != 0, axis=1) & ~is_m)
        B = D[rows]
        Hmm = D[cols]
        idx = pos[rows]
        S[np.ix_(idx, idx)] -= B @ np.linalg.solve(Hmm, B.T)
    return cholesky(S, lower=True, overwrite_a=True, check_finite=False), keep


def contrast_sd(chol, keep, D, ubar):
    """Posterior SD of (D[:, j] - ubar) . theta for each column j (D sparse, zero on match-level rows)."""
    Dk = D.tocsr()[keep]
    if abs(D).sum() - abs(Dk).sum() > 1e-9 or np.abs(ubar).sum() - np.abs(ubar[keep]).sum() > 1e-9:
        raise ValueError('Contrast touches match-level parameters')
    Z = solve_triangular(chol, Dk.toarray(), lower=True, check_finite=False)
    zbar = solve_triangular(chol, ubar[keep], lower=True, check_finite=False)
    return np.sqrt(np.sum((Z - zbar[:, None]) ** 2, axis=0))


# ----------------------------------------------------------------------------- ratings

def rating_contrasts(design, n, role):
    """Sparse D (params x players) and ubar so that own rating per ball = D.T theta - ubar . theta.

    Batter: coefficient + lower-order mean. Bowler: coefficient + part-timer mean + corpus mean of his style's
    pace/spin x innings x phase effect. ubar is the ball-weighted mean over the role, so ratings average 0."""
    p1 = design.X.shape[1] + 1
    exposure = np.asarray(design.X.T @ n).ravel()
    blk = design.blocks[role]
    k = blk.stop - blk.start
    cols = [1 + blk.start + np.arange(k)]
    rows_j = [np.arange(k)]
    vals = [np.ones(k)]
    flag = design.bat_tail if role == 'bat' else design.bowl_part
    rb = design.blocks['bat_role' if role == 'bat' else 'bowl_role']
    j = np.flatnonzero(flag)
    cols.append(np.full(len(j), 1 + rb.start))
    rows_j.append(j)
    vals.append(np.ones(len(j)))
    if role == 'bowl':
        sc = design.blocks['style_ctx']
        ex = exposure[sc]
        lv = np.arange(sc.stop - sc.start)
        a = ex / max(ex.sum(), 1e-12)
        for jj in np.flatnonzero(design.bowl_style == 1):
            cols.append(1 + sc.start + lv)
            rows_j.append(np.full(len(lv), jj))
            vals.append(a)
    D = sparse.csc_matrix((np.concatenate(vals), (np.concatenate(cols), np.concatenate(rows_j))), shape=(p1, k))
    w = exposure[blk] / exposure[blk].sum()
    return D, D @ w, exposure[blk]


def eb_rate(total, n, sumsq_ball, n_all):
    """Normal-normal empirical Bayes for per-ball rates (DerSimonian-Laird between-player variance).

    total, n: per player; sumsq_ball: sum of squared per-ball values over all balls (n_all balls)."""
    has = n > 0
    mu = total[has].sum() / n_all
    s2 = max(sumsq_ball / n_all - mu * mu, 1e-12)
    x = np.where(has, total / np.maximum(n, 1), mu)
    w = n / s2
    k = has.sum()
    Q = np.sum(w[has] * (x[has] - mu) ** 2)
    denom = w.sum() - np.sum(w ** 2) / max(w.sum(), 1e-12)
    tau2 = max((Q - (k - 1)) / denom, 0.) if denom > 0 else 0.
    v = s2 / np.maximum(n, 1)
    shrink = np.where(has, tau2 / (tau2 + v), 0.)
    post = mu + shrink * (x - mu)
    var = np.where(has, shrink * v, tau2)
    return post, var, mu, tau2 ** .5


# ----------------------------------------------------------------------------- driver helpers

def print_table(title, rows):
    print('\n' + title)
    print(f'{"Player":20} {"Balls":>6} {"Raw/100":>8} {"True/100":>9} {"90% CI":>16} {"Floor":>7} {"CareerTrue":>10}')
    for r in rows:
        ci = f'[{r["lo"]:+.1f}, {r["hi"]:+.1f}]'
        print(f'{r["player"][:20]:20} {r["balls"]:6,d} {r["raw"]:+8.2f} {r["true"]:+9.2f} {ci:>16} '
              f'{r["lo"]:+7.2f} {r["career"]:+10.1f}')


def run_format(fmt, B, args, rng):
    t_start = time.perf_counter()
    V = ball_values(B)
    G = contest_groups(B, V)
    tail, part, style = player_roles(B, fmt)
    nmatch = len(B.matches)
    m_year = np.array([m['year'] for m in B.matches])
    vnames = sorted({m['venue'] for m in B.matches})
    vcode = {v: i for i, v in enumerate(vnames)}
    m_venue = np.array([vcode[m['venue']] for m in B.matches])
    m_home = np.array([m['home'] for m in B.matches], float)
    design = make_design(G, m_venue, m_year, m_home, tail, part, style, vnames)
    n, s1, s2 = G.n, G.s1, G.s2
    N = n.sum()
    P = len(B.names)
    grid = V['grid']
    print(f'\n{"=" * 100}\n{fmt}: {nmatch} matches {min(m["date"] for m in B.matches)} to '
          f'{max(m["date"] for m in B.matches)}; {len(B["match"]):,} deliveries -> {int(N):,} contest balls '
          f'-> {len(n):,} exact groups; design {design.X.shape}, {design.X.nnz:,} nonzeros.')
    print(f'Run expectancy E(full, 0 down) = {grid[-1, 0]:.1f}; wicket cost at full/0: '
          f'{grid[-1, 0] - grid[-1, 1]:.1f} runs; mean contest y = {s1.sum() / N:+.3f} runs/ball.')
    print('Blocks: ' + ', '.join(f'{b}={len(v)}' for b, v in design.levels.items()))
    styled = design.row_style < 2
    print(f'Roles: {int((~design.bat_tail).sum())} specialist / {int(design.bat_tail.sum())} lower-order batters; '
          f'{int((~design.bowl_part).sum())} frontline / {int(design.bowl_part.sum())} part-time bowlers. '
          f'Pace/spin known for {n[styled].sum() / N:.2%} of balls.')
    if B.audit.get('unknown_kinds'):
        print(f'WARNING: {B.audit["unknown_kinds"]} dismissals of unknown kind (treated as non-bowler).')

    # side terms
    ro_p = V['ro_player']
    has_ro = ro_p >= 0
    bat_balls = np.bincount(B['bat'][V['contest']], minlength=P).astype(float)
    bowl_balls = np.bincount(B['bowl'][V['contest']], minlength=P).astype(float)
    ro_tot = np.bincount(ro_p[has_ro], weights=V['ro_cost'][has_ro], minlength=P)
    ro_post, ro_var, ro_mu, ro_tau = eb_rate(ro_tot, bat_balls, float(np.sum(V['ro_cost'] ** 2)), N)
    ex_tot = np.bincount(B['bowl'], weights=V['pen_ex'], minlength=P)
    ex_post, ex_var, ex_mu, ex_tau = eb_rate(ex_tot, bowl_balls, float(np.sum(V['pen_ex'] ** 2)), N)
    print(f'Side terms (EB): non-bowler dismissals {100 * ro_mu:+.2f} runs/100b, player SD {100 * ro_tau:.2f}; '
          f'wides+no-balls {100 * ex_mu:.2f} runs/100b, player SD {100 * ex_tau:.2f}.')

    # splits
    test_match = np.zeros(nmatch, bool)
    test_match[rng.permutation(nmatch)[:int(round(args.holdout * nmatch))]] = True
    test = test_match[G.match]
    dev = (~test).astype(float)
    print(f'\nEMPIRICAL-BAYES PENALTIES ({int((~test_match).sum())} development matches; '
          f'{int(test_match.sum())} untouched holdout matches)', flush=True)
    t0 = time.perf_counter()
    lam, phi = eb_tune(design, n * dev, s1 * dev, s2 * dev, args.eb_iter, fmt)
    print('  prior SD, runs/100 balls: ' + ', '.join(f'{g}={100 * lam[g] ** -.5:.2f}' for g in lam)
          + f'   ({time.perf_counter() - t0:.0f}s)')
    pen = penalty_vector(design, lam)

    print('\nHELD-OUT ERROR on unseen matches (mean squared error per ball, x1e-4 differences; positive = worse)')
    dev_fit = fit_glm(design, n * dev, s1 * dev, s2 * dev, 'gaussian', pen, phi)
    eb_mse = mse(dev_fit, design, n, s1, s2, test)
    const = residual_var(n[test], s1[test], s2[test], np.full(test.sum(), (s1 * dev).sum() / (n * dev).sum()))
    print(f'  EB model MSE {eb_mse:.5f} vs constant {const:.5f} (skill {100 * (1 - eb_mse / const):.3f}%)')

    def scaled(pm, cm):
        return {g: v * (pm if g in PLAYER_GROUPS else cm if g in CONDITION_GROUPS else 1.) for g, v in lam.items()}

    cv, best_fit = {}, None
    for pm in PM:
        for cm in CM:
            f = dev_fit if (pm, cm) == (1., 1.) else fit_glm(
                design, n * dev, s1 * dev, s2 * dev, 'gaussian', penalty_vector(design, scaled(pm, cm)), phi,
                warm=dev_fit)
            cv[pm, cm] = mse(f, design, n, s1, s2, test)
            if best_fit is None or cv[pm, cm] < min(v for k, v in cv.items() if k != (pm, cm)):
                best_fit = f
    pm, cm = min(cv, key=cv.get)
    print('  CV grid on top of EB (multipliers on prior precision; >1 = more shrinkage), change vs EB:')
    print('    players \\ conditions ' + ''.join(f'{c:>9}' for c in CM))
    for p_ in PM:
        print(f'    x{p_:<21}' + ''.join(f'{1e4 * (cv[p_, c] - eb_mse):+9.3f}' for c in CM))
    print(f'  CV choice: players x{pm}, conditions x{cm} (held-out MSE {1e4 * (cv[pm, cm] - eb_mse):+.3f}e-4 vs EB; '
          'selected on this holdout, so the gain is optimistic)')
    lam = scaled(pm, cm)
    pen = penalty_vector(design, lam)
    dev_fit = best_fit
    base = cv[pm, cm]
    print('  Prior SD used, runs/100 balls: ' + ', '.join(f'{g}={100 * lam[g] ** -.5:.2f}' for g in lam))
    variants = [('no venue', {'venue': OFF}), ('no season trend', {'era': OFF}),
                ('no pace/spin x venue', {'style_venue': OFF})]
    deltas = {}
    line = []
    for name, over in variants:
        f = fit_glm(design, n * dev, s1 * dev, s2 * dev, 'gaussian', penalty_vector(design, lam, over), phi,
                    warm=dev_fit)
        deltas[name] = mse(f, design, n, s1, s2, test) - base
        line.append(f'{name} {1e4 * deltas[name]:+.3f}')
    print('  Ablations vs CV-chosen model: ' + '; '.join(line))
    # held-out deliveries inside known matches: the only test that rewards match-level terms
    inner = rng.random(len(n)) < args.holdout
    keep_w = (~inner).astype(float)
    in_fit = fit_glm(design, n * keep_w, s1 * keep_w, s2 * keep_w, 'gaussian', pen, phi, warm=dev_fit)
    in_base = mse(in_fit, design, n, s1, s2, inner)
    line = []
    for name, over in [('no match dev', {'match': OFF}), ('no pace/spin x match', {'style_match': OFF}),
                       ('no pace/spin x venue', {'style_venue': OFF})]:
        f = fit_glm(design, n * keep_w, s1 * keep_w, s2 * keep_w, 'gaussian', penalty_vector(design, lam, over),
                    phi, warm=in_fit)
        deltas['inner ' + name] = mse(f, design, n, s1, s2, inner) - in_base
        line.append(f'{name} {1e4 * deltas["inner " + name]:+.3f}')
    print(f'  Held-out deliveries in known matches: EB model MSE {in_base:.5f}; ' + '; '.join(line))
    final_lam = dict(lam)
    for g, keys in (('style_venue', ('no pace/spin x venue', 'inner no pace/spin x venue')),
                    ('style_match', ('inner no pace/spin x match',))):
        gain = sum(deltas[k] for k in keys)
        if lam.get(g, OFF) >= COLLAPSED:
            verdict = 'DROPPED (EB shrinks it to zero)'
        elif gain > 0:
            verdict = f'KEPT (held-out MSE {1e4 * gain:.3f}e-4 better with it)'
        else:
            verdict = 'DROPPED (no held-out gain)'
        if verdict.startswith('DROPPED'):
            final_lam[g] = OFF
        print(f'  pace/spin x {g[6:]}: {verdict}; prior SD {100 * lam.get(g, OFF) ** -.5:.2f} runs/100b')

    print('\nFINAL FIT (all matches, EB x CV penalties)', flush=True)
    t0 = time.perf_counter()
    pen = penalty_vector(design, final_lam)
    fit = fit_glm(design, n, s1, s2, 'gaussian', pen, phi, warm=dev_fit)
    phi = residual_var(n, s1, s2, fit.eta(design))
    print(f'  {fit.iterations} iterations, scaled gradient {fit.grad_max:.1e}, residual SD {phi ** .5:.3f} '
          f'({time.perf_counter() - t0:.0f}s)')
    coef = fit.coef(design.era)
    era_c = coef[design.era]
    yrs = design.levels['era']
    print('  Season level vs first season (runs/100 balls): ' + ', '.join(
        f'{y}:{100 * c:+.1f}' for y, c in zip(yrs, era_c)))
    print(f'  Home advantage: {100 * coef[design.blocks["home"]][0]:+.2f} runs/100 balls for the batting side at home.')
    st = coef[design.blocks['state']]
    print('  Innings x phase (0-2 down; pace bowling), runs/100b vs average: ' + ', '.join(
        f'{"Set" if lv[0] == 1 else "Chase"}-{lv[1]} {100 * (st[i] - st.mean()):+.1f}'
        for i, lv in enumerate(design.levels['state']) if lv[2] == '0-2'))

    print(f'\nLAPLACE POSTERIOR (exact for the Gaussian model; match-level effects integrated out)...', flush=True)
    t0 = time.perf_counter()
    chol, keep = schur_cholesky(design, n, phi, pen)
    tables = {}
    for role in ('bat', 'bowl'):
        D, ubar, balls = rating_contrasts(design, n, role)
        own = D.T @ fit.theta - ubar @ fit.theta
        sd = contrast_sd(chol, keep, D, ubar)
        codes = design.bat_codes if role == 'bat' else design.bowl_codes
        w = balls / balls.sum()
        if role == 'bat':
            side, side_var = ro_post[codes], ro_var[codes]
            true = own + side - w @ side
        else:
            side, side_var = ex_post[codes], ex_var[codes]
            true = -own - (side - w @ side)
        sd = np.sqrt(sd ** 2 + side_var)
        tables[role] = dict(codes=codes, balls=balls, true=100 * true, sd=100 * sd, own=own)
    del chol
    print(f'  done in {time.perf_counter() - t0:.1f}s', flush=True)

    # raw RAA (same value, centred by phase, no adjustment)
    c = V['contest']
    ph = V['phase']
    bat_v = np.bincount(ph[c], weights=V['y'][c], minlength=3) + np.bincount(ph[has_ro], weights=V['ro_cost'][has_ro], minlength=3)
    balls_ph = np.bincount(ph[c], minlength=3)
    bat_mean = bat_v / balls_ph
    bowl_mean = -(np.bincount(ph[c], weights=V['y'][c], minlength=3) + np.bincount(ph, weights=V['pen_ex'], minlength=3)) / balls_ph
    raw_bat = (np.bincount(B['bat'][c], weights=V['y'][c] - bat_mean[ph[c]], minlength=P) + ro_tot)
    raw_bowl = (np.bincount(B['bowl'][c], weights=-V['y'][c] - bowl_mean[ph[c]], minlength=P) - ex_tot)
    tables['bat']['raw'] = 100 * raw_bat[tables['bat']['codes']] / tables['bat']['balls']
    tables['bowl']['raw'] = 100 * raw_bowl[tables['bowl']['codes']] / tables['bowl']['balls']

    # context decomposition: effect on the raw rating (runs/100b), positive = flattered the player
    contrib = {b: design.X[:, sl] @ coef[sl] for b, sl in design.blocks.items()}
    corpus = {b: float(n @ v / N) for b, v in contrib.items()}
    parts = [('Opponents', None), ('Match dev', ('match', 'style_match')), ('Season', ('era',)),
             ('Venue', ('venue', 'style_venue')), ('Home', ('home',)), ('Game state', ('state',)),
             ('Pace/spin', ('style_ctx',))]
    year_rows = m_year[G.match]
    sc = design.blocks['style_ctx']
    ex_sc = np.asarray(design.X[:, sc].T @ n).ravel()
    style_mean = [0., float(ex_sc @ coef[sc] / max(ex_sc.sum(), 1e-12)), 0.]
    print(f'  Spin vs pace (corpus mean over spinners\' deployment): {100 * style_mean[1]:+.2f} runs/100 balls; by '
          'innings x phase: ' + ', '.join(f'{"Set" if lv[1] == 1 else "Chase"}-{lv[2]} {100 * c:+.1f}'
                                          for lv, c in zip(design.levels['style_ctx'], coef[sc])))
    for role in ('bat', 'bowl'):
        T = tables[role]
        idx = design.X[:, design.blocks[role]].tocsc()
        sign = 1. if role == 'bat' else -1.
        ctx = {}
        for label, blocks in parts:
            if label == 'Opponents':
                blocks = ('bowl', 'bowl_role') if role == 'bat' else ('bat', 'bat_role')
            v = sum(contrib[b] for b in blocks)
            mean_own = np.asarray(idx.T @ (n * v)).ravel() / T['balls']
            ref = sum(corpus[b] for b in blocks)
            if role == 'bowl' and label == 'Pace/spin':
                ref = np.array([style_mean[s] for s in design.bowl_style])
            ctx[label] = 100 * sign * (mean_own - ref)
        T['ctx'] = ctx
        T['year'] = np.asarray(idx.T @ (n * year_rows)).ravel() / T['balls']
        T['player'] = [B.names[c] for c in T['codes']]
        T['ids'] = [B.ids[c] for c in T['codes']]
        T['aliases'] = [B.aliases[c] for c in T['codes']]

    # ---- venue table
    vblk = design.blocks['venue']
    vc = coef[vblk]
    mdev = coef[design.blocks['match']]
    m_lv_venue = m_venue[design.match_codes]
    v_lv = np.searchsorted(np.unique(m_venue[G.match]), m_lv_venue)
    nmatch_v = np.bincount(v_lv, minlength=len(vc))
    mean_dev = np.bincount(v_lv, weights=mdev, minlength=len(vc)) / np.maximum(nmatch_v, 1)
    sv = design.blocks['style_venue']
    svc = coef[sv]
    nv = len(vc)
    ok = np.flatnonzero(nmatch_v >= args.venue_min_matches)
    order = ok[np.argsort(-(vc[ok] + mean_dev[ok]))]
    print(f'\nVENUES ({fmt}, at least {args.venue_min_matches} matches): venue effect + mean match deviation there, '
          'runs/100 balls vs average; pace/spin columns are the extra effect for that bowling type.')
    print(f'  {"Venue":52} {"Matches":>7} {"Venue":>7} {"MatchDev":>8} {"Total":>7} {"Pace":>6} {"Spin":>6}')
    shown = list(order[:5]) + ['...'] + list(order[-5:]) if len(order) > 10 else list(order)
    for i in shown:
        if i == '...':
            print('  ...')
            continue
        print(f'  {design.levels["venue"][i][:52]:52} {nmatch_v[i]:7d} {100 * vc[i]:+7.2f} {100 * mean_dev[i]:+8.2f} '
              f'{100 * (vc[i] + mean_dev[i]):+7.2f} {100 * svc[i]:+6.2f} {100 * svc[nv + i]:+6.2f}')

    # ---- era-leak / opponent check by career cohort
    edges = [0] + COHORTS[fmt][1:] + [9999]
    corpus_bat = (corpus['bat'] + corpus['bat_role'])
    corpus_bowl = -(corpus['bowl'] + corpus['bowl_role'])
    print(f'\nERA-LEAK CHECK ({fmt}): qualified players by ball-weighted career year. Context columns are the '
          'effect on the raw RAA/100 (positive = flattered); True removes them.')
    print(f'  {"Role":5} {"Cohort":10} {"N":>4} {"Raw":>7} {"True":>7} ' + ' '.join(f'{p:>10}' for p, _ in parts))
    for role in ('bat', 'bowl'):
        T = tables[role]
        q = T['balls'] >= MIN_BALLS[fmt]
        for a, b in zip(edges[:-1], edges[1:]):
            sel = q & (T['year'] >= a) & (T['year'] < b)
            if not sel.any():
                continue
            ww = T['balls'][sel]
            label = f'{max(a, int(m_year.min()))}-{min(b - 1, int(m_year.max()))}'
            print(f'  {role:5} {label:10} {sel.sum():4d} {np.average(T["raw"][sel], weights=ww):+7.2f} '
                  f'{np.average(T["true"][sel], weights=ww):+7.2f} '
                  + ' '.join(f'{np.average(T["ctx"][p][sel], weights=ww):+10.2f}' for p, _ in parts))
    print('  (ball-weighted means; Opponents near 0 in every cohort = no artificial opponent-quality drift)')
    bat_c = contrib['bat'] + contrib['bat_role']
    bowl_c = -(contrib['bowl'] + contrib['bowl_role'])
    print('  Talent on the field by season cohort (every ball, runs/100b vs corpus; bowling = runs saved): '
          + '; '.join(f'{max(a, int(m_year.min()))}-{min(b - 1, int(m_year.max()))} bat {100 * (np.average(bat_c[s], weights=n[s]) - corpus_bat):+.2f} '
                      f'bowl {100 * (np.average(bowl_c[s], weights=n[s]) - corpus_bowl):+.2f}'
                      for a, b in zip(edges[:-1], edges[1:])
                      for s in [(year_rows >= a) & (year_rows < b)] if s.any()))
    print('  (equal rises on both sides cancel in the scoring level; they are identified only by players whose '
          'careers span cohorts)')

    # ---- leaderboards
    def rows_for(role, sel):
        T = tables[role]
        out = []
        for i in sel:
            out.append(dict(player=T['player'][i], balls=int(T['balls'][i]), raw=T['raw'][i], true=T['true'][i],
                            lo=T['true'][i] - Z90 * T['sd'][i], hi=T['true'][i] + Z90 * T['sd'][i],
                            career=T['true'][i] / 100 * T['balls'][i], i=i))
        return out

    print(f'\nLAPLACE 90% CI HALF-WIDTH by career length ({fmt}, median runs/100b):')
    for role in ('bat', 'bowl'):
        T = tables[role]
        cells = []
        for a, b in ((100, 250), (250, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 10 ** 9)):
            sel = (T['balls'] >= a) & (T['balls'] < b)
            if sel.any():
                cells.append(f'{a}-{b if b < 10 ** 9 else ""} balls: {Z90 * np.median(T["sd"][sel]):.1f} (n={sel.sum()})')
        print(f'  {role:4} ' + '; '.join(cells))

    for role, title in (('bat', 'BATTERS'), ('bowl', 'BOWLERS (positive = runs saved)')):
        T = tables[role]
        q = np.flatnonzero(T['balls'] >= MIN_BALLS[fmt])
        floor = T['true'][q] - Z90 * T['sd'][q]
        top = q[np.argsort(-floor)][:args.top]
        print_table(f'TOP {args.top} {fmt} {title} by Proven Floor (at least {MIN_BALLS[fmt]:,} balls; '
                    f'{len(q)} qualify)', rows_for(role, top))

    print(f'\nSPOT CHECKS ({fmt}; roles with at least {MIN_BALLS[fmt] // 2} balls)')
    for role in ('bat', 'bowl'):
        T = tables[role]
        lookup = {a: i for i, al in enumerate(T['aliases']) for a in al}
        found = [lookup[x] for x in SPOT[fmt] if x in lookup and T['balls'][lookup[x]] >= MIN_BALLS[fmt] // 2]
        rows = rows_for(role, found)
        print_table(f'{role.upper()}', rows)
        print(f'  {"context":20} ' + ' '.join(f'{p:>10}' for p, _ in parts))
        for r in rows:
            print(f'  {r["player"][:20]:20} ' + ' '.join(f'{T["ctx"][p][r["i"]]:+10.2f}' for p, _ in parts))
    missing = [x for x in SPOT[fmt] if not any(x in tables[r]['aliases'][i] for r in tables
                                               for i in range(len(tables[r]['aliases'])))]
    if missing:
        print('  absent from archive: ' + ', '.join(missing))
    # ---- what the page needs: first appearance per player, all qualifying venues
    day = np.array([int(m['date'].replace('-', '')) for m in B.matches])
    first = np.full(P, 99999999)
    np.minimum.at(first, B['bat'][c], day[B['match'][c]])
    np.minimum.at(first, B['bowl'][c], day[B['match'][c]])
    city = defaultdict(Counter)
    for m in B.matches:
        city[m['venue']][m['city']] += 1
    venues = []
    for i in ok[np.argsort(-(vc[ok] + mean_dev[ok]))]:
        name = design.levels['venue'][i]
        venues.append(dict(venue=name, city=city[name].most_common(1)[0][0], matches=int(nmatch_v[i]),
                           runs_100=round(float(100 * (vc[i] + mean_dev[i])), 2)))
    tables['export'] = dict(first=first, venues=venues, labels=player_labels(B), lam=final_lam, era=dict(zip(map(int, yrs), 100 * era_c)),
                            first_date=min(m['date'] for m in B.matches), last_date=max(m['date'] for m in B.matches),
                            matches=nmatch, skill=100 * (1 - base / const))
    print(f'\n{fmt} runtime: {time.perf_counter() - t_start:.1f}s', flush=True)
    return tables


EXPORT_MIN = {'IPL': 250, 'T20I': 250, 'ODI': 500}
ARCHIVE_START = {'ODI': 20030627}   # first year of the ODI archive: an appearance this early may continue an older career


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as out:
        json.dump(payload, out, separators=(',', ':'), allow_nan=False)


def relabel(path, B):
    """Refresh the filter labels in an existing export; every rating stays exactly as it is."""
    payload = json.loads(path.read_text(encoding='utf-8'))
    labels = dict(zip(B.ids, player_labels(B)))
    missing = [r['name'] for r in payload['rows'] if r['id'] not in labels]
    if missing:
        raise ValueError(f'{path.name}: players not in the archive: {missing[:5]}')
    for row in payload['rows']:
        row.update(labels[row['id']])
    write_json(path, payload)
    unknown = sum(r['role'] == 'bowl' and not r['bowl_style'] for r in payload['rows'])
    print(f'Labelled {len(payload["rows"])} rows in {path} ({unknown} bowlers without a known style).', flush=True)


def export(path, fmt, tables):
    """Write {rows, meta} for the page: qualifying batters and bowlers plus venue scoring effects."""
    def r2(x):
        return round(float(x), 2)

    ex = tables['export']
    rows = []
    for role in ('bat', 'bowl'):
        T = tables[role]
        lo = T['true'] - Z90 * T['sd']
        hi = T['true'] + Z90 * T['sd']
        for i in np.argsort(-lo):
            if T['balls'][i] < EXPORT_MIN[fmt]:
                continue
            code = T['codes'][i]
            row = dict(role=role, id=T['ids'][i], name=T['player'][i], balls=int(T['balls'][i]),
                       raw_raa_100=r2(T['raw'][i]), true_raa_100=r2(T['true'][i]), ci_low=r2(lo[i]), ci_high=r2(hi[i]),
                       proven_floor=r2(lo[i]), career_true_raa=round(float(T['true'][i] * T['balls'][i] / 100), 1))
            if fmt in ARCHIVE_START and ex['first'][code] < ARCHIVE_START[fmt]:
                row['partial_pre2002'] = True
            row.update(ex['labels'][code])
            rows.append(row)
    meta = [
        dict(label='Model', value='scripts/wb_ridge_model.py in the GitHub repo: one joint ridge regression per format '
                                  'on Runs Added per ball, with 90% Laplace posterior intervals'),
        dict(label='Input', value=f"Cricsheet ball-by-ball, {ex['matches']} {fmt} matches, {ex['first_date']} to "
                                  f"{ex['last_date']}" + ('' if fmt == 'IPL' else "; men's matches between ICC full members")),
        dict(label='Reference', value='0 = the ball-weighted average player of that role in this format; bowling is '
                                      'runs saved per 100 balls, so higher is better for both'),
        dict(label='Prior SDs (runs/100 balls)', value=', '.join(f'{g} {100 * v ** -.5:.2f}' for g, v in ex['lam'].items()
                                                                 if v < OFF)),
        dict(label='Qualification', value=f'At least {EXPORT_MIN[fmt]:,} balls faced or bowled (wides excluded)'),
        dict(label='Venues', value='Venue scoring effect, runs per 100 balls against an average ground (at least 15 '
                                   'matches)', venues=ex['venues']),
    ]
    write_json(path, dict(rows=rows, meta=meta))
    n_bat = sum(r['role'] == 'bat' for r in rows)
    print(f'Wrote {path} ({n_bat} batters, {len(rows) - n_bat} bowlers, {len(ex["venues"])} venues).', flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--formats', nargs='+', default=['IPL', 'T20I', 'ODI'], choices=list(ARCHIVES))
    parser.add_argument('--raw-dir', type=Path, default=ROOT / 'raw')
    parser.add_argument('--cache-dir', type=Path, default=None, help='Optional folder for a parse cache')
    parser.add_argument('--holdout', type=float, default=.15)
    parser.add_argument('--eb-iter', type=int, default=25)
    parser.add_argument('--top', type=int, default=15)
    parser.add_argument('--venue-min-matches', type=int, default=15)
    parser.add_argument('--seed', type=int, default=2718)
    parser.add_argument('--out-dir', type=Path, default=ROOT / 'data' / 'white-ball',
                        help='Where wb_ridge_<fmt>.json goes (default data/white-ball)')
    parser.add_argument('--no-export', action='store_true', help='Print only; write no data files')
    parser.add_argument('--meta-only', action='store_true',
                        help='Only refresh teams, batting role and bowling style in the existing JSON files')
    args = parser.parse_args(argv)
    if not 0 < args.holdout < .5:
        parser.error('Use 0 < holdout < 0.5')
    print('WHITE-BALL TRUE TALENT JOINT RIDGE' + (' (print only)' if args.no_export else ''), flush=True)
    out = {}
    for fmt in args.formats:
        path = args.raw_dir / ARCHIVES[fmt]
        if not path.exists():
            parser.error(f'Missing {path}')
        t0 = time.perf_counter()
        if args.meta_only:
            relabel(args.out_dir / f'wb_ridge_{fmt}.json', load_balls(path, fmt, args.cache_dir))
            continue
        B = load_balls(path, fmt, args.cache_dir)
        print(f'\n[{fmt}] read {len(B.matches)} matches in {time.perf_counter() - t0:.1f}s', flush=True)
        out[fmt] = run_format(fmt, B, args, np.random.default_rng(args.seed))
        del B
        if not args.no_export:
            export(args.out_dir / f'wb_ridge_{fmt}.json', fmt, out[fmt])
    return out


if __name__ == '__main__':
    main()
