"""IPL franchise stints: every player's batting and bowling split by the franchise they played for.

Reads data/white-ball/wb_ml_IPL.json (wb_model.py: one row per player per match, already carrying the player's side) and
writes data/white-ball/wb_ipl_stints.json, which the white-ball page fetches only for Player Lab's Franchise Stints
table. Nothing is refitted: a stint is the sum of the player's match rows for that franchise, so the stints of a player
add up exactly to the career totals the page's tables show.

Renamed franchises are one franchise, with the same aliases as the True Talent ratings (wb_ridge_model.TEAM_ALIASES):
Delhi Daredevils -> Delhi Capitals, Kings XI Punjab -> Punjab Kings, Royal Challengers Bangalore -> Royal Challengers
Bengaluru, Rising Pune Supergiants -> Rising Pune Supergiant. Different clubs stay apart (Deccan Chargers and Sunrisers
Hyderabad, Gujarat Lions and Gujarat Titans, Pune Warriors and Rising Pune Supergiant).

Output (column tables, indexes into its own `teams` and into the `players` list of wb_ml_IPL.json, which it copies):
  teams         franchise names (canonical)
  players       player names, the same order as wb_ml_IPL.json
  player_teams  per player, the franchises played for, most balls (faced + bowled) first
  bat / bowl    one row per (player, franchise): first and last season, innings or matches, the summed counts and the
                summed Runs Added overall and per phase (pp / mid / death), from which the page derives average,
                strike rate or economy, Runs Added per 100 balls, Dot % and Bdry %.

    python scripts/wb_ipl_stints.py                      # write the file
    python scripts/wb_ipl_stints.py --audit              # also print the sum-check and spot checks
    python scripts/wb_ipl_stints.py --audit --raw raw/ipl_json.zip   # and check balls and runs against Cricsheet itself
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wb_ridge_model import TEAM_ALIASES  # noqa: E402  (one alias table for every IPL file)

ROOT = Path(__file__).resolve().parent.parent
ML = ROOT / 'data' / 'white-ball' / 'wb_ml_IPL.json'
OUT = ROOT / 'data' / 'white-ball' / 'wb_ipl_stints.json'
BAT_SUM = ['runs', 'balls', 'outs', 'v', 'v_pp', 'b_pp', 'v_mid', 'b_mid', 'v_death', 'b_death', 'f4', 'f6', 'dot']
BOWL_SUM = ['balls', 'conc', 'wkts', 'v', 'v_pp', 'b_pp', 'v_mid', 'b_mid', 'v_death', 'b_death', 'dot', 'c4', 'c6']
BAT_COLS = ['p', 't', 'y0', 'y1', 'inns'] + BAT_SUM
BOWL_COLS = ['p', 't', 'y0', 'y1', 'mat'] + BOWL_SUM
CODES = {'Chennai Super Kings': 'CSK', 'Deccan Chargers': 'DCH', 'Delhi Capitals': 'DC', 'Gujarat Lions': 'GL',
         'Gujarat Titans': 'GT', 'Kochi Tuskers Kerala': 'KTK', 'Kolkata Knight Riders': 'KKR', 'Lucknow Super Giants': 'LSG',
         'Mumbai Indians': 'MI', 'Pune Warriors': 'PWI', 'Punjab Kings': 'PBKS', 'Rajasthan Royals': 'RR',
         'Rising Pune Supergiant': 'RPS', 'Royal Challengers Bengaluru': 'RCB', 'Sunrisers Hyderabad': 'SRH'}


def franchise(name: str) -> str:
    return TEAM_ALIASES.get(name, name)


def build(ml: dict) -> dict:
    raw_teams = ml['teams']
    teams = sorted({franchise(t) for t in raw_teams})
    tix = {t: i for i, t in enumerate(teams)}
    fr = [tix[franchise(t)] for t in raw_teams]          # raw Cricsheet team index -> franchise index
    year = [m[ml['match_cols'].index('year')] for m in ml['matches']]

    def stints(rows, cols, sums, count):
        c = {k: i for i, k in enumerate(cols)}
        acc = {}
        for r in rows:
            key = (r[c['p']], fr[r[c['t']]])
            a = acc.get(key)
            if a is None:
                a = acc[key] = dict({k: 0 for k in sums}, y0=9999, y1=0, n=0)
            for k in sums:
                a[k] += r[c[k]]
            y = year[r[c['m']]]
            a['y0'], a['y1'] = min(a['y0'], y), max(a['y1'], y)
            a['n'] += count(r, c)
        return acc

    # An innings is a match where the batter faced a ball or was out (as the page's tables count it); a bowler's
    # match is any match with a bowling row.
    bat = stints(ml['bat'], ml['bat_cols'], BAT_SUM, lambda r, c: int(r[c['balls']] > 0 or r[c['outs']] > 0))
    bowl = stints(ml['bowl'], ml['bowl_cols'], BOWL_SUM, lambda r, c: 1)

    load = defaultdict(lambda: defaultdict(lambda: [0, 0]))   # player -> franchise -> [balls, matches]
    for acc in (bat, bowl):
        for (p, t), a in acc.items():
            load[p][t][0] += a['balls']
            load[p][t][1] += a['n']
    player_teams = [sorted(load[p], key=lambda t: (-load[p][t][0], -load[p][t][1], teams[t])) for p in range(len(ml['players']))]

    def table(acc, cols):
        out = []
        for (p, t), a in sorted(acc.items()):
            row = [p, t, a['y0'], a['y1'], a['n']]
            row += [round(a[k], 3) if isinstance(a[k], float) else a[k] for k in cols[5:]]
            out.append(row)
        return out

    meta = [dict(label='Model', value='scripts/wb_ipl_stints.py in the GitHub repo: per-franchise sums of wb_ml_IPL.json, renamed franchises merged as in wb_ridge_model.TEAM_ALIASES'),
            dict(label='Input', value=f"wb_ml_IPL.json: {len(ml['matches'])} IPL matches, {len(ml['players'])} players")]
    return dict(meta=meta, teams=teams, players=ml['players'], player_teams=player_teams,
                bat_cols=BAT_COLS, bat=table(bat, BAT_COLS), bowl_cols=BOWL_COLS, bowl=table(bowl, BOWL_COLS))


# ----------------------------------------------------------------------------- audit

def _idx(cols):
    return {k: i for i, k in enumerate(cols)}


def career_totals(ml):
    """The page's career view: every match row of a player summed, whatever the side."""
    bat, bowl = defaultdict(lambda: [0, 0, 0.0]), defaultdict(lambda: [0, 0, 0, 0.0])
    c, w = _idx(ml['bat_cols']), _idx(ml['bowl_cols'])
    for r in ml['bat']:
        a = bat[r[c['p']]]; a[0] += r[c['balls']]; a[1] += r[c['runs']]; a[2] += r[c['v']]
    for r in ml['bowl']:
        a = bowl[r[w['p']]]; a[0] += r[w['balls']]; a[1] += r[w['conc']]; a[2] += r[w['wkts']]; a[3] += r[w['v']]
    return bat, bowl


def sum_check(ml, st):
    bat, bowl = career_totals(ml)
    c, w = _idx(st['bat_cols']), _idx(st['bowl_cols'])
    sb, sw = defaultdict(lambda: [0, 0, 0.0]), defaultdict(lambda: [0, 0, 0, 0.0])
    for r in st['bat']:
        a = sb[r[c['p']]]; a[0] += r[c['balls']]; a[1] += r[c['runs']]; a[2] += r[c['v']]
    for r in st['bowl']:
        a = sw[r[w['p']]]; a[0] += r[w['balls']]; a[1] += r[w['conc']]; a[2] += r[w['wkts']]; a[3] += r[w['v']]
    bad_bat = [p for p in bat if bat[p][:2] != sb[p][:2] or abs(bat[p][2] - sb[p][2]) > 0.01]
    bad_bowl = [p for p in bowl if bowl[p][:3] != sw[p][:3] or abs(bowl[p][3] - sw[p][3]) > 0.01]
    print('Sum-check: stints vs the page\'s IPL career totals (wb_ml_IPL.json)')
    print(f"  batting : {len(bat) - len(bad_bat)}/{len(bat)} players match on balls and runs (Runs Added within 0.01)"
          f" | balls {sum(v[0] for v in sb.values()):,} vs {sum(v[0] for v in bat.values()):,}, runs {sum(v[1] for v in sb.values()):,} vs {sum(v[1] for v in bat.values()):,}")
    print(f"  bowling : {len(bowl) - len(bad_bowl)}/{len(bowl)} players match on balls, runs conceded and wickets"
          f" | balls {sum(v[0] for v in sw.values()):,} vs {sum(v[0] for v in bowl.values()):,}, wkts {sum(v[2] for v in sw.values()):,} vs {sum(v[2] for v in bowl.values()):,}")
    return not bad_bat and not bad_bowl


def raw_check(ml, st, src):
    """Balls faced, runs, legal balls bowled and bowler's wickets per (player, franchise), straight from Cricsheet, the
    way parse_wb.py and wb_model.py count them (men's IPL, first two innings, no super overs)."""
    from cricsheet_io import matches
    BOWLER_KINDS = {'bowled', 'caught', 'lbw', 'stumped', 'caught and bowled', 'hit wicket'}
    rb, rw, n = defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0]), 0
    for _, d in matches(src):
        i = d['info']
        if i.get('gender') != 'male':
            continue
        n += 1
        teams, k = i['teams'], 0
        for inn in d.get('innings', []):
            if inn.get('super_over'):
                continue
            k += 1
            if k > 2:
                break
            bat_t = franchise(inn['team'])
            bowl_t = franchise(teams[1] if inn['team'] == teams[0] else teams[0])
            for ov in inn.get('overs', []):
                for dl in ov['deliveries']:
                    ex = dl.get('extras', {})
                    wide, nb = 'wides' in ex, 'noballs' in ex
                    a = rb[(dl['batter'], bat_t)]
                    a[0] += int(not wide); a[1] += dl['runs']['batter']
                    b = rw[(dl['bowler'], bowl_t)]
                    b[0] += int(not (wide or nb))
                    wk = dl.get('wickets', [])
                    b[1] += int(bool(wk) and wk[0]['kind'] in BOWLER_KINDS)
    P, T = st['players'], st['teams']
    c, w = _idx(st['bat_cols']), _idx(st['bowl_cols'])
    sb = {(P[r[c['p']]], T[r[c['t']]]): [r[c['balls']], r[c['runs']]] for r in st['bat']}
    sw = {(P[r[w['p']]], T[r[w['t']]]): [r[w['balls']], r[w['wkts']]] for r in st['bowl']}
    rb = {k: v for k, v in rb.items() if v != [0, 0]}
    rw = {k: v for k, v in rw.items() if v != [0, 0]}
    sb0 = {k: v for k, v in sb.items() if v != [0, 0]}
    sw0 = {k: v for k, v in sw.items() if v != [0, 0]}
    bad_b = [k for k in set(rb) | set(sb0) if rb.get(k) != sb0.get(k)]
    bad_w = [k for k in set(rw) | set(sw0) if rw.get(k) != sw0.get(k)]
    print(f'Cricsheet cross-check ({n} men\'s IPL matches in {src}; wb_ml_IPL.json has {len(ml["matches"])}):')
    print(f'  batting stints : {len(rb) - len(bad_b)}/{len(rb)} (player, franchise) pairs match on balls faced and runs')
    print(f'  bowling stints : {len(rw) - len(bad_w)}/{len(rw)} pairs match on legal balls and bowler\'s wickets')
    for k in sorted(bad_b)[:5]:
        print('   bat mismatch', k, 'raw', rb.get(k), 'stints', sb0.get(k))
    for k in sorted(bad_w)[:5]:
        print('   bowl mismatch', k, 'raw', rw.get(k), 'stints', sw0.get(k))


def show_player(st, name):
    P, T = st['players'], st['teams']
    if name not in P:
        print(f'  {name}: not in the IPL data'); return
    p = P.index(name)
    c, w = _idx(st['bat_cols']), _idx(st['bowl_cols'])
    print(f"\n  {name} — franchises by balls played: {' > '.join(CODES[T[t]] for t in st['player_teams'][p])}")
    bat = [r for r in st['bat'] if r[c['p']] == p and r[c['balls']] > 0]
    bowl = [r for r in st['bowl'] if r[w['p']] == p and r[w['balls']] > 0]
    order = {t: i for i, t in enumerate(st['player_teams'][p])}
    if bat:
        print('    BAT  team  years      inns  balls  runs   avg     SR    RA     RA/100  dot%  bdry%  PP/100  Mid/100  Death/100')
        for r in sorted(bat, key=lambda r: order[r[c['t']]]):
            print('    ' + _bat_line(r, c, CODES[T[r[c['t']]]]))
        print('    ' + _bat_line(_total(bat, st['bat_cols'], BAT_SUM, 'inns'), c, 'ALL'))
    if bowl:
        print('    BOWL team  years      mat   balls  wkts   avg     econ  RS     RS/100  dot%  bdry%  PP/100  Mid/100  Death/100')
        for r in sorted(bowl, key=lambda r: order[r[w['t']]]):
            print('    ' + _bowl_line(r, w, CODES[T[r[w['t']]]]))
        print('    ' + _bowl_line(_total(bowl, st['bowl_cols'], BOWL_SUM, 'mat'), w, 'ALL'))


def _total(rows, cols, sums, n):
    c = _idx(cols)
    t = [None] * len(cols)
    t[c['y0']] = min(r[c['y0']] for r in rows); t[c['y1']] = max(r[c['y1']] for r in rows)
    t[c[n]] = sum(r[c[n]] for r in rows)
    for k in sums:
        t[c[k]] = sum(r[c[k]] for r in rows)
    return t


def _ph(v, b):
    return f'{100 * v / b:+7.1f}' if b >= 60 else '      —'


def _bat_line(r, c, code):
    b, runs, outs = r[c['balls']], r[c['runs']], r[c['outs']]
    avg = f'{runs / outs:6.1f}' if outs else '     —'
    return (f"     {code:<5} {r[c['y0']]}–{r[c['y1']]}  {r[c['inns']]:4d} {b:6d} {runs:5d} {avg} {100 * runs / b:6.1f} {r[c['v']]:+7.1f} {100 * r[c['v']] / b:+6.2f}"
            f"  {100 * r[c['dot']] / b:4.1f}  {100 * (r[c['f4']] + r[c['f6']]) / b:4.1f}  {_ph(r[c['v_pp']], r[c['b_pp']])}  {_ph(r[c['v_mid']], r[c['b_mid']])}   {_ph(r[c['v_death']], r[c['b_death']])}")


def _bowl_line(r, w, code):
    b, conc, wk = r[w['balls']], r[w['conc']], r[w['wkts']]
    avg = f'{conc / wk:6.1f}' if wk else '     —'
    return (f"     {code:<5} {r[w['y0']]}–{r[w['y1']]}  {r[w['mat']]:4d} {b:6d} {wk:5d} {avg} {6 * conc / b:6.2f} {r[w['v']]:+7.1f} {100 * r[w['v']] / b:+6.2f}"
            f"  {100 * r[w['dot']] / b:4.1f}  {100 * (r[w['c4']] + r[w['c6']]) / b:4.1f}  {_ph(r[w['v_pp']], r[w['b_pp']])}  {_ph(r[w['v_mid']], r[w['b_mid']])}   {_ph(r[w['v_death']], r[w['b_death']])}")


def top_for(st, team, n=5, b_min=500, w_min=480):
    P, T = st['players'], st['teams']
    t = T.index(team)
    c, w = _idx(st['bat_cols']), _idx(st['bowl_cols'])
    bat = sorted((r for r in st['bat'] if r[c['t']] == t and r[c['balls']] >= b_min), key=lambda r: -r[c['v']])[:n]
    bowl = sorted((r for r in st['bowl'] if r[w['t']] == t and r[w['balls']] >= w_min), key=lambda r: -r[w['v']])[:n]
    print(f'\n  {CODES[team]} stint only — top {n} batters ({b_min}+ balls for {CODES[team]}) and bowlers ({w_min}+ balls), by Runs Added / runs saved')
    for r in bat:
        print(f"    bat  {P[r[c['p']]]:<18} {r[c['y0']]}–{r[c['y1']]}  {r[c['balls']]:5d} balls {r[c['runs']]:5d} runs  SR {100 * r[c['runs']] / r[c['balls']]:5.1f}  RA {r[c['v']]:+7.1f}  RA/100 {100 * r[c['v']] / r[c['balls']]:+5.2f}")
    for r in bowl:
        print(f"    bowl {P[r[w['p']]]:<18} {r[w['y0']]}–{r[w['y1']]}  {r[w['balls']]:5d} balls {r[w['wkts']]:4d} wkts  econ {6 * r[w['conc']] / r[w['balls']]:5.2f}  RS {r[w['v']]:+7.1f}  RS/100 {100 * r[w['v']] / r[w['balls']]:+5.2f}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--audit', action='store_true', help='print the sum-check and spot checks')
    ap.add_argument('--raw', help='Cricsheet IPL ZIP or folder to cross-check balls and runs against')
    a = ap.parse_args(argv)
    with open(ML, encoding='utf-8') as f:
        ml = json.load(f)
    st = build(ml)
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(st, f, separators=(',', ':'), allow_nan=False)
    multi = sum(len(t) > 1 for t in st['player_teams'])
    print(f"wrote {OUT.relative_to(ROOT)}: {os.path.getsize(OUT):,} bytes; {len(st['teams'])} franchises, "
          f"{len(st['bat'])} batting and {len(st['bowl'])} bowling stints; {multi} of {len(st['players'])} players played for 2+ franchises")
    if not a.audit:
        return 0
    print('\nRaw Cricsheet team names -> franchise:')
    for t in ml['teams']:
        if franchise(t) != t:
            print(f'  {t} -> {franchise(t)}')
    print('  kept apart: Deccan Chargers / Sunrisers Hyderabad, Gujarat Lions / Gujarat Titans, Pune Warriors / Rising Pune Supergiant')
    ok = sum_check(ml, st)
    if a.raw:
        raw_check(ml, st, a.raw)
    for name in ('CH Gayle', 'KL Rahul', 'SN Thakur'):
        show_player(st, name)
    for team in ('Chennai Super Kings', 'Mumbai Indians'):
        top_for(st, team)
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
