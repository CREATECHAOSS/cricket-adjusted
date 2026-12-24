"""Reads men's Tests from Cricsheet's ZIP into compact arrays, one entry per delivery, for scripts/fiveday_profiles.py."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cricsheet_io import matches  # noqa: E402
from ridge_model import BOWLER_OUTS, NOT_OUTS, host_country  # noqa: E402

COLS = dict(match='i2', inn='i1', over='i2', bat='i2', bowl='i2', runs='i1', wide='i1', noball='i1', bye='i1', out='i1', out_striker='i1')


class Balls(dict):
    """Arrays per delivery (COLS) plus: matches (facts), ids and names (players, by code)."""


def read(raw, cache=None):
    path = Path(raw) / 'tests_json.zip'
    store = Path(cache) / 'fiveday_balls.npz' if cache else None
    stamp = f'{path.stat().st_size}-3'
    if store and store.exists():
        with np.load(store, allow_pickle=False) as z:
            extra = json.loads(str(z['extra']))
            if extra['stamp'] == stamp:
                B = Balls({k: z[k] for k in COLS})
                B.matches, B.ids, B.names = extra['matches'], extra['ids'], extra['names']
                return B
    rows = {k: [] for k in COLS}
    code, names, facts = {}, [], []
    for stem, d in matches(path, supplemental=False):
        info = d['info']
        if info.get('gender') != 'male' or info.get('match_type') != 'Test':
            continue
        facts.append((str(info['dates'][0]), stem, d))
        if len(facts) % 100 == 0:
            facts[-100:] = [_match(x, rows, code, names) for x in facts[-100:]]
    tail = len(facts) % 100
    if tail:
        facts[-tail:] = [_match(x, rows, code, names) for x in facts[-tail:]]
    B = Balls({k: np.array([v for part in rows[k] for v in part], dtype=t) for k, t in COLS.items()})
    # oldest first
    order = sorted(range(len(facts)), key=lambda i: (facts[i]['date'], facts[i]['id']))
    place = np.empty(len(order), int)
    place[order] = np.arange(len(order))
    B['match'] = place[B['match']].astype('i2')
    move = np.argsort(B['match'], kind='stable')
    for k in COLS:
        B[k] = B[k][move]
    B.matches, B.ids, B.names = [facts[i] for i in order], list(code), names
    if store:
        store.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(store, extra=json.dumps(dict(stamp=stamp, matches=B.matches, ids=B.ids, names=B.names)), **B)
    return B


def _match(item, rows, code, names):
    date, stem, d = item
    info, m = d['info'], len(rows['match'])
    people, teams = info['registry']['people'], info['teams']

    def pid(name):
        i = people[name]
        if i not in code:
            code[i] = len(names)
            names.append(name)
        return code[i]
    out = {k: [] for k in COLS}
    innings, subs, stumped = [], set(), []
    for n, inn in enumerate([i for i in d.get('innings', []) if not i.get('super_over')][:4]):
        total, wickets, order = 0, 0, []
        for over in inn.get('overs', []):
            for b in over['deliveries']:
                ex = b.get('extras', {})
                for r in b.get('replacements', {}).get('match', []):
                    subs.add(r['in'])
                total += b['runs']['total']
                kind, striker = 0, 1
                for w in b.get('wickets', []):
                    if w['kind'] in NOT_OUTS:
                        continue
                    wickets += 1
                    if w['kind'] == 'stumped':
                        stumped += [pid(f['name']) for f in w.get('fielders', []) if 'name' in f and not f.get('substitute')]
                    kind, striker = (1 if w['kind'] in BOWLER_OUTS else 2), int(w['player_out'] == b['batter'])
                for who in (b['batter'], b['non_striker']):
                    if who not in order:
                        order.append(who)
                for k, v in (('match', m), ('inn', n), ('over', over['over']), ('bat', pid(b['batter'])), ('bowl', pid(b['bowler'])),
                             ('runs', b['runs']['batter']), ('wide', ex.get('wides', 0)), ('noball', ex.get('noballs', 0)),
                             ('bye', ex.get('byes', 0) + ex.get('legbyes', 0)), ('out', kind), ('out_striker', striker)):
                    out[k].append(v)
        total += sum(inn.get('penalty_runs', {}).values())
        innings.append(dict(team=teams.index(inn['team']), runs=total, wickets=wickets, overs=len(inn.get('overs', [])),
                            declared=bool(inn.get('declared')), order=[pid(x) for x in order]))
    for k in COLS:
        rows[k].append(out[k])
    o, venue = info.get('outcome', {}), info.get('venue') or 'Unknown'
    result = teams.index(o['winner']) if 'winner' in o else {'draw': 2, 'tie': 3}.get(o.get('result'), 4)
    xi = [[pid(n) for n in info['players'][t] if n not in subs] for t in teams]
    return dict(id=stem, date=date, year=int(date[:4]), days=len(info['dates']), teams=teams, venue=venue.split(',')[0].strip(), city=info.get('city') or '',
                host=host_country(info.get('city'), venue), result=result, innings=innings, xi=xi, stumped=stumped)
