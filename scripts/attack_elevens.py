"""Who was in each side, bowled or not, for The Bowling Plan: the men named for the match, from the ball files already on disk.

    python scripts/attack_elevens.py WORK          # WORK/elevens.npz: innings number and bowler number, one row per man named

Only men who have bowled a ball in some T20 on file have a number; the rest can't be planned for. Needs attack_data.py first.
Since the leagues brought in a substitute, a list can hold a twelfth man.
"""
import json
import sys
import zipfile

import numpy as np
from every_ball import FILES, GROUPS, load, root


def main(work):
    people = json.load(open(f'{work}/attack_people.json'))
    code = {b: k for k, b in enumerate(people['bowlers'])}
    d = load('T20', 'comp mid date inn bowl over ball'.split())
    d = d[d.inn < 2].sort_values(['date', 'comp', 'mid', 'inn', 'over', 'ball'], kind='stable').reset_index(drop=True)
    d['m'] = d.groupby(['comp', 'mid'], sort=False).ngroup()          # the numbering of attack_data.py
    q = d.drop_duplicates(['m', 'inn'])
    want = {(c, str(k)): {} for c, k in zip(q.comp, q.mid)}
    for c, k, s, m, n in zip(q.comp, q.mid, q.bowl, q.m, q.inn):
        want[c, str(k)][s] = int(m) * 2 + int(n)
    rows = []
    for comp in GROUPS['T20']:
        with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
            for name in z.namelist():
                w = want.get((comp, name[:-5]))
                if w is None:
                    continue
                i = json.loads(z.read(name))['info']
                who = i.get('registry', {}).get('people', {})
                for side, i_ in w.items():
                    rows += [(i_, code[who[p]]) for p in i.get('players', {}).get(side, []) if who.get(p) in code]
    r = np.array(sorted(rows), 'int32')
    a = dict(np.load(f'{work}/attack.npz'))
    have = set(map(tuple, r.tolist()))
    pairs = np.unique(np.column_stack([a['i'], a['bowler']]), axis=0)
    missed = np.mean([tuple(p) not in have for p in pairs.tolist()])
    np.savez(f'{work}/elevens.npz', i=r[:, 0], bowler=r[:, 1])
    print(len(r), 'men named in', len(np.unique(r[:, 0])), 'innings; men a side who have ever bowled', round(len(r) / len(np.unique(r[:, 0])), 1), '; bowled without being named', round(float(missed), 4))


if __name__ == '__main__':
    main(sys.argv[1])
