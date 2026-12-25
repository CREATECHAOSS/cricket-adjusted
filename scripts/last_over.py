"""The Last Over's data: every IPL chase that came down to its last over, from data/replay (scripts/ball_matches.py).

    python scripts/last_over.py      # writes data/last-over/chases.json

A chase is kept when its side needed 4 to 24 from the 20th over with a wicket in hand, plus the famous ones below that start
part-way through the over. Everything in the file happened: the target, who was batting, who bowled and how each ball ended.
A player's two numbers are the ball engine's (assets/draft-engine.js): runs a ball better than an average batter or bowler at the
end of an innings.
"""
import csv
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'data' / 'last-over' / 'chases.json'
LOW, HIGH = 4, 24
WIDE, NOBALL, BYE, WICKET, RUNOUT, WIDE_OUT, NOBALL_OUT = range(1, 8)
FAMOUS = [   # match, balls of the over already gone, title
    ('1359487', 1, 'Rinku Singh’s five sixes'),
    ('1181768', 0, 'Malinga’s final over'),
    ('981005', 0, 'Dhoni needs 23'),
    ('1082650', 0, 'Pune’s final to lose'),
    ('548381', 0, 'Kolkata’s first title'),
    ('336040', 0, 'The first final'),
    ('1304086', 0, 'Tewatia and Rashid need 22'),
    ('1304062', 0, 'Two balls, two sixes'),
    ('501267', 0, 'Mumbai need 21'),
    ('1254116', 0, 'Ashwin’s two in two'),
    ('1254111', 0, 'Tyagi defends four'),
    ('419159', 0, 'Dhoni at Dharamsala'),
]


def bucket(cuts, x):
    return sum(x >= c for c in cuts)


def worths(tables):
    """The engine's worth() for the end of an innings: runs a ball a player's factors add to an average ball."""
    over = 17
    q = [math.exp(b + o + w) for b, o, w in zip(tables['base'], tables['over'][over], tables['wickets'][bucket(tables['cuts']['fine'], over) * 10 + 5])]
    ref = sum(x * v for x, v in zip(q, tables['value'])) / sum(q)

    def worth(factors):
        x = [a * math.exp(f / 100) for a, f in zip(q, factors)]
        return sum(a * v for a, v in zip(x, tables['value'])) / sum(x) - ref
    return worth


def label(bat, extra, kind, out):
    if kind == WICKET:
        return 'W'
    if kind in (WIDE, WIDE_OUT):
        return f'{extra}wd' + (' run out' if out else '')
    if kind in (NOBALL, NOBALL_OUT):
        return f'{bat + extra}nb' + (' run out' if out else '')
    if kind == BYE:
        return f'{extra}b'
    return f'{bat}' + (' run out' if out else '')


def build():
    data = json.loads((ROOT / 'data' / 'replay' / 'matches.json').read_text(encoding='utf-8'))
    who, worth, seasons, famous = {p['id']: p for p in data['players']}, worths(data['tables']), {}, {m: (gone, title) for m, gone, title in FAMOUS}
    with open(ROOT / 'data' / 'bowler_styles.csv', encoding='utf-8', newline='') as f:
        spin = {r['cricsheet_id'] for r in csv.DictReader(f) if r['style'] == 'Spin'}
    players, place, chases = [], {}, []

    def number(pid):
        if pid not in place:
            p = who[pid]
            place[pid] = len(players)
            players.append([p['name'], round(worth(p['batf'][2]), 3) if p.get('batf') else 0, round(-worth(p['bowlf'][2]), 3) if p.get('bowlf') else 0,
                            p.get('wide', 1), int(pid in spin)])
        return place[pid]

    for m in data['matches']:
        if m['year'] not in seasons:
            seasons[m['year']] = json.loads((ROOT / 'data' / 'replay' / f'{m["year"]}.json').read_text(encoding='utf-8'))
        bat, bowl, text = seasons[m['year']][m['id']][1]
        overs = [[(int(o[j], 36), int(o[j + 1], 36), int(o[j + 2], 36), *data['endings'][int(o[j + 3:j + 5], 36)]) for j in range(0, len(o), 5)] for o in text.split('|')]
        if len(overs) < 20:
            continue
        gone, title = famous.get(m['id'], (0, ''))
        before, last = [b for o in overs[:19] for b in o] + overs[19][:gone], overs[19][gone:]
        runs, wickets = sum(b[3] + b[4] for b in before), sum(b[6] > 0 for b in before)
        need, legal = m['totals'][0][0] + 1 - runs, sum(b[5] not in (WIDE, NOBALL, WIDE_OUT, NOBALL_OUT) for b in overs[19][:gone])
        if wickets > 9 or not (LOW <= need <= HIGH or title):
            continue
        s, p, b = last[0][:3]
        score = {k: [sum(x[3] for x in before if x[0] == k), sum(x[0] == k and x[5] not in (WIDE, WIDE_OUT) for x in before)] for k in (s, p)}
        following = max(max(x[:2]) for x in before + last[:1]) + 1
        out = sum(x[6] > 0 for x in last)
        chases.append(dict(
            id=m['id'], date=m['date'], team=m['sides'][1], field=m['sides'][0], ground=m['ground'], **({'stage': m['stage']} if m['stage'] else {}), **({'title': title} if title else {}),
            need=need, balls=6 - legal, runs=runs, out=wickets, bat=[number(bat[i]) for i in (s, p, *range(following, following + 9 - wickets)) if i < len(bat)],
            score=[score[s], score[p]], bowler=number(bowl[b]),
            real=[[number(bat[x[0]]), number(bowl[x[2]]), label(*x[3:]), x[3] + x[4]] for x in last],
            made=sum(x[3] + x[4] for x in last), lost=out, won='tie' if m['tie'] else 'yes' if m['won'] == 1 else 'no'))
    order = [m for m, _, _ in FAMOUS]
    assert {c['id'] for c in chases if 'title' in c} == set(order), 'a famous chase is missing'
    return dict(meta=dict(script='scripts/last_over.py', chases=len(chases), last=data['meta']['last']), famous=order, players=players, chases=chases[::-1])


if __name__ == '__main__':
    d = build()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    print(f'{len(d["chases"])} chases, {len(d["players"])} players, {OUT.stat().st_size / 1024:.0f} KB')
