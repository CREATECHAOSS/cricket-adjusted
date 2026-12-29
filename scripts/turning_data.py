"""Every past tournament as fixtures, tables and a knock-out bracket, for The Turning Points. Nothing here is a forecast.

    python scripts/heavy.py --need 1 scripts/turning_data.py        # raw/ zips -> .refresh/turning/cups.json, and prints each bracket to be checked by eye

A cup: groups (stage 1), a second round of groups if it had one, and the knock-outs. Each knock-out place is written as (group, rank in it) or as the
winner or loser of an earlier knock-out, read off what really happened: `W0`, `L0`, `A1`. replay() then has to send every real side to its real place.

Left out: the Syed Mushtaq Ali Trophy and the Blast of 2020 and 2026 (places decided across groups), the first Bangladesh Premier League (its
semi-finals aren't on file), the World Test Championship's league stage (three so far, too few to test; its finals are in), and tournaments still going on.
Washed-out matches with no file are taken as known from the start: one point each.
"""
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from put_right import put_right

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
OUT = HERE.parent / '.refresh' / 'turning'
LEAGUES = 'IPL BBL PSL CPL NTB SAT ILT MLC BPL LPL'.split()
NAME = dict(IPL='IPL', BBL='Big Bash', PSL='Pakistan Super League', CPL='Caribbean Premier League', NTB='T20 Blast', SAT='SA20', ILT='ILT20', MLC='Major League Cricket',
            BPL='Bangladesh Premier League', LPL='Lanka Premier League')
WHOLE = [('ODI', "(icc )?(men.s )?(cricket )?world cup", 'World Cup'), ('T20I', "(icc )?(men.s )?(t20 world cup|world t20|world twenty20)", 'T20 World Cup'), ('ODI', '(icc )?(men.s )?champions trophy', 'Champions Trophy')]
# Afghanistan's matches, which Cricsheet withholds and no file here holds: date, sides, winner, the first side's lead in runs a match
AFGHAN = {'T20 World Cup 2010': [('2010-05-01', 'India', 'Afghanistan', 'India', 'A'), ('2010-05-05', 'South Africa', 'Afghanistan', 'South Africa', 'C')],
          'T20 World Cup 2012': [('2012-09-19', 'India', 'Afghanistan', 'India', 'A'), ('2012-09-21', 'England', 'Afghanistan', 'England', 'A')],
          'T20 World Cup 2014': [('2014-03-16', 'Bangladesh', 'Afghanistan', 'Bangladesh', 'A'), ('2014-03-18', 'Afghanistan', 'Hong Kong', 'Afghanistan', 'A'), ('2014-03-20', 'Nepal', 'Afghanistan', 'Nepal', 'A')],
          'T20 World Cup 2026': [('2026-02-08', 'New Zealand', 'Afghanistan', 'New Zealand', 'D'), ('2026-02-11', 'South Africa', 'Afghanistan', 'South Africa', 'D'),
                                 ('2026-02-16', 'Afghanistan', 'United Arab Emirates', 'Afghanistan', 'D'), ('2026-02-19', 'Afghanistan', 'Canada', 'Afghanistan', 'D')],
          'World Cup 2003': [('2003-02-13', 'Zimbabwe', 'England', 'Zimbabwe', 'A'), ('2003-02-21', 'Kenya', 'New Zealand', 'Kenya', 'B')],       # not played: England and New Zealand stayed away
          'World Cup 2007': [('2007-03-14', 'Kenya', 'Canada', 'Kenya', 'C')], 'Champions Trophy 2004': [('2004-09-12', 'South Africa', 'Bangladesh', 'South Africa', None)]}      # not on file
SKIP = {'BPL 2012', 'NTB 2020', 'NTB 2026', 'BBL 2012', 'BBL 2013', 'BPL 2013', 'CPL 2014', 'CPL 2016', 'NTB 2015'}         # the last six: matches missing from the files, so their tables don't add up


def files():
    """Every men's match of these competitions: sides, result and enough of the score for net run rate."""
    from every_ball import FILES, root
    f = OUT / 'files.json'
    if f.exists():
        return json.loads(f.read_text(encoding='utf-8'))
    out, more = [], HERE.parent / 'data/baselines/supplemental'
    for c in ['ODI', 'T20I', *LEAGUES]:
        name = FILES.get(c, f'leagues/{c.lower()}_male_json.zip')
        for path in [root() / name] + [p for p in [more / name] if c in ('ODI', 'T20I') and p.exists()]:
            with zipfile.ZipFile(path) as z:
                for n in z.namelist():
                    if not n.endswith('.json'):
                        continue
                    d = put_right(n, json.loads(z.read(n)))
                    i, e = d['info'], d['info'].get('event') or {}
                    if i.get('gender') != 'male' or c in ('ODI', 'T20I') and not cup_name(c, e.get('name'), i['dates'][0]):
                        continue
                    inn, extra = [], []
                    for x in d.get('innings', []):
                        r = w = b = ten = fours = 0
                        for q in (q for o in x.get('overs', []) for q in o['deliveries']):
                            r, b = r + q['runs']['total'], b + (not {'wides', 'noballs'} & set(q.get('extras', {})))
                            w += sum(k['kind'] not in ('retired hurt', 'retired not out') for k in q.get('wickets', []))
                            ten = r if b <= 60 else ten
                            fours += q['runs']['batter'] in (4, 6) and not q['runs'].get('non_boundary')
                        (extra if x.get('super_over') else inn).append([x['team'], r, w, b, ten, fours, x.get('target', {}).get('runs'), x.get('target', {}).get('overs')])
                    o = i.get('outcome', {})
                    out.append(dict(c=c, id=n[:-5], date=i['dates'][0], teams=i['teams'], event=e.get('name'), num=e.get('match_number'), group=e.get('group'), stage=e.get('stage'), season=str(i.get('season')),
                                    venue=i['venue'], overs=i.get('overs'), inn=inn, extra=extra, method=o.get('method'),
                                    won=o.get('winner') or o.get('eliminator') or o.get('bowl_out'), tie=o.get('result') == 'tie', none=o.get('result') == 'no result'))
    OUT.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(out), encoding='utf-8')
    return out


def cup_name(c, event, date):
    n = next((n for f, p, n in WHOLE if f == c and re.fullmatch(p, (event or '').strip().lower())), None)
    return n and f'{n} {date[:4]}'


def rates(m):
    """[side, runs for, overs for, runs against, overs against] as net run rate counts them, or None without two innings."""
    if m['none'] or len(m['inn']) < 2 or 'awarded' in (m['method'] or '').lower():
        return None
    full, (a, b) = m['overs'], m['inn'][:2]
    overs = lambda x, most: most if x[2] >= 10 else min(x[3] / 6, most)
    most = float(b[7] or full)
    if b[6] and b[6] != a[1] + 1:                                         # a target changed by rain: the first side counts as making one fewer, in as many overs
        return [a[0], b[6] - 1, most, b[1], overs(b, most)]
    return [a[0], a[1], overs(a, full), b[1], overs(b, most)]


# ---------------------------------------------------------------- the cups
def cups():
    by = defaultdict(list)
    for m in files():
        c = m['c']
        if c == 'PSL':                                                    # the spring's league and the autumn's knock-outs of 2020; the split season of 2021
            y = 2020 if '2020-01' < m['date'] < '2021-01' else 2021 if m['date'] < '2021-12' and m['date'] > '2021-01' else int(m['date'][:4])
        else:
            y = int(m['season'][:4]) if c == 'LPL' else int(m['season'][:2] + m['season'][-2:]) if c in LEAGUES else int(m['date'][:4])
        y = {('IPL', 2010): 2010, ('IPL', 2021): 2020 if m['date'] < '2021-01' else 2021}.get((c, y), y)
        by[f'{c} {y}' if c in LEAGUES else cup_name(c, m['event'], m['date'])].append(m)
    for m in by['T20 World Cup 2024']:
        if m['date'] == '2024-06-26':
            m['stage'] = 'Semi Final'                                     # Afghanistan's: the copy we hold doesn't say
    old = old_afghan()
    for k, v in old.items():
        have = {(m['date'], frozenset(m['teams'])) for m in by.get(k, [])}
        by[k] += [m for m in v if (m['date'], frozenset(m['teams'])) not in have]
    order = lambda m: (m['date'], m['num'] or (50 if m['stage'] else 0), m['id'])
    return {k: sorted(v, key=order) for k, v in sorted(by.items())}


def old_afghan():
    """Afghanistan's World Cup matches of 2015 and 2019, from the scorecards behind Greatest Sides, and the results listed above."""
    import pandas as pd
    out = defaultdict(list)
    row = lambda c, date, a, b, won, venue, group: dict(c=c, id=f'x{date}-{a[:3]}-{b[:3]}', date=date, teams=[a, b], event=None, num=None, group=group, stage=None, season=date[:4], venue=venue,
                                                        overs=None, inn=[], extra=[], method=None, won=won, tie=False, none=False)
    m = pd.read_parquet(HERE.parent / '.refresh/sides/ODI_match.parquet')
    for r in m[(m.t0 == 'Afghanistan') | (m.t1 == 'Afghanistan')].itertuples():
        d = str(r.date)[:10]
        for k, lo, hi, g in (('World Cup 2015', '2015-02-14', '2015-03-15', 'A'), ('World Cup 2019', '2019-05-30', '2019-07-07', None)):
            if lo <= d <= hi:
                out[k].append(row('ODI', d, r.t0, r.t1, r.t0 if r.res == 1 else r.t1, r.venue, g))
    for k, v in AFGHAN.items():
        for d, a, b, won, g in v:
            out[k].append(row('T20I', d, a, b, won, '', g))
    return out


KO = re.compile('final|qualifier|knockout|challenger|race|elimin', re.I)
# the first day of a second round of groups
SECOND = {'T20 World Cup 2007': '2007-09-16', 'T20 World Cup 2009': '2009-06-11', 'T20 World Cup 2010': '2010-05-06', 'T20 World Cup 2012': '2012-09-27', 'T20 World Cup 2014': '2014-03-21',
          'T20 World Cup 2016': '2016-03-15', 'T20 World Cup 2021': '2021-10-23', 'T20 World Cup 2022': '2022-10-22', 'T20 World Cup 2024': '2024-06-19', 'T20 World Cup 2026': '2026-02-21',
          'World Cup 2003': '2003-03-07', 'World Cup 2007': '2007-03-27', 'Champions Trophy 2006': '2006-10-15'}
SEEDED = {'T20 World Cup 2007', 'T20 World Cup 2009', 'T20 World Cup 2010', 'T20 World Cup 2012', 'T20 World Cup 2024', 'T20 World Cup 2026', 'World Cup 2007'}     # a side kept its place in the next round whether it came first or second


ORDER = {('Champions Trophy 2013', 1): ['England', 'Sri Lanka'], ('NTB 2014', 1): ['Warwickshire', 'Yorkshire'], ('NTB 2017', 1): ['Derbyshire', 'Warwickshire', 'Leicestershire'],
         ('NTB 2018', 1): ['Durham', 'Worcestershire']}
BUMP = {'NTB 2017': {'Leicestershire': -2, 'Durham': -4}, 'NTB 2022': {'Leicestershire': -2}, 'BBL 2022': {'Sydney Sixers': 1.5, 'Sydney Thunder': -1}}      # points docked; and a table that came out slightly wrong here
# level on points and put in this order by a rule or a rain sum that isn't followed here


def rules(k):
    """Points for a win, and what else a table counts. wins: number of wins before net run rate."""
    c, y = k.rsplit(' ', 1)[0], int(k[-4:])
    if c == 'SAT':
        return dict(win=4, bonus='rate', wins=1)
    if c == 'BBL' and y in (2021, 2022):
        return dict(win=3, bonus='ten', wins=0)
    if k == 'World Cup 2003':
        return dict(win=4, wins=1)
    return dict(win=2, wins=int(c in ('World Cup', 'Champions Trophy', 'T20 World Cup', 'IPL', 'PSL')))


def parts(ms):
    """Which sides met each other, directly or through others."""
    up = {}
    def find(x):
        while up.setdefault(x, x) != x:
            x = up[x]
        return x
    for m in ms:
        up[find(m['teams'][0])] = find(m['teams'][1])
    return {t: find(t) for t in up}


def shape(k, ms):
    """One cup: {name, comp, teams, groups, second, fixtures: [...]} with each fixture's part in it."""
    ms = [m for m in ms if '3rd' not in (m['stage'] or '')]
    league = [m for m in ms if not (m['stage'] and KO.search(m['stage'])) or (m['stage'] or '').startswith('Super')]
    ko = [m for m in ms if m not in league]
    sec = SECOND.get(k)
    one, two = [], []
    for m in league:
        (two if sec and m['date'] >= sec and not (m['stage'] or '').startswith('First') else one).append(m)
    def grouped(v, tag):
        said = {t: str(m['group']) for m in v if m['group'] for t in m['teams']}
        if len(set(said.values())) > 1:
            of = said
            for m in v + v:                                              # Afghanistan's have no group on file: theirs is their opponents'
                for t, o in (m['teams'], m['teams'][::-1]):
                    if t not in of and o in of:
                        of[t] = of[o]
        else:
            p = parts(v)
            names = {r: tag + 'ABCDEFGH'[i] for i, r in enumerate(dict.fromkeys(p[m['teams'][0]] for m in v))}
            of = {t: names[r] for t, r in p.items()}
        out = defaultdict(list)
        for t, g in of.items():
            out[g].append(t)
        return {g: sorted(v) for g, v in sorted(out.items())}
    g1, g2 = grouped(one, ''), grouped(two, 's') if two else {}
    if k == 'World Cup 2003':
        g2 = {'s': sorted({t for m in two for t in m['teams']})}
    fx = []
    for v, stage in ((one, 1), (two, 2), (ko, 3)):
        for m in v:
            r = rates(m)
            fx.append(dict(id=m['id'], comp=m['c'], date=m['date'], num=m['num'], stage=stage, name=m['stage'], a=m['teams'][0], b=m['teams'][1], won=m['won'], tie=m['tie'], none=m['none'] or not (m['won'] or m['tie']),
                           venue=m['venue'], rates=r, ten=[[x[0], x[4]] for x in m['inn'][:2]], extra=m['extra'], fours=[[x[0], x[5]] for x in m['inn'][:2]]))
    fx.sort(key=lambda f: (f['stage'], f['date'], f['num'] or 99, f['id']))
    return dict(name=k, comp=ms[0]['c'], teams=sorted({t for m in ms for t in m['teams']}), one=g1, two=g2, seeded=k in SEEDED, rules=rules(k), fixtures=fx)


def table(cup, stage, upto=None):
    """The real tables: {group: sides, best first} and the points behind them."""
    R, P, W = cup['rules'], Counter(), Counter()
    N = defaultdict(lambda: [0., 0., 0., 0.])
    games, groups = Counter(), cup['one'] if stage == 1 else cup['two']
    for f in cup['fixtures']:
        if f['stage'] != stage:
            continue
        for t in (f['a'], f['b']):
            games[t] += 1
        for t, p in points(f, R).items():
            P[t] += p
        W[f['won']] += 1
        if f['rates']:
            t, *r = f['rates']
            o = f['b'] if t == f['a'] else f['a']
            for x, y in ((t, r), (o, [r[2], r[3], r[0], r[1]])):
                N[x] = [i + j for i, j in zip(N[x], y)]
    if cup['name'] == 'World Cup 2003' and stage == 2:
        carry03(cup, P)
    if cup['name'] == 'World Cup 2007' and stage == 2:
        for f in cup['fixtures']:
            if f['stage'] == 1 and {f['a'], f['b']} <= set(groups['sA']):
                P[f['won']] += 2
                games[f['a']] += 1
                games[f['b']] += 1
    full = {g: max(games[t] for t in v) for g, v in groups.items()}
    miss = {t: full[g] - games[t] for g, v in groups.items() for t in v}
    for t, n in miss.items():
        P[t] += n * (R.get('half') or R['win'] / 2)
    if stage == 1:
        for t, n in BUMP.get(cup['name'], {}).items():
            P[t] += n
    rate = {t: (n[0] / n[1] - n[2] / n[3]) if n[1] and n[3] else 0. for t, n in N.items()}
    said = ORDER.get((cup['name'], stage), [])
    key = lambda t: (-P[t], said.index(t) if t in said else 0, -W[t] * R['wins'], -rate.get(t, 0.), t)
    return {g: sorted(v, key=key) for g, v in groups.items()}, P, rate, miss


def carry03(cup, P):
    through = set(cup['two']['s'])
    for f in cup['fixtures']:
        if f['stage'] == 1 and {f['a'], f['b']} & through:
            n = 4 if {f['a'], f['b']} <= through else 1
            for t in {f['a'], f['b']} & through:
                P[t] += n if f['won'] == t else n / 2 if not f['won'] else 0


def points(f, R):
    half = R.get('half') or R['win'] / 2
    if not f['won']:
        return {f['a']: half, f['b']: half}
    out = {f['won']: R['win']}
    if R.get('bonus') == 'rate' and f['rates'] and not f['tie']:
        t, rf, of, ra, oa = f['rates']
        mine, other = (rf / of, ra / oa) if t == f['won'] else (ra / oa, rf / of)
        out[f['won']] += mine >= 1.25 * other
    if R.get('bonus') == 'ten' and len(f['ten']) == 2:
        (a, x), (b, y) = f['ten']
        for t, p in ((a, (x > y) + .5 * (x == y)), (b, (y > x) + .5 * (x == y))):
            out[t] = out.get(t, 0) + p
    return out


def bracket(cup):
    """Where each knock-out's two sides came from, read off what happened."""
    last = cup['two'] and 2 or 1
    T = table(cup, last)[0]
    at = {t: f'{g}{i + 1}' for g, v in T.items() for i, t in enumerate(v)}
    if cup['two']:
        T1 = table(cup, 1)[0]
        at1 = {t: f'{g}{i + 1}' for g, v in T1.items() for i, t in enumerate(v)}
        cup['into'] = {g: [[t, at1.get(t)] for t in v] for g, v in cup['two'].items()}
    ko, seen = [f for f in cup['fixtures'] if f['stage'] == 3], {}
    for n, f in enumerate(ko):
        f['from'] = [seen.get(t, at[t]) for t in (f['a'], f['b'])]
        if not f['won']:                                                  # washed out or tied: whoever is seen again went through
            later = [t for g in ko[n + 1:] for t in (g['a'], g['b'])]
            f['won'] = next(t for t in (f['a'], f['b']) if t in later)
        for t in (f['a'], f['b']):
            seen[t] = f"{'W' if t == f['won'] else 'L'}{n}"
    cup['champion'] = ko[-1]['won']
    return cup


def usual(cup):
    """Do the knock-outs pair the places they should? First against fourth and so on: a wrong table shows up here."""
    v = [frozenset(f['from']) for f in cup['fixtures'] if f['stage'] == 3]
    first = [x for x in v if not any(p[0] in 'WL' and p[1:].isdigit() for p in x)]
    n = lambda *p: {frozenset(x.split()) for x in p}
    if cup['two'] or len(cup['one']) > 1:
        G = list(cup['two'] or cup['one'])
        if len(G) == 1:
            return set(first) == n(f'{G[0]}1 {G[0]}4', f'{G[0]}2 {G[0]}3')
        if len(G) == 4:
            return all(p[-1] == '1' for x in first for p in x)
        a, b = G
        return set(first) in (n(f'{a}1 {b}2', f'{b}1 {a}2'), n(*(f'{a}{i} {b}{5 - i}' for i in (1, 2, 3, 4))))
    return set(first) in (n('A1 A4', 'A2 A3'), n('A1 A2', 'A3 A4'), n('A1 A2', 'A4 A5'), n('A3 A4'))


def main():
    out = {}
    for k, ms in cups().items():
        if k in SKIP or not any((m['stage'] or '') == 'Final' for m in ms):
            print('left out', k, len(ms))
            continue
        try:
            c = bracket(shape(k, ms))
        except Exception as e:
            print('FAILED', k, type(e).__name__, e)
            continue
        out[k] = c
        miss = {t: n for s in (1, 2) if c['one' if s == 1 else 'two'] for t, n in table(c, s)[3].items() if n}
        good = usual(c)
        c['right'] = good
        print('' if good else 'WRONG ' + str([(t, table(c, 2 if c['two'] else 1)[1][t], round(table(c, 2 if c['two'] else 1)[2].get(t, 0), 3)) for v in table(c, 2 if c['two'] else 1)[0].values() for t in v[:6]]), k, len(c['teams']), {g: len(v) for g, v in c['one'].items()}, {g: [x[1] for x in v] for g, v in c.get('into', {}).items()}, '|', ' '.join(f"{(f['name'] or '?')[:6]}:{f['from'][0]}v{f['from'][1]}" for f in c['fixtures'] if f['stage'] == 3), '|', c['champion'], miss)
    (OUT / 'cups.json').write_text(json.dumps(out), encoding='utf-8')


if __name__ == '__main__':
    main()
