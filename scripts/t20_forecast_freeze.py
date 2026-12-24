"""Frozen T20 forecasts: write next season's predictions down before it starts, then score them from that file alone.

  python scripts/t20_forecast_freeze.py freeze   --season 2027 [--raw-dir raw] [--cache-dir DIR]
  python scripts/t20_forecast_freeze.py score    --season 2027 [--raw-dir raw] [--cache-dir DIR]
  python scripts/t20_forecast_freeze.py backtest --season 2026 [--raw-dir raw] [--cache-dir DIR]

freeze    fits Model B and the forecasting model of t20_global_ridge.py (same constants, same tuning) on every match before
          the season and writes data/forecasts/t20_<season>.json: every number needed to predict a ball. It refuses to run
          when the archives already hold a match from that season, or when the file exists.
score     predicts the season's balls from that file, with no refitting, and prints t20_global_ridge.py's comparison.
backtest  freezes an earlier season in memory, scores it, and stops unless the predictions equal the audit's
          (t20_global_ridge.py --era-audit) ball for ball. Writes nothing.

A ball's value is Runs Added's: runs off the bat plus the change in expected runs, on the frozen run-expectancy grid.
Its prediction is the sum of frozen parts: intercept, last season's scoring level, league, venue, home, match state, bowling
style, batter and bowler. Unknown before the season, so 0 for both models: the new season's league-season and match effects,
and new grounds. A player with no earlier balls in a role gets the average of the league(s) he turns up in; his role (lower
order, part-timer) and bowling style are read from the season itself, as in the audit, and the same way for both models.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import t20_global_ridge as tg  # noqa: E402
import wb_ridge_model as wb  # noqa: E402

OUT = wb.ROOT / 'data' / 'forecasts'
MODELS = ('Model B', 'forecast')
ROLES = ('bat', 'bowl')
STYLES = ('Pace', 'Spin', 'Unknown')
RULE = ('Judged once, on all matches of the season, by the "adjusted" line of the score command (each league-season\'s mean '
        'error removed). The forecasting model replaces Model B only if its mean squared error is lower and the 90% interval '
        'of the difference, clustered by match, excludes 0. Otherwise Model B stays. Looks during the season decide nothing.')


def context(B):
    """The per-match and per-player arrays of t20_global_ridge.era_audit."""
    tail, part, style = wb.player_roles(B, 'IPL')
    vnames = sorted({m['venue'] for m in B.matches})
    code = {v: i for i, v in enumerate(vnames)}
    return dict(P=len(B.names), tail=tail, part=part, style=style, vnames=vnames,
                venue=np.array([code[m['venue']] for m in B.matches]), year=np.array([m['year'] for m in B.matches]),
                home=np.array([m['home'] for m in B.matches], float), league=np.array([m['league'] for m in B.matches]))


# ----------------------------------------------------------------------------- freezing

def extract(name, d, fit, C, G, train, season, ids):
    """One fitted model as plain numbers: what it adds to a ball of `season` for each batter, bowler and condition."""
    c = fit.coef(d.era)
    get = lambda block: c[d.blocks[block]]
    year = C['year'][G.match]
    out = dict(intercept=float(fit.intercept), home=float(get('home')[0]), state=get('state').tolist(),
               spin_context=get('style_ctx').tolist(), league=[0., *get('league').tolist()],
               season_level=float(get('era')[np.asarray(d.levels['era']) < season][-1]))    # it carries on from the last season seen
    venue = {v: [float(x), 0., 0.] for v, x in zip(d.levels['venue'], get('venue'))}
    for (s, v), x in zip(d.levels['style_venue'], get('style_venue')):
        venue[v][1 + STYLES.index(s)] = float(x)
    seen_venues = {C['vnames'][v] for v in np.unique(C['venue'][G.match[train]])}
    out['venue'] = {v: x for v, x in venue.items() if v in seen_venues}
    for role, who, flag in (('bat', G.bat, C['tail']), ('bowl', G.bowl, C['part'])):
        codes = d.bat_codes if role == 'bat' else d.bowl_codes
        pool, lower = get(role + '_pool'), float(get(role + '_role')[0])
        total = get(role) + lower * flag[codes] + d.pool[role][codes] @ pool
        xp = np.zeros(2)
        if name == 'forecast':
            xp = get(role + '_xp')
            lev, K = d.form[role]
            past = np.flatnonzero(lev % 10000 < season)
            end = past[np.searchsorted(lev[past] // 10000, codes, side='right') - 1]     # his last season seen
            ok = lev[end] // 10000 == codes
            fade = np.where(ok, tg.FORM_KEEP ** (season - lev[end] % 10000.), 0.)
            total = total + fade * (K[end] @ get(role + '_walk')) + d.xp[role](codes, np.full(len(codes), season)) @ xp
        had = np.bincount(who, weights=G.n * train, minlength=C['P'])[codes] > 0
        out[role] = {ids[p]: float(x) for p, x in zip(codes[had], total[had])}
        out[role + '_new'] = dict(base=float(xp[1]), lower_role=lower, league=[0., *pool.tolist()])
    return out


def freeze(B, G, C, V, season, train):
    """The frozen payload and, for the backtest, the audit's own predictions for the season's balls."""
    share = G.n * train                            # as era_check: a newcomer takes the mix of the league he turns up in
    for who in (G.bat, G.bowl):
        new = np.bincount(who, weights=G.n * train, minlength=C['P']) == 0
        share = share + 1e-9 * G.n * (~train & new[who])
    w, models, etas = train.astype(float), {}, {}
    for name in MODELS:
        d, lam, phi = tg.model_setup(name, G, C, share, train)
        fit = tg.fit_pcg(d, G.n * w, G.s1 * w, G.s2 * w, 'gaussian', wb.penalty_vector(d, lam), phi)
        models[name] = dict(extract(name, d, fit, C, G, train, season, B.ids), phi=float(phi),
                            penalties={k: float(v) for k, v in lam.items()})
        etas[name] = fit.eta(d)
    players = {}
    for role, who in (('bat', G.bat), ('bowl', G.bowl)):
        balls = np.bincount(who, weights=G.n * train, minlength=C['P'])
        for p in np.flatnonzero(balls):
            players.setdefault(B.ids[p], dict(name=B.names[p], style=STYLES[C['style'][p]]))[role + '_balls'] = int(balls[p])
    return dict(models=models, players=players, grid=V['grid'].tolist()), etas


# ----------------------------------------------------------------------------- scoring

def predict(F, B, G, C, rows):
    """Each model's prediction for the given rows, as (total, batter part, bowler part), from the frozen numbers only."""
    g, lg = np.flatnonzero(rows), C['league'][G.match[rows]]
    m, inn, phase, bucket = G.match[g], G.inn[g], G.phase[g], G.wb[g]
    known = F['players']
    style = np.array([STYLES.index(known[i]['style']) if 'bowl_balls' in known.get(i, ()) else s for i, s in zip(B.ids, C['style'])])[G.bowl[g]]
    vname = np.asarray(C['vnames'], object)[C['venue'][m]]
    out = {}
    for name, M in F['models'].items():
        venue = np.array([M['venue'].get(v, (0., 0., 0.)) for v in vname])
        base = (M['intercept'] + M['season_level'] + np.array(M['league'])[lg] + venue[:, 0] + M['home'] * C['home'][m, inn - 1]
                + np.array(M['state'])[(inn - 1) * 9 + phase * 3 + bucket]
                + np.where(style == 1, np.array(M['spin_context'])[(inn - 1) * 3 + phase], 0.)
                + np.where(style == 0, venue[:, 1], 0.) + np.where(style == 1, venue[:, 2], 0.))
        # as era_check weights a newcomer's league mix: a ball counts twice when batter and bowler are both new
        weight = G.n[g] * sum(np.array([i not in M[r] for i in B.ids])[w[g]] for r, w in (('bat', G.bat), ('bowl', G.bowl)))
        part = []
        for role, who, flag in (('bat', G.bat[g], C['tail']), ('bowl', G.bowl[g], C['part'])):
            new, talent = M[role + '_new'], M[role]
            mix = tg.shares(who, lg, weight, C['P'])[0] @ np.array(new['league'])
            fresh = new['base'] + new['lower_role'] * flag + mix
            part.append(np.array([talent.get(i, x) for i, x in zip(B.ids, fresh)])[who])
        out[name] = base + part[0] + part[1], part[0], part[1]
    return out


def score(F, B, G, C, season, title):
    """t20_global_ridge.py's comparison on the season's balls. Returns the predictions."""
    rows = C['year'][G.match] == season
    if not rows.any():
        raise SystemExit(f'No {season} matches in the archives yet.')
    P = predict(F, B, G, C, rows)
    full = lambda x: np.bincount(np.flatnonzero(rows), weights=x, minlength=len(G.n))
    etas = {k: full(v[0]) for k, v in P.items()}
    parts = {k: [full(v[1]), full(v[2])] for k, v in P.items()}
    seen = {r: np.array([i in F['models']['Model B'][r] for i in B.ids])[w[rows]] for r, w in (('bat', G.bat), ('bowl', G.bowl))}
    print(f'\nShare of balls with a player rated before the season: batters {G.n[rows] @ seen["bat"] / G.n[rows].sum():.1%}, '
          f'bowlers {G.n[rows] @ seen["bowl"] / G.n[rows].sum():.1%}')
    tg.compare(title, G, C, rows, etas['Model B'], {'forecast': etas['forecast']}, F['models']['Model B']['phi'], parts)
    return etas


# ----------------------------------------------------------------------------- commands

def archive_facts(B, raw):
    out = {}
    for g, (name, file) in enumerate(tg.LEAGUES.items()):
        dates = [m['date'] for m in B.matches if m['league'] == g]
        out[name] = dict(matches=len(dates), last=max(dates), sha256=hashlib.sha256((raw / file).read_bytes()).hexdigest())
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('freeze', 'score', 'backtest'))
    ap.add_argument('--season', type=int, required=True)
    ap.add_argument('--raw-dir', type=Path, default=wb.ROOT / 'raw')
    ap.add_argument('--cache-dir', type=Path, default=None)
    ap.add_argument('--workers', type=int, default=2)
    args = ap.parse_args(argv)
    path, t0 = OUT / f't20_{args.season}.json', time.perf_counter()
    if args.command == 'freeze' and path.exists():
        raise SystemExit(f'{path} exists. A frozen forecast is never rewritten.')
    B = tg.load_all(args.raw_dir, args.cache_dir, args.workers)
    C = context(B)
    print(f'Read {len(B.matches):,} matches in {time.perf_counter() - t0:.0f}s, last {max(m["date"] for m in B.matches)}', flush=True)

    if args.command == 'score':
        F = json.loads(path.read_text(encoding='utf-8'))
        G = wb.contest_groups(B, wb.ball_values(B, np.array(F['grid'])))
        print(f'Frozen {F["meta"]["frozen_on"]}. {F["meta"]["rule"]}')
        score(F, B, G, C, args.season, f'FROZEN {args.season}')
        return

    V = wb.ball_values(B)
    G = wb.contest_groups(B, V)
    train = C['year'][G.match] < args.season
    if args.command == 'freeze' and (C['year'] >= args.season).any():
        raise SystemExit(f'The archives already hold matches from {args.season}: too late to freeze it.')
    F, audit = freeze(B, G, C, V, args.season, train)
    if args.command == 'backtest':
        F = json.loads(json.dumps(F, allow_nan=False))
        etas, rows = score(F, B, G, C, args.season, f'BACKTEST {args.season}'), C['year'][G.match] == args.season
        for name in MODELS:
            gap = np.abs(etas[name] - audit[name])[rows].max()
            print(f'  {name}: largest gap to the audit\'s own prediction {gap:.1e} runs a ball')
            if gap > 1e-9:
                raise SystemExit('The frozen numbers do not reproduce the audit.')
        return
    git = lambda *a: subprocess.run(['git', *a], cwd=wb.ROOT, capture_output=True, text=True, check=True).stdout.strip()
    code = [Path(__file__), Path(tg.__file__), Path(wb.__file__), wb.ROOT / 'data' / 'bowler_styles.csv']
    F = dict(meta=dict(script='scripts/t20_forecast_freeze.py freeze', season=args.season, frozen_on=time.strftime('%Y-%m-%d'),
                       rule=RULE, units='runs per ball; batter + is good, bowler + is bad (he concedes more)',
                       settings=dict(FORM_SD=tg.FORM_SD, FORM_KEEP=tg.FORM_KEEP, BASE_SHRINK=tg.BASE_SHRINK, XP_SD=tg.XP_SD),
                       leagues=tg.NAMES, commit=git('rev-parse', 'HEAD'),
                       code_sha256={p.name: hashlib.sha256(p.read_bytes().replace(b'\r\n', b'\n')).hexdigest() for p in code},
                       archives=archive_facts(B, args.raw_dir)), **F)
    OUT.mkdir(parents=True, exist_ok=True)
    wb.write_json(path, F)                         # allow_nan=False
    print(f'\nWrote {path} ({path.stat().st_size / 1024:.0f} KB): {len(F["players"]):,} players; {time.perf_counter() - t0:.0f}s')


if __name__ == '__main__':
    main()
