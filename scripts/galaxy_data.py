"""The compact file behind the player galaxy page (galaxy/): data/galaxy/players.json.

Every man with MIN_TESTS or more Tests, from data/tests/hist_tests_careers.json (hist_tests.py). No new rating is made here: `bat`
and `bowl` are the published career batting and bowling PNI, each divided by his Tests, so the two add up to the PNI per Test of the
All-Round table on the Tests page. A man who never bowled has a bowling figure of 0, as in that table.

`lab` is his name in Player Lab when he is in the ball-by-ball file (2001 on), so the page can link to him; otherwise null.
`teams` starts with the side he played most for. `tests_by_year` counts the men's Tests that began in each year.

    python scripts/galaxy_data.py            # after hist_tests.py and xmodel.py
"""
from collections import Counter
import json
from pathlib import Path
import packed

ROOT = Path(__file__).resolve().parent.parent
TESTS, OUT = ROOT / 'data' / 'tests', ROOT / 'data' / 'galaxy' / 'players.json'
MIN_TESTS = 10
COPIED = ['id', 'name', 'teams', 'first', 'last', 'tests', 'inns', 'runs', 'avg', 'c100', 'balls_bowled', 'wkts', 'bowl_avg', 'w5']


def tests_for(box):
    """{(player id, team): Tests}, from everyone who batted or bowled in them."""
    seen = set()
    for side in ('bat', 'bowl'):
        p, m, t = (box[f'{side}_cols'].index(k) for k in ('p', 'm', 't'))
        seen |= {(r[p], r[m], r[t]) for r in box[side]}
    return Counter((box['player_ids'][p], box['teams'][t]) for p, _, t in seen)


def build(careers, box, in_lab):
    cols, rows, caps = careers['rows']['all']['cols'], [], tests_for(box)
    for r in (dict(zip(cols, row)) for row in careers['rows']['all']['data']):
        if r['tests'] < MIN_TESTS:
            continue
        # The one-off ICC World XI Test of 2005 is in his record, but it isn't his side.
        r['teams'] = sorted((t for t in r['teams'] if t != 'ICC World XI'), key=lambda t: -caps[r['id'], t])
        out = {k: r[k] for k in COPIED}
        out['bat'], out['bowl'] = (round((r[k] or 0) / r['tests'], 2) for k in ('bat_pni', 'bowl_pni'))
        out['total'], out['lab'] = r['pni_test'], r['cs'] if r['cs'] in in_lab else None
        rows.append(out)
    rows.sort(key=lambda r: (-r['total'], r['id']))
    years = Counter(m[box['match_cols'].index('year')] for m in box['matches'])
    return dict(meta=dict(source='data/tests/hist_tests_careers.json', layer=careers['meta']['layer'], min_tests=MIN_TESTS, players=len(rows),
                          everyone=len(careers['rows']['all']['data']), tests=len(box['matches'])),
                tests_by_year={str(y): years[y] for y in sorted(years)}, cols=list(rows[0]), players=[list(r.values()) for r in rows])


def main():
    read = lambda name: packed.loads((TESTS / name).read_text(encoding='utf-8'))
    out = build(read('hist_tests_careers.json'), read('hist_tests_box.json'), set(read('tests_matchlevel.json')['players']))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    head = {k: v for k, v in out.items() if k != 'players'}
    lines = ',\n'.join(json.dumps(p, ensure_ascii=False, separators=(',', ':')) for p in out['players'])     # a line per man: small diffs
    text = json.dumps(head, ensure_ascii=False, separators=(',', ':'))[:-1] + ',"players":[\n' + lines + '\n]}\n'
    assert json.loads(text) == json.loads(json.dumps(out))
    OUT.write_text(text, encoding='utf-8', newline='\n')
    print(f'{out["meta"]["players"]:,} of {out["meta"]["everyone"]:,} men have {MIN_TESTS}+ Tests; {OUT.stat().st_size / 1024:.0f} KB')


if __name__ == '__main__':
    main()
