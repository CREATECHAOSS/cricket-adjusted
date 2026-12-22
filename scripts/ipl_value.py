"""IPL Bang for the Buck: every IPL player-season's contract as a share of the official purse, and its Surplus Value.

Step 1 of the feature: builds the 2008-2026 salary table, matches it to our Cricsheet IPL player-seasons and prints a
verification report. It writes nothing unless --out is given (a CSV of the player-season table, for review).

Salary table: data/baselines/ipl_salaries.csv, one row per contract, frozen from the sources below by freeze_baselines.py.
Those originals are not committed; read_sources() reads them from raw/:
  supplemental/wikipedia/ipl_2008_signings.wikitext   2008 in original USD: icons, auction 1 and 2, the Under-19 draft
                                                       (Wikipedia, "List of 2008 Indian Premier League auctions and
                                                       personnel signings"). Replaces outside-edge's hand-typed 2008
                                                       list, whose rupee figures follow no single exchange rate.
  supplemental/ipl_auction/  (github.com/outside-edge/ipl_auction)
      data/acquisitions/sources/wikipedia/ipl_auction_wikipedia.xlsx   2009-2013 auction buys in original USD
      data/acquisitions/auction_all_years.parquet                      2011 retentions (rupees = USD x 45), 2013 Kaggle
                                                                       (USD x 75),
                                                                       2014-2023 auction buys and retentions, 2026 buys.
                                                                       Its 'inferred_retention' rows are dropped: they
                                                                       were inferred from appearances; carry-forward
                                                                       below replaces them.
      auction.csv                    Kaggle 2024 mini-auction buys (rupees)
      ipl_2025_auction_players.csv   Kaggle 2025 full squads: retentions (Base '-') and mega-auction buys (crore)
  ipl_json.zip                       Cricsheet IPL: who played, for whom, with Cricsheet ids
Committed: data/ipl_salary_overrides.csv, hand-audited replacement signings the sources above miss (Gayle 2011, Patidar
  2022, ...), each with its reported fee and the Wikipedia personnel-changes page it was read from. Beats every source.
Our own data: data/white-ball/wb_ml_IPL.json (wb_model.py, then wb_wpa.py), Runs Added per player per match, batting and
  bowling, with `v_gt`, the part earned in confirmed garbage time.

Method:
  purse_pct      contract / the season's official per-team purse; USD for 2008-2013 (USD purse), rupees from 2014.
                 A contract keeps its price through its mega-auction cycle (2008-10, 2011-13, 2014-17, 2018-21,
                 2022-24, 2025-26); in a season without a new row it is carried forward, also across a trade or the
                 2016 draft, and divided by that season's purse.
  matching       a salary row is matched to a Cricsheet id by name, only among the players who played for the same
                 franchise that season (then that franchise in the same cycle, then any franchise that season with a
                 strict name match). Renamed franchises are one franchise (Delhi, Punjab, Bengaluru, Rising Pune).
  total_impact   live Runs Added in the season, batting + bowling: sum of (v - v_gt) over its matches (0 = an average
                 ball). Runs and wickets in a chase that was already decided count 0.2x, as in the page's Balanced
                 impact (wb_wpa.py), so a 75* in a lost-by-65 chase doesn't buy a contract its value.
  Price Par      a zero-sum, budget-constrained baseline. Replacement level R0 = the mean live Runs Added of the
                 cheapest tenth of priced player-seasons (what a minimum-price player gives), rounded to 0.1;
                 RAR = total_impact - R0; market_rate = sum(RAR) / sum(purse_pct) over priced player-seasons, so the
                 league's spend buys exactly the league's runs above replacement.
                 expected = R0 + market_rate x purse_pct; surplus = total_impact - expected (sums to 0 over the league).
                 The plain OLS fit is reported only for its R2: price explains ~2% of a season's impact.

    python scripts/ipl_value.py                             # report
    python scripts/ipl_value.py --raw ../../raw --out x.csv # other raw folder; also write the player-season table
    python scripts/ipl_value.py --json                      # also write data/white-ball/wb_ipl_value.json
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import difflib
import json
import os
from pathlib import Path
import re
import sys
import unicodedata
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
ML = ROOT / 'data' / 'white-ball' / 'wb_ml_IPL.json'
OVERRIDES = ROOT / 'data' / 'ipl_salary_overrides.csv'
SALARIES = ROOT / 'data' / 'baselines' / 'ipl_salaries.csv'
OUT_JSON = ROOT / 'data' / 'white-ball' / 'wb_ipl_value.json'
R0_DECILE = 0.10       # replacement level R0 = mean live RA of the cheapest 10% of priced player-seasons
BUDGET_CUT = 0.04      # 'Budget Buys': contracts at or under 4% of the purse

PURSE_INR_CR = {2014: 60, 2015: 63, 2016: 66, 2017: 66, 2018: 80, 2019: 82, 2020: 85, 2021: 85, 2022: 90, 2023: 95,
                2024: 100, 2025: 120, 2026: 125}
PURSE_USD_M = {2008: 5, 2009: 7, 2010: 7, 2011: 9, 2012: 9, 2013: 12.5}
CYCLES = [(2008, 2010), (2011, 2013), (2014, 2017), (2018, 2021), (2022, 2024), (2025, 2026)]
# rupee figures in outside-edge's parquet that are converted USD: the rate each source used (checked against the
# Wikipedia USD column, and Kaggle 2013 against known 2013 prices: Mendis $725k -> 543.75 lakh)
USD_RATE = {'retained_espncricinfo': 45, 'kaggle_main': 75}
SOURCE_RANK = {'override': -1, 'kaggle_2025': 0, 'retained': 0, 'wiki_2008': 0, 'auction': 1, 'kaggle_main': 2, 'wiki_usd': 2,
               'wikipedia_excel': 3, 'manual': 3}

# players Cricsheet files under a name no rule can reach (auction name, normalized -> Cricsheet name)
ALIASES = {'wanindu hasaranga': 'PWH de Silva', 'mujeeb zadran': 'Mujeeb Ur Rahman', 'rasikh dar': 'Rasikh Salam',
           'digvesh singh': 'DS Rathi'}
# a middle-name initial is not evidence for these: 'Pankaj Singh' is not 'RP Singh'
COMMON_SURNAMES = {'singh', 'sharma', 'kumar', 'patel', 'yadav', 'khan', 'ahmed', 'ahmad', 'shah', 'mishra', 'gupta',
                   'reddy', 'iyer', 'pandey', 'malik', 'das', 'rao', 'raju', 'chahar', 'pandya', 'thakur', 'jadhav'}
COUNTRIES = ['Antigua and Barbuda', 'Trinidad and Tobago', 'Saint Vincent and the Grenadines', 'Saint Kitts and Nevis',
             'New Zealand', 'South Africa', 'Sri Lanka', 'West Indies', 'Saint Lucia', 'United Arab Emirates',
             'Australia', 'England', 'India', 'Pakistan', 'Bangladesh', 'Zimbabwe', 'Netherlands', 'Ireland',
             'Scotland', 'Kenya', 'Barbados', 'Jamaica', 'Guyana', 'Grenada', 'Dominica', 'Afghanistan', 'Canada',
             'Nepal', 'Namibia']


def cycle_of(y: int) -> tuple[int, int]:
    return next(c for c in CYCLES if c[0] <= y <= c[1])


def franchise(team) -> str | None:
    """Any team label (Cricsheet name, code, Kaggle name) -> one franchise code; renamed franchises merged."""
    if team is None or (isinstance(team, float) and np.isnan(team)):
        return None
    s = str(team).strip()
    codes = {'CSK': 'CSK', 'DCH': 'DCH', 'DC': 'DC', 'DD': 'DC', 'GL': 'GL', 'GT': 'GT', 'KTK': 'KTK', 'KKR': 'KKR',
             'LSG': 'LSG', 'MI': 'MI', 'PWI': 'PWI', 'PUNE': 'PWI', 'RPS': 'RPS', 'PBKS': 'PBKS', 'KXIP': 'PBKS',
             'RR': 'RR', 'RCB': 'RCB', 'SRH': 'SRH'}
    if s.upper() in codes:
        return codes[s.upper()]
    low = s.lower()
    for key, code in (('chennai', 'CSK'), ('deccan', 'DCH'), ('delhi', 'DC'), ('gujarat lions', 'GL'),
                      ('gujarat titans', 'GT'), ('kochi', 'KTK'), ('kolkata', 'KKR'), ('lucknow', 'LSG'),
                      ('mumbai', 'MI'), ('pune warriors', 'PWI'), ('rising pune', 'RPS'), ('punjab', 'PBKS'),
                      ('kings xi', 'PBKS'), ('rajasthan', 'RR'), ('royal challengers', 'RCB'), ('sunrisers', 'SRH')):
        if key in low:
            return code
    return None


def norm(s: str) -> str:
    s = unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode()
    s = re.sub(r"[-.'`]", ' ', s.lower())
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z ]', '', s)).strip()


def clean_wiki_name(name: str, country) -> str:
    s = unicodedata.normalize('NFKD', str(name)).encode('ascii', 'ignore').decode().strip()
    for c in ([str(country)] if isinstance(country, str) else []) + COUNTRIES:
        if s.lower().startswith(c.lower() + ' '):
            s = s[len(c):].strip()
            break
    return s


def name_score(full: str, cs: str) -> int:
    """How well an auction name ('Rohit Sharma') fits a Cricsheet name ('RG Sharma'): 100 exact .. 0 no fit."""
    full = ALIASES.get(norm(full), full)
    a, c = norm(full).split(), norm(cs).split()
    if not a or not c:
        return 0
    if a == c:
        return 100
    raw = cs.split()
    init = raw[0].lower() if len(raw) > 1 and raw[0].isupper() and raw[0].isalpha() and len(raw[0]) <= 4 else ''
    rest = c[1:] if init else c
    tail = 5 if rest and rest[-1] == a[-1] else 0         # surname where a surname goes: 'RA Jadeja' beats 'R Ravindra'
    if rest and all(t in a for t in rest):
        if not init or len(rest) >= 2:
            return 90 + tail                              # 'Prasidh Krishna' / 'B Sai Sudharsan', or a superset
        if a[0][0] == init[0]:
            return 88 + tail                              # first-name initial fits
        if a[0][0] in init[1:] and rest[-1] not in COMMON_SURNAMES:
            return 80                                     # known by a middle name: 'Thisara' = NLTC, 'Albie' = JA
        if rest[-1] == a[-1] and set(init) <= {t[0] for t in a[:-1]}:
            return 88                                     # every initial is one of the given names: 'Syed Khaleel' = KK
        if rest[-1] == a[0] and any(t[0] == init[0] for t in a[1:]):
            return 85                                     # 'Varun Chakaravarthy' -> 'CV Varun' (given name filed as surname)
        return 0                                          # surname only: 'Shivalik Sharma' is not 'RG Sharma'
    ratio = lambda x, y: difflib.SequenceMatcher(None, x, y).ratio()
    if init and a[0][0] == init[0] and len(c) > 1 and ratio(a[-1], c[-1]) >= 0.85:
        return 75                                         # spelling variant of the surname
    if not init and len(a) > 1 and len(c) > 1 and (
            (a[-1] == c[-1] and ratio(a[0], c[0]) >= 0.8) or (a[0] == c[0] and ratio(a[-1], c[-1]) >= 0.7)):
        return 75                                         # 'Siddarth Kaul' / 'Siddharth Kaul', 'Shahbaz Ahamad' / 'Ahmed'
    return 0


# ---------------------------------------------------------------- Cricsheet: who played, for whom
def load_cricsheet(zpath: Path) -> pd.DataFrame:
    rows = {}
    with zipfile.ZipFile(zpath) as z:
        for n in z.namelist():
            if not n.endswith('.json'):
                continue
            info = json.loads(z.read(n))['info']
            yr = int(info['dates'][0][:4])
            reg = info['registry']['people']
            for team, pl in info['players'].items():
                for p in pl:
                    rows.setdefault((reg[p], yr, franchise(team)), p)
    cs = pd.DataFrame([{'cid': k[0], 'season': k[1], 'fr': k[2], 'name': v} for k, v in rows.items()])
    return cs


def load_impact() -> pd.DataFrame:
    ml = json.loads(ML.read_text(encoding='utf-8'))
    year = [m[ml['match_cols'].index('year')] for m in ml['matches']]
    out = defaultdict(lambda: [0.0, 0.0, 0, 0])               # bat live RA, bowl live RA, balls faced, balls bowled
    for key, cols, ra_i, ball_i in (('bat', ml['bat_cols'], 0, 2), ('bowl', ml['bowl_cols'], 1, 3)):
        if 'v_gt' not in cols:
            sys.exit(f'{ML.name} has no v_gt column: run scripts/wb_wpa.py on it first.')
        ip, im, it, iv, ig, ib = (cols.index(c) for c in ('p', 'm', 't', 'v', 'v_gt', 'balls'))
        for r in ml[key]:
            k = (ml['players'][r[ip]], year[r[im]], franchise(ml['teams'][r[it]]))
            out[k][ra_i] += r[iv] - r[ig]                     # live Runs Added: garbage time counts 0.2x
            out[k][ball_i] += r[ib]
    return pd.DataFrame([{'name': k[0], 'season': k[1], 'fr': k[2], 'bat_ra': v[0], 'bowl_ra': v[1],
                          'bf': v[2], 'bb': v[3]} for k, v in out.items()])


# ---------------------------------------------------------------- salary rows
def parse_2008(path: Path) -> pd.DataFrame:
    t = path.read_text(encoding='utf-8')
    link = lambda s: re.sub(r'\{\{[^}]*\}\}', '', re.sub(r'\[\[(?:[^|\]]*\|)?([^\]]*)\]\]', r'\1', s)).strip()
    rows = []

    def table(section):
        i = t.find(section)
        j = t.find('|}', i)
        for line in t[i:j].split('\n'):
            if line.startswith('|') and '||' in line and not line.startswith('|-'):
                yield [link(c) for c in line.lstrip('|').split('||')]

    for c in table('===Icon players==='):
        rows.append((c[0], c[1], float(c[3]) * 1000, 'icon'))
    for c in table('===Auction-1==='):
        if c[7].strip():
            rows.append((c[2], c[6], float(c[7]) * 1000, 'auction'))
    for c in table('===Auction-2==='):
        if c[5].strip() and franchise(c[4]):
            rows.append((c[1], c[4], float(c[5]) * 1000, 'auction'))
    for c in table('===Under-19 Draft==='):
        if c[2].strip():
            rows.append((c[0], c[1], float(c[2]) * 1000, 'draft'))
    df = pd.DataFrame(rows, columns=['player', 'team', 'usd', 'kind'])
    df['player'] = df.player.str.replace(r'^R Jadeja$', 'Ravindra Jadeja', regex=True)
    df['year'], df['source'], df['lakh'] = 2008, 'wiki_2008', np.nan
    return df


def read_sources(raw: Path) -> tuple[pd.DataFrame, list[str]]:
    """Every contract in the original files, in the columns of data/baselines/ipl_salaries.csv."""
    A = raw / 'supplemental' / 'ipl_auction'
    notes = []
    parts = [parse_2008(raw / 'supplemental' / 'wikipedia' / 'ipl_2008_signings.wikitext')]

    w = pd.read_excel(A / 'data/acquisitions/sources/wikipedia/ipl_auction_wikipedia.xlsx')
    w = w[w.year.between(2009, 2013)].copy()
    w['usd'] = pd.to_numeric(w.dollar_auc_price.astype(str).str.replace(',', ''), errors='coerce')
    w = w[w.usd.notna()]
    parts.append(pd.DataFrame({'year': w.year.astype(int), 'player': [clean_wiki_name(n, c) for n, c in zip(w.name, w.country)],
                               'team': w.this_year_team, 'usd': w.usd, 'lakh': np.nan, 'kind': 'auction', 'source': 'wiki_usd'}))

    pq = pd.read_parquet(A / 'data/acquisitions/auction_all_years.parquet')
    pq = pq[(pq.status != 'UNSOLD') & pq.final_price_lakh.notna() & (pq.source != 'inferred_retention')
            & ~((pq.year == 2008) | (pq.year == 2025))]
    pq = pq[~((pq.year <= 2013) & (pq.source == 'wikipedia_excel'))]   # same rows, read in USD above
    # the 2009/2010 hand lists: their auction rows repeat the Wikipedia USD rows; the other 27 + 29 rows are not
    # auction contracts (Gayle 2009 at 40 lakh while on his $800k 2008 deal, Kohli 2010, Kumble 2010), so drop them
    pq = pq[~pq.source.isin(['manual_2009', 'manual_2010'])]
    old = pq.year <= 2013
    usd = np.where(old, pq.final_price_lakh * 1e5 / pq.source.map(USD_RATE).fillna(np.nan), np.nan)
    src = pq.source.str.replace(r'^(manual)_\d+$', r'\1', regex=True).str.replace(r'^auction_\d+$|^wikipedia_2026$', 'auction', regex=True)
    src = src.where(~pq.source.str.startswith('retained'), 'retained')
    parts.append(pd.DataFrame({'year': pq.year, 'player': pq.player_name, 'team': pq.team, 'usd': usd,
                               'lakh': np.where(old, np.nan, pq.final_price_lakh), 'kind': pq.acquisition_type, 'source': src}))
    bad = pq[old & pq.source.map(USD_RATE).isna()]
    if len(bad):
        notes.append(f'{len(bad)} pre-2014 parquet rows with no known USD rate dropped')

    k24 = pd.read_csv(A / 'auction.csv')
    parts.append(pd.DataFrame({'year': 2024, 'player': k24.PLAYER, 'team': k24.TEAM, 'usd': np.nan,
                               'lakh': k24['PRICE PAID'] / 1e5, 'kind': 'auction', 'source': 'auction'}))
    k25 = pd.read_csv(A / 'ipl_2025_auction_players.csv')
    k25['cr'] = pd.to_numeric(k25.Sold, errors='coerce')
    k25 = k25[k25.cr.notna() & (k25.Team != '-')]
    parts.append(pd.DataFrame({'year': 2025, 'player': k25.Players, 'team': k25.Team, 'usd': np.nan, 'lakh': k25.cr * 100,
                               'kind': np.where(k25.Base == '-', 'retained', 'auction'), 'source': 'kaggle_2025'}))
    return pd.concat(parts, ignore_index=True), notes


def load_salaries() -> pd.DataFrame:
    ov = pd.read_csv(OVERRIDES)
    sal = pd.concat([pd.read_csv(SALARIES), pd.DataFrame({
        'year': ov.season, 'player': ov.player, 'team': ov.team, 'usd': ov.price_usd, 'lakh': ov.price_lakh, 'kind': ov.kind,
        'source': 'override'})], ignore_index=True)
    sal['fr'] = sal.team.map(franchise)
    sal['year'] = sal.year.astype(int)
    sal['purse_pct'] = np.where(sal.year <= 2013, sal.usd / sal.year.map(PURSE_USD_M).astype(float) / 1e6,
                                sal.lakh / sal.year.map(PURSE_INR_CR).astype(float) / 100)
    sal = sal[sal.purse_pct.notna() & (sal.purse_pct > 0)].reset_index(drop=True)
    return sal


# ---------------------------------------------------------------- matching
def match(sal: pd.DataFrame, cs: pd.DataFrame) -> pd.DataFrame:
    by_fs = defaultdict(list)
    by_s = defaultdict(list)
    by_fc = defaultdict(set)
    by_c = defaultdict(set)
    for r in cs.drop_duplicates(['cid', 'season', 'fr']).itertuples():
        by_fs[(r.fr, r.season)].append((r.cid, r.name))
        by_s[r.season].append((r.cid, r.name))
        by_fc[(r.fr, cycle_of(r.season))].add((r.cid, r.name))
        by_c[cycle_of(r.season)].add((r.cid, r.name))
    cache = {}

    def best(player, pool, need):
        sc = {}
        for cid, nm in pool:
            k = (player, nm)
            if k not in cache:
                cache[k] = name_score(player, nm)
            sc[cid] = max(sc.get(cid, 0), cache[k])
        if not sc:
            return None
        top = max(sc.values())
        win = [c for c, v in sc.items() if v == top]
        return (win[0], top) if top >= need and len(win) == 1 else None

    n = len(sal)
    cids, how, score = [None] * n, [None] * n, [0] * n
    known = defaultdict(set)                               # cid -> full names it was matched to within its own team
    for i, r in enumerate(sal.itertuples()):
        if not r.fr:
            continue
        cyc = cycle_of(r.year)
        for label, pool in (('team-season', by_fs[(r.fr, r.year)]), ('team-cycle', by_fc[(r.fr, cyc)])):
            got = best(r.player, pool, 75)
            if got:
                cids[i], how[i], score[i] = got[0], label, got[1]
                known[got[0]].add(norm(r.player))
                break
    # across franchises (a mislabelled team, a player bought who then turned out elsewhere): a strict name fit, and
    # never onto a player already known by another full name ('Rahul Sharma' is not 'RG Sharma' = 'Rohit Sharma')
    for i, r in enumerate(sal.itertuples()):
        if cids[i]:
            continue
        cyc = cycle_of(r.year)
        for label, pool in (('any-team-season', by_s[r.year]), ('any-team-cycle', by_c[cyc])):
            got = best(r.player, pool, 90)
            if got and (not known[got[0]] or norm(r.player) in known[got[0]]):
                cids[i], how[i], score[i] = got[0], label, got[1]
                break
    sal = sal.assign(cid=cids, how=how, score=score)
    sal['rank'] = sal.source.map(SOURCE_RANK).fillna(4)
    return sal


def build(raw: Path):
    cs = load_cricsheet(raw / 'ipl_json.zip')
    notes = []
    late = sorted(set(cs.season[cs.season > max(PURSE_INR_CR)]))
    if late:                                               # a new season has no official purse or contracts here yet
        notes.append(f'IPL {", ".join(map(str, late))} left out: add its purse (PURSE_INR_CR), cycle (CYCLES) and contracts '
                     '(data/ipl_salary_overrides.csv) to value it')
        cs = cs[cs.season <= max(PURSE_INR_CR)]
    imp = load_impact()
    ps = cs.merge(imp, on=['name', 'season', 'fr'], how='left').fillna({'bat_ra': 0, 'bowl_ra': 0, 'bf': 0, 'bb': 0})
    ps['balls'] = ps.bf + ps.bb
    ps['total_impact'] = ps.bat_ra + ps.bowl_ra
    sal = load_salaries()
    sal = match(sal, cs)
    # one contract per (player, season): best source, then the dearer row
    con = (sal[sal.cid.notna()].sort_values(['cid', 'year', 'rank', 'purse_pct'], ascending=[True, True, True, False])
           .drop_duplicates(['cid', 'year']))
    direct = {(r.cid, r.year): r for r in con.itertuples()}
    hist = defaultdict(list)
    for r in con.itertuples():
        hist[r.cid].append(r)
    price, src, team_paid, pct, ctr_year = [], [], [], [], []
    for r in ps.itertuples():
        d = direct.get((r.cid, r.season))
        if d is None:
            c0, c1 = cycle_of(r.season)
            prev = [h for h in hist[r.cid] if c0 <= h.year < r.season]
            d = max(prev, key=lambda h: h.year) if prev else None
            kind = 'carried' if d is not None else None
        else:
            kind = 'direct'
        if d is None:
            price.append(np.nan); src.append(None); team_paid.append(None); pct.append(np.nan); ctr_year.append(np.nan)
            continue
        if r.season <= 2013:
            usd = d.usd
            price.append(usd); p = usd / PURSE_USD_M[r.season] / 1e6
        else:
            lakh = d.lakh if d.year >= 2014 else np.nan
            price.append(lakh); p = lakh / PURSE_INR_CR[r.season] / 100
        src.append(kind); team_paid.append(d.fr); pct.append(p); ctr_year.append(d.year)
    ps['price'], ps['price_src'], ps['contract_fr'], ps['purse_pct'], ps['contract_year'] = price, src, team_paid, pct, ctr_year
    return ps, sal, notes


def fmt_price(season, price):
    if pd.isna(price):
        return '-'
    return f'${price / 1e6:.3g}M' if season <= 2013 else f'Rs{price / 100:.2f}Cr'


def export(ps: pd.DataFrame, fit: dict) -> None:
    """wb_ipl_value.json: one row per priced player-season (key 'seasons', not 'rows', so dash.js keeps the whole
    object: players and cols too); careers and franchises are summed in the browser so the
    era and team filters apply to them."""
    q = ps[ps.purse_pct.notna()].sort_values(['season', 'fr', 'name'])
    names = sorted(q.name.unique())
    ix = {n: i for i, n in enumerate(names)}
    cols = ['p', 'season', 'fr', 'paid_by', 'src', 'price', 'pct', 'ra', 'bat', 'bowl', 'balls', 'exp', 'surplus']
    src = {'direct': 0, 'carried': 1}
    rows = [[ix[r.name], int(r.season), r.fr, r.contract_fr if isinstance(r.contract_fr, str) and r.contract_fr != r.fr else 0, src[r.price_src],
             fmt_price(r.season, r.price), round(r.purse_pct * 100, 2), round(r.total_impact, 1), round(r.bat_ra, 1),
             round(r.bowl_ra, 1), int(r.balls), round(r.expected, 1), round(r.surplus, 1)] for r in q.itertuples()]
    cov = {int(s): [round(d.purse_pct.notna().mean() * 100, 1),
                    round(d.balls[d.purse_pct.notna()].sum() / max(d.balls.sum(), 1) * 100, 1)]
           for s, d in ps.groupby('season')}
    meta = dict(fit, budget_cut_pct=BUDGET_CUT * 100, cycles=CYCLES, purse_usd_m=PURSE_USD_M, purse_inr_cr=PURSE_INR_CR,
                coverage_cols=['players_pct', 'balls_pct'], coverage=cov,
                coverage_all=[round(ps.purse_pct.notna().mean() * 100, 1),
                              round(ps.balls[ps.purse_pct.notna()].sum() / ps.balls.sum() * 100, 1)],
                src_codes=['direct', 'carried'], overrides=int(pd.read_csv(OVERRIDES).shape[0]),
                note='pct is % of that season\'s official purse; 2008-13 contracts in USD against the USD purse; '
                     'ra, bat, bowl are live Runs Added (v - v_gt: garbage time counts 0.2x)')
    OUT_JSON.write_text(json.dumps({'meta': meta, 'players': names, 'cols': cols, 'seasons': rows},
                                   separators=(',', ':'), allow_nan=False), encoding='utf-8')
    print(f'\nwrote {OUT_JSON.relative_to(ROOT)} ({OUT_JSON.stat().st_size / 1024:.0f} KB, {len(rows)} rows)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--raw', default=str(ROOT / 'raw'))
    ap.add_argument('--out')
    ap.add_argument('--json', action='store_true', help=f'write {OUT_JSON.relative_to(ROOT)}')
    a = ap.parse_args()
    pd.set_option('display.width', 250); pd.set_option('display.max_rows', 500); pd.set_option('display.max_columns', 30)
    ps, sal, notes = build(Path(a.raw))

    print('== Salary rows by season and source (priced, unsold dropped)')
    print(sal.pivot_table(index='year', columns='source', values='player', aggfunc='count', fill_value=0).to_string())
    print('\nSalary rows matched to a Cricsheet id:', f'{sal.cid.notna().mean():.1%}', '| by tier:',
          sal.how.value_counts(dropna=False).to_dict(), '| by name score:', sal.score.value_counts().sort_index().to_dict())
    weak = sal[sal.cid.notna() & (sal.score < 88)]
    if len(weak):
        nm = dict(zip(ps.cid, ps.name))
        print(f'  weakest matches (score < 88), {len(weak)} rows, for eyeballing:')
        print('   ', '; '.join(f'{r.year} {r.player} -> {nm.get(r.cid)}' for r in weak.itertuples()))
    for n in notes:
        print('note:', n)

    # ---- fit
    pr = ps[ps.purse_pct.notna()].copy()
    X = np.c_[np.ones(len(pr)), pr.purse_pct]
    (a0, b0), *_ = np.linalg.lstsq(X, pr.total_impact, rcond=None)
    ols = a0 + b0 * pr.purse_pct
    r2 = 1 - ((pr.total_impact - ols) ** 2).sum() / ((pr.total_impact - pr.total_impact.mean()) ** 2).sum()
    R0 = round(float(pr.total_impact[pr.purse_pct <= pr.purse_pct.quantile(R0_DECILE)].mean()), 1)
    rate = (pr.total_impact - R0).sum() / pr.purse_pct.sum()
    ps['expected'] = R0 + rate * ps.purse_pct
    ps['surplus'] = ps.total_impact - ps.expected
    pr['expected'] = R0 + rate * pr.purse_pct

    print('\n== 1. Coverage by season (Cricsheet player-seasons with a contract price)')
    g = ps.groupby('season').apply(lambda d: pd.Series({
        'players': len(d), 'priced': d.purse_pct.notna().sum(), 'direct': (d.price_src == 'direct').sum(),
        'carried': (d.price_src == 'carried').sum(), 'players_%': d.purse_pct.notna().mean() * 100,
        'balls_%': d.balls[d.purse_pct.notna()].sum() / max(d.balls.sum(), 1) * 100,
        'sum_purse_pct/team': d.purse_pct.sum() / d.fr.nunique() * 100}), include_groups=False)
    print(g.round(1).to_string())
    print(f"ALL: players {ps.purse_pct.notna().mean():.1%}, balls {ps.balls[ps.purse_pct.notna()].sum() / ps.balls.sum():.1%}")
    print('(sum_purse_pct/team: share of each purse spent on players who played; above 100 means contracts were over-counted)')

    print('\n== 2. Spot checks')
    for who in ['V Kohli', 'MS Dhoni', 'RG Sharma', 'JJ Bumrah', 'SP Narine', 'CH Gayle']:
        d = ps[ps.name == who].sort_values('season')
        t = pd.DataFrame({'season': d.season, 'team': d.fr, 'src': d.price_src.fillna('MISSING'),
                          'ctr_yr': d.contract_year.astype('Int64'), 'price': [fmt_price(s, p) for s, p in zip(d.season, d.price)],
                          'purse_%': (d.purse_pct * 100).round(1), 'RA': d.total_impact.round(1), 'surplus': d.surplus.round(1)})
        print(f'\n-- {who}'); print(t.to_string(index=False))

    print('\n== 3. Top 15 unpriced player-seasons by balls (faced + bowled)')
    print(ps[ps.purse_pct.isna()].nlargest(15, 'balls')[['season', 'name', 'fr', 'bf', 'bb', 'total_impact']].round(1).to_string(index=False))

    print(f'\n== OLS (insight only): total_impact = {a0:.2f} + {b0:.2f} x purse_pct   (R2 {r2:.3f}, n {len(pr)})')
    print(f'== Price Par (live Runs Added): R0 {R0} (cheapest {R0_DECILE:.0%} of priced seasons), '
          f'market_rate {rate:.2f} RA per full purse = {rate / 100:.3f} RA per 1% of purse')
    print(f'   expected at 1% purse {R0 + rate * 0.01:.2f}, at 4% {R0 + rate * 0.04:.2f}, at 15% {R0 + rate * 0.15:.2f}; '
          f'league surplus sums to {ps.surplus.sum():.1e}')
    print(f'   mean RA: priced {pr.total_impact.mean():.2f}, unpriced {ps[ps.purse_pct.isna()].total_impact.mean():.2f}, '
          f'all {ps.total_impact.mean():.2f}')
    pr['bin'] = pd.qcut(pr.purse_pct, 10, duplicates='drop')
    print(pr.groupby('bin', observed=True).agg(n=('cid', 'size'), purse_pct=('purse_pct', 'mean'), RA=('total_impact', 'mean'),
                                                expected=('expected', 'mean'), balls=('balls', 'mean')).round(3).to_string())
    print('   residual mean by season:', (pr.total_impact - pr.expected).groupby(pr.season).mean().round(1).to_dict())

    cols = ['season', 'name', 'fr', 'price_src', 'purse_pct', 'total_impact', 'expected', 'surplus']
    show = lambda d: d[cols].assign(purse_pct=(d.purse_pct * 100).round(1)).round(1).to_string(index=False)
    q = ps[ps.purse_pct.notna()]
    print('\n== 4a. Top 10 single-season steals'); print(show(q.nlargest(10, 'surplus')))
    print('\n== 4b. Top 10 single-season busts'); print(show(q.nsmallest(10, 'surplus')))

    car = q.groupby('cid').agg(name=('name', 'last'), seasons=('season', 'nunique'), first=('season', 'min'), last=('season', 'max'),
                               purse_pct=('purse_pct', 'sum'), RA=('total_impact', 'sum'), surplus=('surplus', 'sum'))
    car = car[car.seasons >= 3].assign(purse_pct=lambda d: (d.purse_pct * 100).round(1)).round(1)
    print('\n== 5a. Career Surplus Value, top 10 (min 3 priced seasons)'); print(car.nlargest(10, 'surplus').to_string(index=False))
    print('\n== 5b. Career Surplus Value, bottom 10'); print(car.nsmallest(10, 'surplus').to_string(index=False))

    fr = q.groupby('fr').agg(seasons=('season', 'nunique'), player_seasons=('cid', 'size'), purses_spent=('purse_pct', 'sum'),
                             RA=('total_impact', 'sum'), surplus=('surplus', 'sum'))
    fr['RA_per_purse'] = fr.RA / fr.purses_spent
    fr['surplus_per_season'] = fr.surplus / fr.seasons
    print('\n== 6. Franchise Moneyball (priced player-seasons; purses_spent = sum of purse_pct, 1.0 = one full purse)')
    print(fr.sort_values('surplus_per_season', ascending=False).round(2).to_string())

    if a.out:
        ps.to_csv(a.out, index=False)
        print('\nwrote', a.out)
    if a.json:
        export(ps, dict(r0=R0, market_rate=round(rate, 3), ols_a=round(a0, 3), ols_b=round(b0, 3), r2=round(r2, 4),
                        n_priced=len(pr)))


if __name__ == '__main__':
    main()
