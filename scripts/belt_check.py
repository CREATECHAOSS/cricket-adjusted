"""The Belt, counted again by a second program. It shares no code with belt.py and goes about it the other way round.

belt.py walks through the matches one by one. This one asks, for whoever took the belt on a day, which was the first match that side lost after it, and jumps
there. It also reads the result differently: from the winner's margin and the runs on the frozen scorecards, and from the raw files' own fields.

    python scripts/belt_check.py      # says "agree", or shows the first reign that differs
"""
import csv
import io
import json
import os
import subprocess
import sys
import zipfile

from put_right import put_right                      # data, not method: the results our sources got wrong

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)
LONG = [('U.A.E.', 'United Arab Emirates'), ('P.N.G.', 'Papua New Guinea'), ('U.S.A.', 'United States of America')]


def raw():
    if os.environ.get('CRICKET_RAW'):
        return os.environ['CRICKET_RAW']
    return os.path.join(os.path.dirname(subprocess.check_output(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], cwd=HERE, text=True).strip()), 'raw')


def frozen(kind):
    """(end, number, winner, loser), or a None for the winner. Rows of the frozen set, by its own column names."""
    with zipfile.ZipFile(f'{SITE}/data/baselines/kaggle_{kind}s.zip') as z, z.open(f'{kind}_Matches_Data.csv') as f:
        for r in csv.DictReader(io.TextIOWrapper(f, 'utf-8')):
            end = r.get('Match End Date') or r.get('Match Date')
            if not end:
                continue
            text = r['Match Result Text']
            for a, b in LONG:
                text = text.replace(a, b)
            two = [dict(LONG).get(r[k], r[k]) for k in ('Team1 Name', 'Team2 Name')]
            win = None
            if ' won by ' in text and 'tied' not in text or 'awarded the match' in text:
                win = text.split(' won by ')[0].split(' awarded ')[0]
                assert win in two, text
            yield r['Match ID'], end, int(r[('TEST' if kind == 'test' else 'ODI') + ' Match No']), win, two


def files(path):
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n[-5:] == '.json':
                i = put_right(n, json.loads(z.read(n)))['info']
                if i['gender'] == 'male' and i['match_type'] != 'IT20':
                    yield n[:-5], max(i['dates']), i.get('match_type_number') or 0, i['outcome'].get('winner'), i['teams']


def table(fmt):
    kind, name = {'TEST': ('test', 'tests'), 'ODI': ('odi', 'odis'), 'T20I': (None, 't20s')}[fmt]
    rows = {r[0]: r for r in files(f'{raw()}/{name}_json.zip')}
    if kind:
        rows.update((r[0], r) for r in frozen(kind))
    pairs = {(r[1], *sorted(r[4])) for r in rows.values()}
    more = [(f'n{no}', end, no, win or None, [a, b]) for no, end, a, b, win, _ in json.load(open(f'{SITE}/data/belt/added.json', encoding='utf-8'))['matches'][fmt]]
    if fmt != 'TEST':
        more += files(f'{SITE}/data/baselines/supplemental/{name}_json.zip')
    for r in more:
        k = (r[1], *sorted(r[4]))
        if k not in pairs:
            pairs.add(k)
            rows[r[0]] = r
    return sorted((r[1], r[2] or 10 ** 6, r[0], r[3], next((t for t in r[4] if t != r[3]), None)) for r in rows.values() if not any(t.split()[-1] == 'XI' for t in r[4]) and r[3])


def jumps(rows):
    """Each side's defeats in order; from one belt match, the next is the holder's first defeat after it."""
    lost = {}
    for i, r in enumerate(rows):
        lost.setdefault(r[4], []).append(i)
    i, out = 0, []
    while i is not None:
        out.append((rows[i][3], rows[i][0]))
        i = next((j for j in lost.get(rows[i][3], []) if j > i), None)
    return out


if __name__ == '__main__':
    page, bad = json.load(open(f'{SITE}/data/belt/page.json', encoding='utf-8'))['formats'], 0
    for fmt, f in page.items():
        mine, theirs = jumps(table(fmt)), [(f['teams'][r[0]], r[1]) for r in f['reigns']]
        d = next((i for i, (a, b) in enumerate(zip(mine, theirs)) if a != b), None if len(mine) == len(theirs) else min(len(mine), len(theirs)))
        print(fmt, len(mine), 'reigns:', 'agree' if d is None else f'differ at {d}: {mine[d:d + 2]} against {theirs[d:d + 2]}')
        bad += d is not None
    sys.exit(bad)
