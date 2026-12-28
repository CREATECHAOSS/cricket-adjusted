"""Does the chapter rule (scripts/story_rule.py) invent chapters, and are the ones it names real? Run by hand; writes data/stories/check.json.

    python scripts/heavy.py scripts/story_test.py

The first version judged each format alone, and had to find a change of 30 runs a match in 90 Tests at least 2 times in 3. It failed: it found 6 in
100. One Test match swings by 57 runs a man either way, and the gap between a good batter and an average one is 15. Its figures are kept in check.json
as "first". The second version judges a man's formats together. Its bar, written before its results:

- Made-up careers with NO change. "Shuffled": a real man's own matches, tours dealt in random order. "Drawn": every match drawn afresh from all men's
  scores in that format, with a share added for each tour (a hard series is hard throughout). Both his jobs are judged, as in a story.
  PASS if at most 1 man in 20 is given a chapter he didn't have, allowing for the size of the test (the low end of the 95% range at or under .05), for both kinds.
- Real men's careers drawn afresh with ONE planted change: a stretch of a third of it, at the start, middle or end, lifted or dropped by a set share of
  one match's spread (half of it is about 29 runs a Test for a batter). How often it is found is reported and not judged: it will often be missed, so
  no story may call a man steady. What is judged is whether the chapters named are true.
  PASS if, where the change is half a spread or more and a chapter is named, it moved the right way and every planted edge has a cut within a fifth of the
  career, at least 3 times in 4.
- "He began better, or worse, than a newcomer does": said when his first ten matches differ from the usual by more than luck. PASS if a made-up man who is
  exactly usual is called different at most 1 time in 20, allowing for the size of the test.
If either of the first two fails, no story may name a chapter: only what is on the scorecards, with how often luck alone does the same.
"""
import json
from collections import Counter, defaultdict

import numpy as np

import player_links
import story_rule as R


def low(k, n):                                           # Wilson, 95%
    p, z = k / n, 1.96
    m, h = p + z * z / 2 / n, z * np.sqrt(p * (1 - p) / n + z * z / 4 / n / n)
    return [round(float((m - h) / (1 + z * z / n)), 4), round(float((m + h) / (1 + z * z / n)), 4)]


def main():
    men, _ = player_links.people()
    path = R.ROOT / 'data/stories/check.json'
    first = json.loads(path.read_text(encoding='utf-8'))
    first = first.get('first', first)
    rng = np.random.default_rng(20261230)
    people, pool = {}, defaultdict(list)
    for pid, jobs in R.everyone(men)[0].items():
        for job, rows in jobs.items():
            if len(rows) >= R.ENOUGH:
                x, t, f = R.arrays(rows)
                people.setdefault(pid, []).append((job, x, t, f))
                for k in np.unique(f):
                    pool[int(k), job].append(x[f == k] - x[f == k].mean())
    everyone = sorted(people)
    noise = {k: np.concatenate(v) for k, v in pool.items()}
    out = {'men': len(everyone), 'rule': dict(one_in=R.ONE_IN, edge=R.EDGE, deals=R.DEALS, least=R.LEAST, enough=R.ENOUGH, few=R.FEW)}
    print(len(everyone), 'men;', Counter(len(v) for v in people.values()))

    def drawn(job, t, f):                                # a fifth of the spread belongs to the tour
        x = np.zeros(len(t))
        for k in np.unique(f):
            e, at = noise[int(k), job], f == k
            _, u = np.unique(t[at], return_inverse=True)
            x[at] = rng.choice(e, at.sum()) + rng.normal(0, R.TOUR * e.std(), u.max() + 1)[u]
        return x

    for kind in ('shuffled', 'drawn'):
        pick, wrong = rng.choice(len(everyone), 2000), 0
        for i in pick:
            his = people[everyone[i]]
            for job, x, t, f in his:
                y = x[R.deals(t, f, 1, rng)[0]] if kind == 'shuffled' else drawn(job, t, f)
                if len(R.split(y, t, f, R.ONE_IN / len(his), rng)[0]) > 2:
                    wrong += 1
                    break
        out[kind] = dict(n=len(pick), wrong=wrong, share=round(wrong / len(pick), 4), range=low(wrong, len(pick)))
        out[kind]['ok'] = out[kind]['range'][0] <= .05
        print(kind, out[kind], flush=True)

    out['planted'], named = [], [0, 0]
    for lo, hi in ((30, 80), (80, 180), (180, 900)):
        those = [(len(his), *s) for his in people.values() for s in his if lo <= len(s[1]) < hi]
        for lift in (.25, .5, .75, 1.):
            found = some = 0
            for k in range(400):
                jobs, job, _, t, f = those[rng.integers(len(those))]
                n = len(t)
                a = (0, n // 3, n - n // 3)[k % 3]; b = a + n // 3
                x, sign = drawn(job, t, f), 1 if k // 3 % 2 else -1
                for q in np.unique(f):
                    x[a:b][f[a:b] == q] += sign * lift * noise[int(q), job].std()
                c = R.split(x, t, f, R.ONE_IN / jobs, rng)[0]
                if len(c) > 2:
                    some += 1
                    inside = np.zeros(n, bool); inside[a:b] = True
                    e = R.even(x, f)
                    level = np.concatenate([np.full(q - p, e[p:q].mean()) for p, q in zip(c, c[1:])])
                    found += int(all(min(abs(v - u) for v in c[1:-1]) <= n / 5 for u in (a, b) if 0 < u < n) and sign * (level[inside].mean() - level[~inside].mean()) > 0)
            out['planted'].append([lo, hi, lift, round(found / 400, 3), round(some / 400, 3)])
            print(*out['planted'][-1], flush=True)
            if lift >= .5:
                named[0] += found; named[1] += some
    out['true'] = dict(right=named[0], named=named[1], share=round(named[0] / named[1], 3), ok=named[0] / named[1] >= .75)

    wrong = tries = 0
    for (fmt, job), e in noise.items():
        for _ in range(1000):
            t = np.repeat(np.arange(10), 3)[:10]
            wrong += int(R.start(rng.choice(e, 10) + rng.normal(0, .45 * e.std(), 4)[t], t, 0., float(e.std())) != 0)
            tries += 1
    out['start'] = dict(n=tries, wrong=wrong, share=round(wrong / tries, 4), range=low(wrong, tries))
    out['start']['ok'] = out['start']['range'][0] <= .05
    out['first'] = first
    print(out['start'], out['true'])
    path.write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
