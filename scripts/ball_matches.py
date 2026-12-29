"""Every IPL match ball by ball, for the Change One Ball page (assets/replay-engine.js plays them on).

    python scripts/ball_matches.py [--raw-dir raw] [--cache-dir DIR] [--wp FILE]

Writes data/replay/matches.json (the match list, the players' factors and the match situation's, both from
draft_profiles.build on every season) and data/replay/<year>.json (that season's deliveries). A match is left out if it was
shortened, had no result or was decided by Duckworth-Lewis: the engine only knows twenty overs a side.

A delivery is five characters: striker and non-striker (places in the batting order), bowler (place in his side's list), all in
base 36, then two for its ending, a place in `endings`: [runs off the bat, extras, kind, who was out]. Kinds: 0 off the bat or
nothing, 1 wide, 2 no-ball, 3 byes or leg byes, 4 bowler's wicket, 5 run-out or other wicket, 6 wicket off a wide,
7 run-out off a no-ball. Who was out: 0 nobody, 1 striker, 2 non-striker. The state before a ball is what came
before it. A | starts a new over, because umpires now and then allow five balls or seven.

--wp also writes the WPA model's win probability before every ball, which scripts/replay_check.js holds the engine to.
"""
import argparse
import json
import pickle
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

import draft_profiles as dp
import t20_global_ridge as tg
import wb_ridge_model as wb
import wb_wpa as wpa

DIGITS = '0123456789abcdefghijklmnopqrstuvwxyz'
OUT = wb.ROOT / 'data' / 'replay'


def ending(dl):
    ex, bat = dl.get('extras', {}), dl['runs']['batter']
    outs = [w for w in dl.get('wickets', []) if w['kind'] not in wpa.NOT_OUT]
    who = 0 if not outs else 1 if outs[0]['player_out'] == dl['batter'] else 2
    bowlers = bool(outs) and outs[0]['kind'] in wpa.BOWLER_KINDS
    if 'wides' in ex:
        kind = 6 if outs else 1
    elif 'noballs' in ex:
        kind = 7 if outs else 2
    elif outs:
        kind = 4 if bowlers else 5
    else:
        kind = 3 if ex else 0
    return (bat, dl['runs']['extras'], kind, who)


def read_innings(inn, batting, bowling, pid, code_of):
    """One innings: batting order (as they came in, then the rest as listed), bowlers (as used, then the rest), the balls."""
    order, bowlers, balls, runs, down, legal = [], [], [], 0, 0, 0
    def place(l, n):
        if n not in l:
            l.append(n)
        return DIGITS[l.index(n)]
    for n, over in enumerate(inn.get('overs', [])):
        if n:
            balls.append('|')
        for dl in over['deliveries']:
            e = ending(dl)
            c = code_of.setdefault(e, len(code_of))
            balls.append(place(order, dl['batter']) + place(order, dl['non_striker']) + place(bowlers, dl['bowler']) + DIGITS[c // 36] + DIGITS[c % 36])
            runs += dl['runs']['total']
            down += e[3] > 0
            legal += e[2] not in (1, 2, 6, 7)
    rest = lambda used, xi: used + [n for n in xi if n not in used]
    return dict(bat=[pid(n) for n in rest(order, batting)], bowl=[pid(n) for n in rest(bowlers, bowling)], balls=''.join(balls),
                total=[runs, down, legal])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw-dir', type=Path, default=wb.ROOT / 'raw')
    ap.add_argument('--cache-dir', type=Path, default=None)
    ap.add_argument('--workers', type=int, default=2)
    ap.add_argument('--wp', type=Path, help="also write the WPA model's win probabilities here, for replay_check.js")
    ap.add_argument('--wpa', type=Path, help='the same win probabilities as wb_wpa.py --keep left them')
    ap.add_argument('--model', type=Path, help='the same model as draft_profiles.py --model left it a moment ago, instead of building it again')
    args = ap.parse_args(argv)
    t0 = time.perf_counter()
    source = args.raw_dir / wpa.ZIPS['IPL']

    # the WPA model, for the ball that swung each match most
    if args.wpa:
        at_match, W, before, after = pickle.loads(args.wpa.read_bytes())
    else:
        a, W, _, teams = wpa.read_format(source, 'IPL')
        par = wpa.match_par(W, 'IPL')
        model = wpa.WinModel(120, a, W, par, float(par.mean()), np.ones(len(W), bool))
        at_match, (before, after, _, _) = a['m'], wpa.ball_values(model, a, par)
    edges = np.searchsorted(at_match, np.arange(len(W) + 1))
    at = {mid.split(':')[1]: i for i, mid in enumerate(W.mid)}
    print(f'WPA model read: {time.perf_counter() - t0:.0f}s', flush=True)

    B = tg.load_all(args.raw_dir, args.cache_dir, args.workers)
    byes, stumped, _ = dp.extras_and_keepers(args.raw_dir)
    last = int(max(m['year'] for m in B.matches))
    M = pickle.loads(args.model.read_bytes()) if args.model else dp.build(B, byes, np.ones(len(B.matches), bool), last + 1)
    ipl = {m['id']: m for m in B.matches if m['league'] == 0}
    print(f'Players rated: {time.perf_counter() - t0:.0f}s', flush=True)

    code_of, seasons, index, used, probs = {}, defaultdict(dict), [], set(), {}
    for stem, d in wb.read_matches(source):
        info, out = d['info'], d['info'].get('outcome', {})
        innings = [i for i in d.get('innings', []) if not i.get('super_over')][:2]
        if len(innings) < 2 or info.get('overs') != 20 or out.get('method') or out.get('result') == 'no result' or innings[1].get('target', {}).get('overs', 20) != 20:
            continue
        people = info['registry']['people']
        pid = lambda n: people.get(n) or 'name:' + n
        sides = [i['team'] for i in innings]
        two = [read_innings(inn, info['players'][sides[k]], info['players'][sides[1 - k]], pid, code_of) for k, inn in enumerate(innings)]
        lo, hi = edges[at[stem]], edges[at[stem] + 1]
        if hi - lo != sum(len(x['balls'].replace('|', '')) for x in two) // 5:
            raise SystemExit(f'{stem}: the two readers disagree on the deliveries')
        year = int(str(info['dates'][0])[:4])
        m = ipl[stem]
        env = np.log(M['F']['season'][m['year'] - 2000] * M['F']['ground'][M['venues'].index(m['venue'])])
        seasons[year][stem] = [[x['bat'], x['bowl'], x['balls']] for x in two]
        used.update(i for x in two for i in x['bat'] + x['bowl'])
        winner = out.get('winner') or out.get('eliminator')
        swing = np.abs(after[lo:hi] - before[lo:hi])
        by = out.get('by', {})
        index.append(dict(id=stem, date=str(info['dates'][0]), year=year, sides=sides, totals=[x['total'] for x in two],
                          won=sides.index(winner), tie=int(out.get('result') == 'tie'), by=[by.get('runs', 0), by.get('wickets', 0)],
                          stage=(info.get('event') or {}).get('stage', ''), ground=m['venue'], key=int(swing.argmax()), swing=round(100 * float(swing.max())),
                          env=np.round(env, 3).tolist()))
        probs[stem] = np.round(before[lo:hi], 4).tolist()
    if len(code_of) >= 36 * 36:
        raise SystemExit('Too many kinds of ending for two characters')

    rows = dp.player_rows(M, B, stumped, sorted(used & set(B.ids)))
    names = {i: n for i, n in zip(B.ids, B.names)}
    lost = used - set(B.ids)                              # picked but never batted or bowled anywhere: named, rated as unknown
    if lost:
        for stem, d in wb.read_matches(source):
            for n, i in d['info']['registry']['people'].items():
                if i in lost:
                    names[i] = n
    keep = ('id', 'name', 'pos', 'wide', 'batf', 'bowlf', 'type')
    players = [{k: r[k] for k in keep if k in r} for r in rows] + [dict(id=i, name=names[i], pos=11, wide=1) for i in sorted(lost)]
    index.sort(key=lambda x: (x['date'], x['id']))
    OUT.mkdir(parents=True, exist_ok=True)
    wb.write_json(OUT / 'matches.json', dict(
        tables=dp.situation_tables(M), players=players, matches=index, endings=[list(e) for e in code_of],
        meta=dict(script='scripts/ball_matches.py', matches=len(index), last=max(x['date'] for x in index))))
    for year, games in seasons.items():
        wb.write_json(OUT / f'{year}.json', games)
    if args.wp:
        args.wp.write_text(json.dumps(probs))
    size = sum(f.stat().st_size for f in OUT.glob('*.json')) / 1e6
    print(f'Wrote {len(index):,} of {len(W):,} matches, {len(players)} players ({len(lost)} without a ball), {len(code_of)} endings; {size:.1f} MB; {time.perf_counter() - t0:.0f}s')


if __name__ == '__main__':
    main()
