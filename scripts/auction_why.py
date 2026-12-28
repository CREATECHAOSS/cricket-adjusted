"""After The Auction Brain's one look: what the signings of 2019-2026 turned out to be worth, by price and by forecast.

    python scripts/heavy.py --need 1 scripts/auction_why.py WORK
"""
import sys

import pandas as pd

from auction_model import walk


def fifths(q, by):
    """Signings in five equal groups within each season, lowest `by` first."""
    k = pd.cut(q.groupby('season')[by].rank(pct=True, method='first'), [0, .2, .4, .6, .8, 1], labels=False)
    return q.groupby(k).agg(n=('worth', 'size'), share=('pct', 'mean'), worth=('worth', 'mean'), middle=('worth', 'median'), played=('played', 'mean'))


if __name__ == '__main__':
    r = walk(pd.read_pickle(sys.argv[1] + '/auction.pkl'), 2019, 2026, ('brain', 'price', 'last'))
    q = r[r.new == 1]
    for by in ('pct', 'f_brain', 'f_last'):
        print(by, fifths(q, by).round(3).to_string(), sep='\n')
    top = q[q.pct >= .1]
    print(f'a tenth of the purse or more: {len(top)} men, worth {top.worth.mean():.1f}, below a stand-in {(top.worth < 0).mean():.0%}')
    print('brain and price agree', round(q.f_brain.corr(q.f_price), 2))
