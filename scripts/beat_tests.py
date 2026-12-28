"""Beat the Model's Tests part-way, given the odds The Long Game now has. By hand, only when those change (last: 29 December 2026, One Clock).

    python scripts/heavy.py scripts/beat_tests.py          # after great_build.py tests

The rows stay as they were drawn: the same Tests, the same moments, in the same order, because a reader's saved picks point at them. A pick already made
keeps the odds it was marked against, in the reader's own browser. Only our odds in data/beat/mid-tests-answers.json change, and what check.json says of them.
"""
import json

import numpy as np

import beat_data as B


def moments():
    """Our odds now at each row's moment."""
    D = json.loads((B.GREAT / 'index.json').read_text(encoding='utf-8'))
    N = D['names']['team']
    at = {B.same(r[2], N[r[3]], N[r[4]]): r for r in D['rows'] if r[0] == 'TEST'}
    read = lambda f: json.loads((B.OUT / f'{f}.json').read_text(encoding='utf-8'))
    out = []
    for q, a in zip(read('mid-tests'), read('mid-tests-answers')):
        r = at[B.same(a[2], q['a'], q['b'])]
        p = B.points(json.loads((B.GREAT / f'TEST-{a[2][:4]}.json').read_text(encoding='utf-8'))[r[1].split('-', 1)[1]], True)
        k = int(np.flatnonzero(p['over'] == 1)[q['overs']])
        i = p['inn'][k]
        assert i == len(q['inns']) - 1 and p['runs'][:k][p['inn'][:k] == i].sum() == q['inns'][-1][1], (q, k)
        w, d = float(p['a'][k]), float(p['d'][k])
        flip = N[r[3]] != q['a']
        assert not flip
        out.append((q, [a[0], [round(v, 3) for v in (w, d, max(0, 1 - w - d))], *a[2:]]))
    return out


if __name__ == '__main__':
    rows = moments()
    check = json.loads((B.OUT / 'check.json').read_text(encoding='utf-8'))
    c = B.score([(q, a) for q, a in rows], True, np.random.default_rng(B.SEED))
    check['mid-tests'] = dict(c, offered=c['lead'][1] > 0)
    assert check['mid-tests']['offered']
    B.OUT.joinpath('mid-tests-answers.json').write_text(json.dumps([a for _, a in rows], ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    B.OUT.joinpath('check.json').write_text(json.dumps(check, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(check['mid-tests'], 'surest', max(max(a[1]) for _, a in rows))
