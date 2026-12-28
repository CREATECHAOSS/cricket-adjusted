"""The Scout: birth dates for men capped since the archive ends (March 2024), from files already on this machine. No birth date is guessed.

    python scripts/heavy.py scripts/scout_ages.py            # writes data/scout/ages.csv

The archive's list of players has some who were not capped yet, and the 2022 and 2023 IPL auction lists have dates of birth. A man gets a date only
if his name and country fit one date and no other. Used for today's list only: never for a past year, where having a date would say who made it.
"""
import re
import unicodedata
import zipfile

import pandas as pd

from career_data import RAW
from scout_data import ROOT, load, stand

LISTS = ('kaggle_2022/IPL2022_Player_Auction_List.csv', 'kaggle_2023/IPL_2023_Auction_Pool.csv')


def words(s):
    return re.sub('[^a-z ]', '', unicodedata.normalize('NFD', str(s)).lower().replace('-', ' ')).split()


def fits(name, full):
    """'JG Bethell' or 'Jacob Bethell' against words of a full name."""
    w = words(name)
    if len(w) < 2 or len(full) < 2 or w[-1] != full[-1]:
        return False
    return w == full or (name.split()[0].isupper() and w[0][0] == full[0][0] and (len(w[0]) == 1 or len(full) == 2 or w[0][1] == full[1][0]))


def main():
    a, p, who = load()
    d = stand(a, p, who, a.day.max(), 'capped', 0).set_index('pid')
    with zipfile.ZipFile(RAW / 'historical' / 'archive (3).zip') as z:
        P = pd.read_csv(z.open('players_info.csv'))
    P = P[(P.gender == 'M') & P.dob.notna() & (P.dob > '1984')]
    team = a[a.fmt != 'LEAGUE'].drop_duplicates('pid', keep='last').set_index('pid').team
    home = P.assign(team=('k:' + P.player_id.astype(str)).map(team)).dropna(subset=['team', 'country_id']).groupby('team').country_id.agg(lambda c: c.mode()[0])
    known = [(words(n), str(b)[:10], c, 'archive') for n, b, c in zip(P.player_name, P.dob, P.country_id)]
    for f in LISTS:
        q = pd.read_csv(RAW / 'supplemental/ipl_auction/data/acquisitions/sources' / f, encoding='utf-8-sig', encoding_errors='replace')
        b = pd.to_datetime(q.DOB, dayfirst=True, errors='coerce')
        known += [(words(f'{i} {j}'), str(t.date()), c.strip(), 'auction list') for i, j, t, c in zip(q['First Name'], q.Surname, b, q.Country) if pd.notna(t)]
    rows = []
    for pid, r in d[d.age.isna()].iterrows():
        hit = {b: s for n, b, c, s in known if fits(r['name'], n) and c in (home.get(r.team), r.team)}
        if len(hit) == 1 and 17 < a.day.max() - int(next(iter(hit))[:4]) < 41:
            rows.append((pid, r['name'], r.team, *next(iter(hit.items()))))
    pd.DataFrame(rows, columns=['pid', 'name', 'team', 'born', 'source']).sort_values('pid').to_csv(ROOT / 'data/scout/ages.csv', index=False, lineterminator='\n')
    print(len(d), 'new caps;', int(d.age.notna().sum()), 'with an age already;', len(rows), 'added')
    print([(r[1], r[3]) for r in rows])


if __name__ == '__main__':
    main()
