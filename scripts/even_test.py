"""How Much Is Luck? Does the order of the leagues, from level to lopsided, hold in seasons it wasn't worked out on?

    python scripts/heavy.py scripts/even_test.py          # -> data/even/check.json

THE RULE, written on 29 December 2026. All seasons together had been seen (scripts/even_model.py); the split into odd and even years had not.
  1. Work out each league's width of strengths from its odd years alone and from its even years alone. The page may rank the leagues if the two
     orders agree: rank correlation above 0, and reached by fewer than 5% of 20,000 shufflings of the leagues.
  2. The same without the Syed Mushtaq Ali Trophy, which has 38 sides and is plainly the least level. If that fails, the page must say that the
     other ten can't be told apart, and may not number them.
  3. The IPL may be called the most even league only if the chance that its width is the smallest of the 11 is 90% or more.
Said in advance: 1 is close to a toss-up, 2 and 3 will probably fail. Ten leagues lie between .1 and .4 with ranges that overlap almost wholly.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from even_model import K, ROOT, fit, load, middle, pieces, seasons  # noqa: E402

OUT = ROOT / 'data' / 'even'


def agree(a, b, rng, n=20_000):
    rank = lambda x: np.argsort(np.argsort(x)).astype(float)
    a, b = rank(a), rank(b)
    r = np.corrcoef(a, b)[0, 1]
    return dict(r=round(float(r), 2), chance=round(float(np.mean([np.corrcoef(a, rng.permutation(b))[0, 1] >= r - 1e-9 for _ in range(n)])), 4))


def main():
    P, rng = {k: pieces(v) for k, v in seasons(load()).items()}, np.random.default_rng(5)
    L = sorted({k[0] for k in P})
    mean = lambda w: float((w * K).sum())                       # the average, not the middle: a width of 0 is common and would tie
    W = {c: [fit([p for k, p in P.items() if k[0] == c and k[1] % 2 == odd])[0] for odd in (1, 0)] for c in L}
    A = {c: fit([p for k, p in P.items() if k[0] == c])[0] for c in L}
    odd, even = (np.array([mean(W[c][i]) for c in L]) for i in (0, 1))
    rest = np.array([c != 'SMA' for c in L])
    draws = np.array([rng.choice(K, 40_000, p=A[c]) + rng.uniform(0, 1e-6, 40_000) for c in L])
    least = {c: round(float((draws.argmin(0) == i).mean()), 3) for i, c in enumerate(L)}
    out = dict(rule='2026-12-29', widths={c: dict(all=[round(v, 3) for v in middle(A[c])], odd=round(float(odd[i]), 3), even=round(float(even[i]), 3)) for i, c in enumerate(L)},
               every=agree(odd, even, rng), without_sma=agree(odd[rest], even[rest], rng), smallest=least)
    out['rank'], out['ten'], out['ipl'] = out['every']['r'] > 0 and out['every']['chance'] < .05, out['without_sma']['r'] > 0 and out['without_sma']['chance'] < .05, least['IPL'] >= .9
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'check.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(out))


if __name__ == '__main__':
    main()
