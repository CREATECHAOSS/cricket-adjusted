"""Beat the Model: the past matches a reader calls, and the odds we'd have given. Made once, by hand (a finished set, so nobody's score moves).

    python scripts/heavy.py scripts/beat_data.py          # needs .refresh/sides (sides_data.py) and data/greatest-matches; under a minute

data/beat/<kind>.json          what the reader sees: sides, ground, form or score. No date, no match number, nothing about the end
data/beat/<kind>-answers.json  the result, our odds and the date, row for row. The page asks for it only once a pick is in
data/beat/check.json           how our odds did on the matches offered

THE RULES, written on 28 December 2026 before the odds were scored on these matches as a set.
1. Only odds that passed a test already published, and only odds made without the match itself.
   before a match   The Ledger's method, fixed on the first day of the quarter from earlier matches only (ledger_model.py): Tests and leagues 2021-26, T20Is
                    2023-26. ODIs failed there, so no ODI is offered before it starts.
   in the middle    Tests from 2009: The Long Game, read by a model of earlier years. ODIs and T20s from 2009: The Greatest Matches, read by a model of
                    other matches. The last five overs of an ODI chase are left out: in tight ones chasers won more often than those odds said.
2. T20Is are between full members only: with a smaller nation in it the odds were too timid (The Ledger). The Syed Mushtaq Ali Trophy is left out as too obscure.
3. Matches and moments are drawn by lot, never for being famous or close, because upsets picked for their drama would make our odds look bad. A moment is the
   start of an over at which no result had more than a 95% chance. That uses only what was known then, so it's fair to both players.
4. The reader sees form up to the day our odds were fixed, not up to the match, so both know the same past.
5. A kind is offered only if, on the matches drawn, our odds beat equal chances for every result: log-loss lower, 90% range above 0.
6. No match is in two kinds, so one answer can't give away another.
"""
import base64
import json
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT, GREAT = HERE.parent / 'data' / 'beat', HERE.parent / 'data' / 'greatest-matches'
MOST = {'tests': 400, 't20is': 400, 'leagues': 600, 'mid-tests': 300, 'mid-odis': 300, 'mid-t20s': 400}
MID = {'mid-tests': 'TEST', 'mid-odis': 'ODI', 'mid-t20s': 'T20'}
SINCE, SURE, SEED = '2009', .95, 28122026
CLOSE = 45                                                                            # overs of an ODI chase


def same(date, a, b):
    """One match, however a file numbers it."""
    return date[:10], frozenset((a, b))


def letters(res):
    return ''.join({1.: 'W', .5: 'D', 0.: 'L'}[r] for r in res)


def before(kind, name, rng):
    """Whole matches, each with the odds and the form of the quarter's first day."""
    import ledger_model as M
    from every_ball import FULL_MEMBERS
    from sides import odds
    X, (H, states, _, cut) = M.replay(name)
    X['i'] = [i for q, i in kept(M, name, H, states, cut)]
    X = X.dropna(subset='res')
    test, side = name == 'TEST', [t.split('|')[1] for t in H.teams]
    full = np.array([s in FULL_MEMBERS for s in side])
    rows, start = [], {}
    for q in sorted(X.q[X.year >= M.FINAL[name]].unique()):
        now = X[X.q == q]
        c, _ = M.scales(name, X, q)
        P = odds(c, now.d.to_numpy(), now[['d0', 'd1']].to_numpy() if test else None)
        first = int(np.searchsorted(H.m.date.astype(str).str[:10].to_numpy(), M.starts(q)))
        for r, p in zip(now.itertuples(), P):
            i, a, b = r.i, H.a[r.i], H.b[r.i]
            if (r.res == .5 and not test) or (name == 'T20I' and not (full[a] and full[b])) or r.comp == 'SMA':
                continue
            if rng.random() < .5:                                                   # which side comes first says nothing
                a, b, p, res = b, a, p[::-1], 1 - r.res
            else:
                res = r.res

            def form(t, other=None):
                j = np.flatnonzero(((H.a[:first] == t) | (H.b[:first] == t)) & (np.isfinite(H.res[:first])))
                if other is not None:
                    j = j[(H.a[j] == other) | (H.b[j] == other)]
                if name == 'T20I':
                    j = j[full[H.a[j]] & full[H.b[j]]]
                if not test:
                    j = j[H.res[j] != .5]
                return letters(np.where(H.a[j] == t, H.res[j], 1 - H.res[j])[-10:])
            m = H.m.iloc[i]
            land = H.lands[H.land[i]]
            home = (0 if land == side[a] else 1 if land == side[b] else -1) if name != 'LEAGUES' else -1
            rows.append((dict(comp=r.comp, a=side[a], b=side[b], at=m.venue.split(',')[0], land=land, home=home, fa=form(a), fb=form(b), ab=form(a, b)),
                         [int(2 - 2 * res), [round(float(v), 3) for v in p], str(m.date)[:10], ''], same(str(m.date), m.t0, m.t1)))
    return rows


def kept(M, name, H, states, cut):
    """The match behind each row of ledger_model.replay, in its order."""
    q = f'{M.GROUPS[name] - (6 if name in ("TEST", "ODI") else 3)}Q1'
    for i0, i1 in zip(cut, [*cut[1:], H.M]):
        if i0 in states:
            s = states[i0]
            for i in range(i0, i1):
                if s['n'][H.a[i]] >= M.KNOWN[name] and s['n'][H.b[i]] >= M.KNOWN[name]:
                    yield q, i
        q = M.after(q)


def points(rec, test):
    """A match's file, opened: chance of the side batting first, of a draw, runs, wickets, and whether a new over or a fair ball starts there."""
    b = np.frombuffer(base64.b64decode(rec['o']), 'uint8').reshape(-1, 4 if test else 2)
    inn = np.repeat(np.arange(len(rec['n'])), rec['n'])
    if test:
        return dict(a=b[:, 0] / 250, d=b[:, 1] / 250, runs=b[:, 2].astype(int), out=(b[:, 3] & 15).astype(int), over=b[:, 3] >> 4 & 1, inn=inn)
    fair = (b[:, 1] >> 5 & 1).astype(int)
    gone = np.concatenate([np.r_[0, np.cumsum(fair[inn == k])[:-1]] for k in range(len(rec['n']))])
    fresh = np.r_[1, (np.diff(gone) != 0) | (np.diff(inn) != 0)]
    return dict(a=b[:, 0] / 250, d=0 * inn, runs=(b[:, 1] & 15).astype(int), out=(b[:, 1] >> 4 & 1).astype(int), over=(gone % 6 == 0) & (fresh == 1), inn=inn, gone=gone)


def countries():
    import pandas as pd
    return {same(str(d), a, b): c for f in ('TEST', 'ODI', 'T20') for d, a, b, c in pd.read_parquet(HERE.parent / f'.refresh/sides/{f}_match.parquet', columns=['date', 't0', 't1', 'country']).itertuples(index=False) if c}


def middle(kind, D, taken, rng, lands):
    g, N = MID[kind], D['names']
    test = g == 'TEST'
    pool = [r for r in D['rows'] if r[0] == g and r[2] >= SINCE and same(r[2], N['team'][r[3]], N['team'][r[4]]) not in taken and not r[1].startswith('SMA') and (test or r[5] < 2)]
    pool.sort(key=lambda r: r[1])
    files, rows = {}, []
    for j in rng.permutation(len(pool)):
        if len(rows) == MOST[kind]:
            break
        _, mid, date, a, b, won, text, ground = pool[j][:8]
        comp, key = mid.split('-', 1)
        f = f'{comp}-{date[:4]}'
        if f not in files:
            files[f] = json.loads((GREAT / f'{f}.json').read_text(encoding='utf-8'))
        rec = files[f][key]
        p = points(rec, test)
        top = np.maximum(np.maximum(p['a'], p['d']), 1 - p['a'] - p['d'])
        ok = (p['over'] == 1) & (top <= SURE)
        if test:
            ok &= np.cumsum(p['over']) > 30                                              # a Test needs a session behind it
        else:
            ok &= p['gone'] >= 30
            ok &= ~((g == 'ODI') & (p['inn'] == 1) & (p['gone'] >= 6 * CLOSE))
        at = np.flatnonzero(ok)
        if not len(at):
            continue
        k = int(rng.choice(at))
        side = rec['s'] if test else [0, 1]
        inns = [[side[i], int(p['runs'][(p['inn'] == i) & (np.arange(len(top)) < k)].sum()), int(p['out'][(p['inn'] == i) & (np.arange(len(top)) < k)].sum())] for i in range(p['inn'][k] + 1)]
        for i in inns[:-1]:
            i[2] = min(i[2], 10)
        q = dict(comp=comp, a=N['team'][a], b=N['team'][b], at=N['ground'][ground], land=lands.get(same(date, N['team'][a], N['team'][b]), ''), inns=inns, overs=int(p['over'][:k].sum()) if test else int(p['gone'][k] // 6))
        s = {'0': q['a'], '1': q['b']}
        res = f'{s[text[0]]}{text[1:]}' if text[:2] in ('0 ', '1 ') else text
        pa, pd = float(p['a'][k]), float(p['d'][k])
        rows.append((q, [[0, 2, 1][won], [round(v, 3) for v in (pa, pd, max(0, 1 - pa - pd))], date, res], same(date, q['a'], q['b'])))
    return rows


def score(rows, test, rng):
    P, k = np.array([r[1][1] for r in rows]), np.array([r[1][0] for r in rows])
    ours = np.log(np.maximum(P[np.arange(len(k)), k], 1e-3))
    lead = ours - np.log(1 / (3 if test else 2))
    boot = [rng.choice(lead, len(lead)).mean() for _ in range(4000)]
    pts = 100 * (1 - ((P - np.eye(3)[k]) ** 2).sum(1) / 2)
    return dict(matches=len(rows), first=min(r[1][2] for r in rows), last=max(r[1][2] for r in rows), lead=[round(float(v), 4) for v in (lead.mean(), *np.quantile(boot, (.05, .95)))], score=round(float(pts.mean()), 1),
                favourite=[round(float(P.max(1).mean()), 3), round(float((P.argmax(1) == k).mean()), 3)])


def main():
    rng, taken, all_ = np.random.default_rng(SEED), set(), {}
    D = json.loads((GREAT / 'index.json').read_text(encoding='utf-8'))
    text = {same(r[2], D['names']['team'][r[3]], D['names']['team'][r[4]]): r for r in D['rows']}
    for kind, name in (('tests', 'TEST'), ('t20is', 'T20I'), ('leagues', 'LEAGUES')):
        rows = before(kind, name, rng)
        rows = [rows[i] for i in rng.permutation(len(rows))[:MOST[kind]]]
        for q, a, key in rows:                                                       # the margin, where The Greatest Matches has it
            r = text.get(key)
            if r:
                s = {'0': D['names']['team'][r[3]], '1': D['names']['team'][r[4]]}
                a[3] = f'{s[r[6][0]]}{r[6][1:]}' if r[6][:2] in ('0 ', '1 ') else r[6]
        taken |= {key for *_, key in rows}
        all_[kind] = rows
        print(kind, len(rows), sum(bool(r[1][3]) for r in rows), rows[0], flush=True)
    lands = countries()
    for kind in MID:
        all_[kind] = middle(kind, D, taken, rng, lands)
        print(kind, len(all_[kind]), all_[kind][0], flush=True)
    OUT.mkdir(exist_ok=True)
    check = {}
    dump = lambda f, d: (OUT / f'{f}.json').write_text(json.dumps(d, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    for kind, rows in all_.items():
        c = check[kind] = score(rows, 'tests' in kind, rng)
        c['offered'] = c['lead'][1] > 0
        print(kind, c, flush=True)
        if c['offered']:                                                             # the leagues before a match missed rule 5: 0.007 (-0.004 to 0.017)
            dump(kind, [q for q, *_ in rows])
            dump(f'{kind}-answers', [a for _, a, _ in rows])
    (OUT / 'check.json').write_text(json.dumps(check, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
