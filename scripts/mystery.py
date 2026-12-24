"""Mystery Cricketer: fixes the order in which the daily answers come up.

    python scripts/mystery.py            # checks the published order against data/timeless/players.json
    python scripts/mystery.py --write    # draws a new order; only if there isn't one

The pool is every man with 40 Tests or more when the order was drawn. The first fortnight comes from men with 90 or more who started after 1980,
so that a new player meets names he knows; the rest is a plain shuffle. It is written once: a new order would change the answers of days people
have already played, so the weekly refresh leaves it alone. Player ids don't change when the data is refreshed (scripts/timeless.py).
"""
import argparse
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parent.parent
FILE, PLAYERS, ENOUGH = ROOT / 'data/mystery/answers.json', ROOT / 'data/timeless/players.json', 40


def tests_by_pid():
    d = json.loads(PLAYERS.read_text(encoding='utf-8'))
    at = {k: i for i, k in enumerate(d['cols'])}
    return {p[at['pid']]: p[at['tests']] for p in d['players']}, {p[at['pid']] for p in d['players'] if p[at['tests']] >= 90 and p[at['first']] > 1980}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--write', action='store_true')
    tests, known = tests_by_pid()
    if ap.parse_args().write:
        if FILE.exists():
            raise SystemExit(f'{FILE} is already there, and people have played it.')
        order = sorted(p for p, n in tests.items() if n >= ENOUGH)
        random.Random(20261225).shuffle(order)
        gentle = [p for p in order if p in known][:14]
        order = gentle + [p for p in order if p not in gentle]
        FILE.parent.mkdir(parents=True, exist_ok=True)
        FILE.write_text(json.dumps(dict(first='2026-12-25', tests=ENOUGH, order=order), separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    d = json.loads(FILE.read_text(encoding='utf-8'))
    lost = [p for p in d['order'] if tests.get(p, 0) < d['tests']]
    if lost or len(set(d['order'])) != len(d['order']):
        raise SystemExit(f'Answers missing from players.json, or repeated: {lost}')
    print(f"{len(d['order'])} mystery cricketers from {d['first']}, all in players.json")


if __name__ == '__main__':
    main()
