"""What our sources got wrong and something else we hold proves: data/matches/put_right.json. The sources themselves are never edited.

    results   {match file: the right outcome, what it said, and how we know}
    doubled   match files with every ball in them twice
    cards     innings the frozen scorecards leave out. They list eleven men a side, so a man who came in for another (concussion in Tests, the ODI "supersubs" of
              2005 and 2006) is missing with his runs. The team's total has them, and the ball-by-ball says who he was

put_right(name, match) corrects a match in Cricsheet's layout as it is read. cricsheet_io.matches() and every_ball.build() call it, and so must any script that opens
the archives itself and looks at results. cards(fmt) gives the missing innings to hist_tests.load_kaggle and hist_odi.load_kaggle.
scripts/faults.py finds such things; data/matches/faults.json lists the ones that can't be put right.
"""
from collections import Counter
from functools import lru_cache
import json
from pathlib import Path

FILE = Path(__file__).resolve().parents[1] / 'data' / 'matches' / 'put_right.json'


@lru_cache
def load():
    return json.loads(FILE.read_text(encoding='utf-8'))


def put_right(name, d):
    """`name` is the file's name, with or without .json"""
    name, L = Path(name).stem, load()
    if name in L['doubled']:
        for inn in d['innings']:
            for over in inn['overs']:
                seen, once = Counter(), []
                for ball in over['deliveries']:
                    key = json.dumps(ball, sort_keys=True)
                    seen[key] += 1
                    if seen[key] % 2:                       # the first, third... of its kind: two equal balls in one over are four in the file
                        once.append(ball)
                over['deliveries'] = once
    if name in L['results']:
        d['info']['outcome'] = dict(L['results'][name]['outcome'])
    return d


def cards(fmt):
    return load()['cards'][fmt]
