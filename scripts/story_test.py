"""Does the chapter rule (scripts/story_rule.py) invent chapters, and does it find real ones? Run by hand; writes data/stories/check.json.

    python scripts/heavy.py scripts/story_test.py

Written before any result:
- Made-up careers with NO change. Two kinds. "Shuffled": a real man's own matches, tours dealt in random order. "Drawn": every match drawn
  afresh from all men's scores in that format, with a share added for each tour (a hard series is hard throughout), and the whole of the man's
  strands judged at once, as a story is. PASS if at most 1 man in 20 is given a chapter he didn't have, allowing for the size of the test
  (the low end of the 95% range at or under .05), for both kinds.
- Made-up careers with ONE planted change: a stretch of a third of the career, at the start, middle or end, lifted or dropped by a set number of runs a match.
  Found: a cut within a fifth of the career of each planted one, and the stretch moved the right way.
  PASS if a big change (30 runs a match in 90 Tests: a batter who averaged 40 averaging about 58) is found at least 2 times in 3.
- "He began better, or worse, than a newcomer does": said when his first ten matches differ from the usual by more than luck. PASS if a made-up
  man who is exactly usual is called different at most 1 time in 20, allowing for the size of the test.
If the first fails, no story may name a chapter. If the second fails, stories say only what is on the scorecards.
"""
import json
from collections import Counter

import numpy as np

import player_links
import story_rule as R


def low(k, n):                                           # Wilson, 95%
    p, z = k / n, 1.96
    m, h = p + z * z / 2 / n, z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return [round(float((m - h) / (1 + z * z / n)), 4), round(float((m + h) / (1 + z * z / n)), 4)]


def main():
    men, _ = player_links.people()
    rng, people = np.random.default_rng(20261229), {}
    pool = {}
    for fmt in R.FILES:
        who = {m['formats'][fmt]: k for k, m in men.items() if fmt in m.get('formats', {})}
        got, _ = R.strands(fmt, who)
        for pid in {k[0] for k in got}:
            for job in R.trades(got, pid):
                l = got.get((pid, job), [])
                if len(l) >= R.ENOUGH[fmt]:
                    people.setdefault(pid, []).append((fmt, job, np.array([r['x'] for r in l]), np.array(R.tours(l))))
                    pool.setdefault((fmt, job), []).append(np.array([r['x'] for r in l]))
    everyone = sorted(people)
    noise = {k: np.concatenate([x - x.mean() for x in v]) for k, v in pool.items()}
    out = {'men': len(everyone), 'rule': dict(one_in=R.ONE_IN, edge=R.EDGE, deals=R.DEALS, least=R.LEAST, enough=R.ENOUGH)}
    print(len(everyone), 'men;', Counter(len(v) for v in people.values()))

    for kind in ('shuffled', 'drawn'):
        pick, wrong = rng.choice(len(everyone), 2000), 0
        for i in pick:
            his = people[everyone[i]]
            for fmt, job, x, t in his:
                if kind == 'shuffled':
                    o = R.deals(t, len(x), 1, rng)[0]
                    y, u = x[o], t[o]
                else:                                    # a fifth of the spread belongs to the tour
                    e = noise[fmt, job]
                    y, u = rng.choice(e, len(x)) + rng.normal(0, .45 * e.std(), t.max() + 1)[t], t
                if len(R.split(y, u, R.LEAST[fmt], R.ONE_IN / len(his), rng)) > 2:
                    wrong += 1
                    break
        out[kind] = dict(n=len(pick), wrong=wrong, share=round(wrong / len(pick), 4), range=low(wrong, len(pick)))
        out[kind]['ok'] = out[kind]['range'][0] <= .05
        print(kind, out[kind], flush=True)

    out['planted'] = []
    for fmt, job, n in (('TEST', 'bat', 50), ('TEST', 'bat', 90), ('TEST', 'bowl', 50), ('TEST', 'bowl', 90), ('ODI', 'bat', 150), ('ODI', 'bowl', 150), ('T20I', 'bat', 80), ('IPL', 'bat', 150)):
        e = noise[fmt, job]
        for lift in ((10, 20, 30, 45) if fmt == 'TEST' else (5, 10, 15, 25) if fmt == 'ODI' else (3, 6, 9, 14)):
            found = some = 0
            for k in range(300):
                t = np.repeat(np.arange(n), 3)[:n]
                a = (0, n // 3, n - n // 3)[k % 3]; b = a + n // 3
                x = rng.choice(e, n) + rng.normal(0, .45 * e.std(), t.max() + 1)[t]
                sign = 1 if k // 3 % 2 else -1
                x[a:b] += sign * lift
                c = R.split(x, t, R.LEAST[fmt], R.ONE_IN / 2, rng)
                some += len(c) > 2
                if len(c) > 2 and all(min(abs(v - u) for v in c[1:-1]) <= n / 5 for u in (a, b) if 0 < u < n):
                    inside = np.zeros(n, bool); inside[a:b] = True
                    level = np.concatenate([np.full(q - p, x[p:q].mean()) for p, q in zip(c, c[1:])])
                    found += sign * (level[inside].mean() - level[~inside].mean()) > 0
            out['planted'].append([fmt, job, n, lift, round(found / 300, 3), round(some / 300, 3)])
            print(*out['planted'][-1], flush=True)
    big = next(r for r in out['planted'] if r[:4] == ['TEST', 'bat', 90, 30])
    out['finds'] = dict(big=big[4], ok=big[4] >= 2 / 3)

    wrong = tries = 0
    for (fmt, job), e in noise.items():
        for _ in range(1000):
            t = np.repeat(np.arange(10), 3)[:10]
            wrong += R.start(rng.choice(e, 10) + rng.normal(0, .45 * e.std(), 4)[t], t, 0., float(e.std())) != 0
            tries += 1
    out['start'] = dict(n=tries, wrong=wrong, share=round(wrong / tries, 4), range=low(wrong, tries))
    out['start']['ok'] = out['start']['range'][0] <= .05
    print(out['start'], out['finds'])
    (R.ROOT / 'data/stories').mkdir(exist_ok=True)
    (R.ROOT / 'data/stories/check.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
