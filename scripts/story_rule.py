"""Career Stories: when may a story say a man rose, slumped or peaked? The rule, written before any result (scripts/story_test.py tests it).

His matches, one after another: how many runs better he was than the average man in the same match (the scorecard sum on the Tests and ODI
pages, 'pni'; ball by ball for T20Is and the IPL, 'v'). Runs count by the scoring of the time. Batting and bowling are judged apart. His
formats are judged together, each against his own usual in it, because form crosses formats and one format alone has too few matches to say.

1. Find the stretch, of at least LEAST matches, that stands furthest from the rest of his career.
2. Deal his matches again in random order, each format in its own places and tour by tour, so that a hard series stays together, and find the
   furthest stretch of that. A career with no change in it is as likely to come in any order. His stretch is real only if the shuffled careers
   hardly ever hold one as far out.
3. If it is real, cut there, and look inside each piece in the same way.
4. A cut stays only if the two chapters it parts differ by more than luck (EDGE).

ONE_IN: a story may invent a chapter for one man in twenty, so a man who bats and bowls gets half of that for each.

The first version judged each format alone. It invented few chapters but found almost none of the planted ones either (data/stories/check.json,
"first"), so a story never says a man was steady: only that no change was bigger than luck. A chapter is a stretch of results, not a claim about why.
"""
import datetime
import hashlib
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import packed  # noqa: E402
import player_links

ROOT = Path(__file__).resolve().parents[1]
ONE_IN, EDGE, DEALS, CUTS = .05, .02, 2000, 80
LEAST, ENOUGH, FEW = 12, 30, 10                        # matches in a chapter; in a career before it is looked at; in a format before it counts
PART = .3                                              # a second trade counts if it was worth this much of his first, a wicket being 30 runs
FILES = dict(TEST='tests/hist_tests_box', ODI='white-ball/hist_odi_box', T20I='white-ball/wb_ml_T20I', IPL='white-ball/wb_ml_IPL')


def deals(tours, kind, times, rng):
    """`times` new orders of his matches: whole tours moved together, each format (kind) staying in its own places."""
    out = np.empty((times, len(tours)), dtype=np.int32)
    for f in np.unique(kind):
        at = np.flatnonzero(kind == f)
        t = tours[at]
        first = np.flatnonzero(np.r_[True, t[1:] != t[:-1]])
        size = np.diff(np.r_[first, len(at)])
        for k in range(times):
            o = rng.permutation(len(first))
            s = size[o]
            out[k, at] = at[np.repeat(first[o] - np.r_[0, np.cumsum(s)[:-1]], s) + np.arange(len(at))]
    return out


def even(x, kind):
    """Each match against his own usual in that format, in units of its spread."""
    x = np.array(x, float)
    for f in np.unique(kind):
        k = kind == f
        x[k] = (x[k] - x[k].mean()) / (x[k].std() or 1)
    return x


def stretches(n, least):
    """Every stretch looked at: each long enough, with nothing left either side or long enough too."""
    step = max(1, -(-n // CUTS))
    at = np.unique(np.r_[np.arange(0, n, step), n])
    i, j = np.meshgrid(at, at, indexing='ij')
    ok = (j - i >= least) & (n - (j - i) >= least) & ((i == 0) | (i >= least)) & ((j == n) | (n - j >= least))
    return i[ok], j[ok]


def furthest(x, i, j):
    """How far out the furthest stretch is, for each row of x, and which it is."""
    n, x = x.shape[1], x - x.mean(1, keepdims=True)
    c = np.zeros((len(x), n + 1))
    np.cumsum(x, axis=1, out=c[:, 1:])
    size = j - i
    z = np.abs(c[:, j] - c[:, i]) / np.sqrt(size * (n - size) / n)
    k = z.argmax(1)
    return z[np.arange(len(x)), k], k


def split(x, tours, kind, level, rng, least=LEAST):
    """([0, cuts..., n], how often a shuffled career holds a stretch as far out as his furthest, and that stretch)"""
    tours, kind, seen = np.asarray(tours), np.asarray(kind), []
    x = even(x, kind)

    def look(a, b):
        n = b - a
        if n < 2 * least:
            return []
        i, j = stretches(n, least)
        y, t, f = x[a:b], tours[a:b], kind[a:b]
        if not len(i) or y.std() == 0:
            return []
        far, k = furthest(y[None], i, j)
        beat = done = 0
        for some in (200, DEALS - 200):                 # most careers are settled by the first 200
            beat += int((furthest(y[deals(t, f, some, rng)], i, j)[0] >= far[0] - 1e-9).sum())
            done += some
            if beat / done > 5 * level:
                break
        if not seen:
            seen.extend(((beat + 1) / (done + 1), a + int(i[k[0]]), a + int(j[k[0]])))
        if (beat + 1) / (done + 1) > level:
            return []
        cut = [a + int(v) for v in (i[k[0]], j[k[0]]) if 0 < v < n]
        ends = [a, *cut, b]
        return sorted({*cut, *(c for p, q in zip(ends, ends[1:]) for c in look(p, q))})

    cuts = [0, *look(0, len(x)), len(x)]
    while len(cuts) > 2:                                # the weakest cut goes first, until every one is more than luck
        p = [apart(x[a:c], x[c:b]) for a, c, b in zip(cuts, cuts[1:], cuts[2:])]
        worst = int(np.argmax(p))
        if p[worst] <= EDGE:
            break
        del cuts[worst + 1]
    return cuts, seen


def apart(a, b):
    """How often luck alone would part two chapters this far (two-sided, unequal spreads, normal)."""
    from math import erfc, sqrt
    se = sqrt(a.var(ddof=1) / len(a) + b.var(ddof=1) / len(b))
    return erfc(abs(a.mean() - b.mean()) / se / sqrt(2)) if se else 1.


def seed(*key):
    return np.random.default_rng(int(hashlib.sha256('|'.join(map(str, key)).encode()).hexdigest()[:12], 16))


def tours(rows):
    """Which tour each match belongs to: the same opponents, with no gap of more than 45 days."""
    out, k = [], 0
    for a, b in zip([None, *rows], rows):
        if a and (a['o'] != b['o'] or (day(b['date']) - day(a['date'])).days > 45):
            k += 1
        out.append(k)
    return out


day = datetime.date.fromisoformat


def strands(fmt, who):
    """{(id, 'bat' or 'bowl'): his matches in order}, each {date, m, t, o, x: runs better than the average man, ...}. who: name in the file -> id, for the formats kept by name."""
    d = packed.loads((ROOT / f'data/{FILES[fmt]}.json').read_text(encoding='utf-8'))
    mc, out = {k: i for i, k in enumerate(d['match_cols'])}, defaultdict(list)
    ids = d.get('player_ids') or [who.get(n) for n in d['players']]
    for job in ('bat', 'bowl'):
        cols = {k: i for i, k in enumerate(d[f'{job}_cols'])}
        score = cols['pni' if 'pni' in cols else 'v']
        keep = [(k, cols[k]) for k in ('runs', 'outs', 'balls', 'conc', 'wkts', 'par', 'sc', 'fig') if k in cols]
        for r in d[job]:
            if ids[r[cols['p']]] is None or r[score] is None:
                continue
            m = d['matches'][r[cols['m']]]
            out[ids[r[cols['p']]], job].append(dict(date=m[mc['date']], m=r[cols['m']], t=d['teams'][r[cols['t']]], o=d['teams'][r[cols['o']]], x=r[score], **{k: r[i] for k, i in keep}))
    for l in out.values():
        l.sort(key=lambda r: (r['date'], r['m']))
    return out, d


def everyone(men):
    """{id: {job: [(format, match row), ...] in order}}: the jobs that were real parts of each man's game, the bigger first, and only formats with FEW matches or more"""
    got, info, tied = defaultdict(lambda: defaultdict(dict)), {}, player_links.ties(men)          # the few whose Tests and ODIs have them under another ID
    for fmt in FILES:
        s, info[fmt] = strands(fmt, {m['formats'][fmt]: k for k, m in men.items() if fmt in m.get('formats', {})})
        for (pid, job), l in s.items():
            got[tied.get(pid, pid)][job][fmt] = l
    out = {}
    for pid, by in got.items():
        worth = {job: sum(r['runs' if job == 'bat' else 'wkts'] / (30 if job == 'bat' else 1) for l in f.values() for r in l) for job, f in by.items()}
        top = max(worth.values())
        out[pid] = {job: sorted(((fmt, r) for fmt, l in by[job].items() if len(l) >= FEW for r in l), key=lambda v: (v[1]['date'], v[0]))
                    for job in sorted(worth, key=lambda j: -worth[j]) if worth[job] and worth[job] >= PART * top}
    return out, got, info


def arrays(rows):
    """His matches as split() wants them: score, tour, format."""
    kind = np.array([list(FILES).index(f) for f, _ in rows])
    x, t = np.array([r['x'] for _, r in rows], float), np.zeros(len(rows), int)
    for f in np.unique(kind):
        at = np.flatnonzero(kind == f)
        t[at] = np.array(tours([rows[i][1] for i in at])) + 1000 * f
    return x, t, kind


def start(x, t, usual, sd):
    """1 or -1 if his first matches were better or worse than a newcomer's usual by more than luck (two-sided, 1 in 20), else 0.
    sd: the usual spread of one match. A tour's matches go together, so they count for less."""
    x, t = np.asarray(x, float), np.asarray(t)
    size = np.bincount(t - t.min())
    se = sd * np.sqrt((1 + TOUR ** 2 * (size ** 2).sum() / len(x)) / (1 + TOUR ** 2) / len(x)) * np.sqrt(1 + TOUR ** 2)
    z = (x.mean() - usual) / se
    return 0 if abs(z) < 1.96 else 1 if z > 0 else -1


TOUR = .45                                             # a tour's own spread, as a share of a match's: what story_test.py plants
