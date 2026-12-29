"""The Fortress: every side's record at every ground, and its longest runs of wins and without defeat. Weekly, after sides_data.py and sides.py's scratch.

    python scripts/heavy.py --need 2 scripts/fortress.py            # -> data/fortress/{TEST,ODI,T20I,LEAGUES}.json and page.json
    python scripts/heavy.py --need 2 scripts/fortress_check.py      # the counts again, by a program written apart

THE RULES, written before anything was counted.
1. Matches: every official men's Test and ODI (the list The Belt keeps, none missing), T20Is on file, and ten T20 leagues.
   The Syed Mushtaq Ali Trophy is out, and the Bangladesh league before 2015: whole seasons and half seasons of them are on no file of ours. World XIs and the like are left out.
   In T20Is only the twelve full members' runs are shown: hundreds of matches between smaller sides are on no file of ours, so theirs can't be trusted.
2. A run of wins ends with a defeat, a draw or a tie. A run without defeat ends only with a defeat. A tie stays a tie whatever broke it. A match with no result
   neither adds to a run nor ends one. An abandoned Test counts as drawn, as in the record books.
3. Matches count in the order they ended, then by official number.
4. Home is a side's own country, away is the opponent's, and anywhere else is neutral: Pakistan's years in the Emirates are neutral. A league side has no home on file, so
   leagues have runs overall and at one ground only.
5. Odds: Greatest Sides' chance for each match, from what was known before it. ODIs (from 1980) and leagues (from 2011) passed their test there; Tests and T20Is failed, so they
   have counts and nothing else (without the Syed Mushtaq Ali Trophy the league odds are level with a plain Elo, no better). A run's chance is its matches' chances multiplied together, over the matches that had a winner.
"""
import json
from collections import defaultdict
from pathlib import Path
import re
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import belt  # noqa: E402
import grounds_data  # noqa: E402
import sides  # noqa: E402
from every_ball import FILES, FULL_MEMBERS, GROUPS, root  # noqa: E402
from globe import SIDE  # noqa: E402
from put_right import put_right  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT, SCRATCH = ROOT / 'data' / 'fortress', ROOT / '.refresh' / 'fortress'
LEAGUES = [c for c in GROUPS['T20'][1:] if c != 'SMA']
SINCE = {'BPL': '2015'}
SAME = {**sides.SAME, 'Birmingham Bears': 'Warwickshire', 'Sharjah Warriors': 'Sharjah Warriorz'}      # one side, two names
# names the ground lists don't have, looked up one by one
ALSO = {"Lord's": 'lords', 'Docklands Stadium': 'docklands', 'WestpacTrust Stadium': 'wellington-stadium', 'Boland Bank Park': 'paarl', 'De Beers Diamond Oval': 'kimberley', 'SuperSport Centurion': 'centurion',
        'The Cooper Associates County Ground': 'taunton', 'The Royal & Sun Alliance County Ground': 'bristol', 'Phoenix County Ground': 'bristol', 'ICC Global Cricket Academy': 'ICC Academy'}
MANY = {'County Ground', 'The County Ground', 'Nehru Stadium', 'Gymkhana'}           # several grounds have these names: without a town, the country is all we know
LAND = {'Coolidge': 'West Indies', 'Sano': 'Japan', 'Singapore': 'Singapore', 'Accra': 'Ghana'}
LONG = {'UAE': 'United Arab Emirates', 'USA': 'United States of America'}
SHOW, LEAST, TOP = 25, {'TEST': 12, 'ODI': 15, 'T20I': 12, 'LEAGUES': 15}, 40          # LEAST: matches at a ground before it can be called hard


class Grounds:
    def __init__(self):
        self.look, self.about = grounds_data.names()
        self.seen = defaultdict(set)

    def __call__(self, venue, city='', land='', comp=''):
        """(id or None, the side whose country it is)"""
        v, city = str(venue).split(',')[0].strip(), city if isinstance(city, str) else ''
        i = self.look.get((v, city)) or ALSO.get(v) or (None if v in MANY else self.look.get((v, '')))
        if not i and (v not in MANY or city):
            i = f'{v} ({city})' if v in MANY else v
        if i not in self.about and i:
            c = LAND.get(city) or grounds_data.TOWN_COUNTRY.get(city) or grounds_data.CITY_COUNTRY.get(city) or grounds_data.CITY_COUNTRY.get(v) or grounds_data.LEAGUE_COUNTRY.get(comp, '')
            self.about[i] = (v, city, c or land)
        elif i and city and not self.about[i][1]:
            self.about[i] = (v, city, self.about[i][2])
        if i:
            self.seen[i].add((v, city))
        c = land or (self.about[i][2] if i else '')
        c = LONG.get(c, c)
        return i, {'Wales': 'England', 'Northern Ireland': 'Ireland'}.get(c, 'West Indies' if SIDE.get(c) == 'West Indies' else c)


def where(fmt, G):
    """{match id: (ground, host side)} from the scorecards and Cricsheet; the town comes from Cricsheet where both have the match."""
    out, card = {}, belt.FILES[fmt][1]
    for f in (belt.BASE / 'supplemental' / belt.FILES[fmt][0], root() / belt.FILES[fmt][0]):
        if f.exists():
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if n.endswith('.json'):
                        i = json.loads(z.read(n))['info']
                        if i['gender'] == 'male':
                            out[n[:-5]] = G(i.get('venue', ''), i.get('city'))
    if card:
        d = pd.read_csv(zipfile.ZipFile(belt.BASE / f'kaggle_{card}s.zip').open(f'{card}_Matches_Data.csv'), low_memory=False)
        for r in d.itertuples(index=False):
            r = dict(zip(d.columns, r))
            i, v, land = str(r['Match ID']), r['Match Venue (Stadium)'], r['Match Venue (Country)']
            if not isinstance(v, str):
                continue
            g, host = G(v, r.get('Match Venue (City)'), land)
            had = out.get(i, (None, ''))
            out[i] = (had[0] or g, host or had[1])
    return out


def internationals(fmt, G):
    M, missing = belt.matches(fmt)
    at, rows, by_hand = where(fmt, G), [], json.loads((OUT / 'places.json').read_text(encoding='utf-8'))[fmt]
    for m in M:
        if belt.MIXED.search(' '.join(m['sides'])):
            continue
        g, host = at.get(m['id'], (None, ''))
        hand = by_hand.get(str(m['no']), ['', '']) if m.get('added') else ['', '']
        if hand[0]:
            G.about[hand[0]]                                                     # a ground nobody has heard of stops here
        g, host = g or hand[0] or None, host or hand[1]
        if host == 'Bangladesh' and m['end'] < '1971':
            host = 'Pakistan'                                                    # Dhaka was in Pakistan
        a, b = m['sides']
        res = 'W' if m['won'] else 'T' if m['through'] or hand[2:] else ''
        rows.append(dict(id=m['id'], day=m['end'], start=m['start'], a=a, b=b, won=m['won'], res=res, by=m['by'], g=g, host=host, comp=fmt))
    said = results(fmt)
    for r in rows:
        if not r['res']:
            r['res'] = said.get(r['id']) or ('D' if fmt == 'TEST' else 'N')
    # a match known only by its result: the country is the one these two sides were playing each other in that month
    for i, r in enumerate(rows):
        if not r['host']:
            near = {q['host'] for q in rows[max(0, i - 80):i + 80] if q['host'] and {q['a'], q['b']} == {r['a'], r['b']} and abs((pd.Timestamp(q['day']) - pd.Timestamp(r['day'])).days) <= 35}
            if len(near) == 1:
                r['host'] = near.pop()
    return rows, len(missing)


def results(fmt):
    """{id: 'T', 'D' or 'N'} for matches nobody won."""
    out, card = {}, belt.FILES[fmt][1]
    for f in (belt.BASE / 'supplemental' / belt.FILES[fmt][0], root() / belt.FILES[fmt][0]):
        if f.exists():
            with zipfile.ZipFile(f) as z:
                for n in z.namelist():
                    if n.endswith('.json'):
                        o = put_right(n, json.loads(z.read(n)))['info']['outcome']
                        if 'winner' not in o:
                            out[n[:-5]] = {'tie': 'T', 'draw': 'D'}.get(o.get('result'), 'N')
    if card:
        d = pd.read_csv(zipfile.ZipFile(belt.BASE / f'kaggle_{card}s.zip').open(f'{card}_Matches_Data.csv'), low_memory=False)
        for i, t in zip(d['Match ID'].astype(str), d['Match Result Text'].fillna('').str.lower()):
            if t and 'won by' not in t and 'awarded' not in t:
                out[i] = 'T' if 'tie' in t else 'D' if fmt == 'TEST' else 'N'
    return out


def leagues(G):
    rows = []
    for comp in LEAGUES:
        with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
            for n in z.namelist():
                if not n.endswith('.json'):
                    continue
                i = put_right(n, json.loads(z.read(n)))['info']
                if i['gender'] != 'male' or len(i['teams']) != 2 or str(i['dates'][0]) < SINCE.get(comp, ''):
                    continue
                o, (a, b) = i['outcome'], [SAME.get(t, t) for t in i['teams']]
                won = SAME.get(o.get('winner'), o.get('winner'))
                rows.append(dict(id=n[:-5], day=str(i['dates'][-1]), start=str(i['dates'][0]), a=a, b=b, won=won, res='W' if won else 'T' if o.get('result') == 'tie' else 'N', by=belt.by_words(o),
                                 g=G(i.get('venue', ''), i.get('city'), comp=comp)[0], host='', comp=comp))
    return sorted(rows, key=lambda r: (r['day'], r['id']))


def chances(name):
    """{match id: (first side, its chance)} as Greatest Sides had it before the match, and every match with odds in order."""
    H, P = sides.track(name)[:2]
    ok = np.flatnonzero(np.isfinite(P[:, 0]))
    team = [SAME.get(t.split('|')[1], t.split('|')[1]) for t in H.teams]
    return {H.m.mk[i].split(':')[1]: (team[H.a[i]], float(P[i, 0])) for i in ok}


def runs(seq, side, odds, kind):
    """Every run in one side's matches, in order. seq: matches as rows. A run: its matches, and the one that ended it (None: still going)."""
    out, now = [], []
    for r in seq:
        res = 'N' if r['res'] == 'N' else r['res'] if r['res'] != 'W' else 'W' if r['won'] == side else 'L'
        if res == 'L' or kind == 'won' and res in 'DT':
            if now:
                out.append((now, r, None if kind == 'lost' else res))
            now = []
        elif res != 'N' or now:
            now = now + [(r, res)]
    if now:
        out.append((now, None, None))
    for now, end, how in out:
        while now and now[-1][1] == 'N':
            now.pop()
        n = {k: sum(x == k for _, x in now) for k in 'WDTN'}
        p = 1.
        for r, res in now:
            if res == 'W':
                o = odds.get(r['id'])
                p = None if o is None or p is None else p * (o[1] if o[0] == side else 1 - o[1])
        yield dict(side=side, n=n['W'] + n['D'] + n['T'], w=n['W'], d=n['D'], t=n['T'], nr=n['N'], a=now[0][0]['day'], b=now[-1][0]['day'], end=end, how=how, p=p if odds and n['W'] else None)


def main():
    OUT.mkdir(exist_ok=True)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    G, page, dump = Grounds(), dict(formats={}), {}
    for fmt in ('TEST', 'ODI', 'T20I', 'LEAGUES'):
        rows, missing = (leagues(G), 0) if fmt == 'LEAGUES' else internationals(fmt, G)
        odds = chances(fmt) if fmt in ('ODI', 'LEAGUES') else {}
        page['formats'][fmt] = build(fmt, rows, odds, missing, G)
        dump[fmt] = dict(rows=[[r['id'], r['g'], r['host']] for r in rows], odds=odds)
    page['last'] = max(f['last'] for f in page['formats'].values())
    (OUT / 'page.json').write_text(json.dumps(page, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    dump['names'] = {k: sorted(map(list, v)) for k, v in G.seen.items()}
    (SCRATCH / 'matches.json').write_text(json.dumps(dump, ensure_ascii=False), encoding='utf-8')


def build(fmt, rows, odds, missing, G):
    league, last = fmt == 'LEAGUES', max(r['day'] for r in rows)
    shown = lambda t: fmt != 'T20I' or t in FULL_MEMBERS
    key = (lambda r, t: f"{r['comp']}|{t}") if league else (lambda r, t: t)
    mine = defaultdict(lambda: defaultdict(list))
    for r in rows:
        for t, u in ((r['a'], r['b']), (r['b'], r['a'])):
            if not shown(t):
                continue
            k = key(r, t)
            mine[k]['all'].append(r)
            if not league and r['host']:
                mine[k]['home' if r['host'] == t else 'away' if r['host'] == u else 'neutral'].append(r)
            if r['g']:
                mine[k]['@' + r['g']].append(r)
    teams, grounds = sorted(mine), sorted({k[1:] for v in mine.values() for k in v if k[0] == '@'}, key=str)
    T, A = {t: i for i, t in enumerate(teams)}, {g: i for i, g in enumerate(grounds)}
    who = {}                                                                                  # sides met that aren't shown (T20I)
    for r in rows:
        for t in (r['a'], r['b']):
            if key(r, t) not in T:
                who.setdefault(key(r, t), len(teams) + len(who))
    T.update(who)
    every, now = [], []
    late = str(pd.Timestamp(last) - pd.DateOffset(years=2))[:10]
    for t in teams:
        name = t.split('|')[-1]
        going = mine[t]['all'][-1]['day'] >= late                                             # a side that has played in the last two years can have a run alive
        for scope, seq in mine[t].items():
            if scope == 'neutral':
                continue
            for kind in ('won', 'unbeaten'):
                for x in runs(seq, name, odds, kind):
                    e = x['end']
                    row = [T[t], A[scope[1:]] if scope[0] == '@' else scope, kind == 'unbeaten', x['n'], x['w'], x['d'], x['t'], x['nr'], x['a'], x['b'],
                           None if e is None else [T[key(e, e['b'] if e['a'] == name else e['a'])], e['day'], A.get(e['g'], -1) if e['g'] else -1, x['how'], e['by']],
                           None if x['p'] is None else float(f"{x['p']:.3g}"), bool(e is None and going)]
                    every.append(row)
    # what is published: the longest of each kind, each side's own longest, and what is alive
    group = lambda r: ('@' if isinstance(r[1], int) else r[1], r[2])
    keep, best = [], {}
    # an unbeaten run with nothing but wins is the winning run again, so it is kept for unbeaten lists too: the page says which it is
    every.sort(key=lambda r: (-r[3], r[8], r[0]))
    count = defaultdict(int)
    for r in every:
        g = group(r)
        mark = (r[0], g)
        if r[3] >= 2 and (count[g] < TOP or r[3] == count[g, 'last']) and count[g] < 2 * TOP or mark not in best and r[3] >= 2 or r[12] and r[3] >= (5 if g[0] == '@' else 3):
            keep.append(r)
        if count[g] < TOP:
            count[g, 'last'] = r[3]
        count[g] += 1
        best.setdefault(mark, r)
    if odds:                                                                                  # and the least likely, which needn't be among the longest
        for g in {group(r) for r in every}:
            ok = sorted((r for r in every if group(r) == g and r[11]), key=lambda r: r[11])[:SHOW]
            keep += [r for r in ok if r not in keep]
    record = []
    for t in teams:
        for scope, seq in mine[t].items():
            if scope[0] == '@':
                n = tally(seq, t.split('|')[-1])
                record.append([T[t], A[scope[1:]], *n, int(seq[0]['day'][:4]), int(seq[-1]['day'][:4])])
    split = {t: {s: tally(mine[t][s], t.split('|')[-1]) for s in ('all', 'home', 'away', 'neutral') if mine[t].get(s)} for t in teams}
    out = dict(last=last, matches=len(rows), missing=missing, teams=list(T), shown=len(teams), grounds=[G.about[g][:2] for g in grounds], ids=grounds, split=[split[t] for t in teams], runs=keep, record=record,
               hard=hard(fmt, rows, odds, A, T, key), unknown=sum(not r['g'] for r in rows))
    (OUT / f'{fmt}.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')).replace(',"', ',\n"') + '\n', encoding='utf-8', newline='\n')
    P = dict(last=last, first=rows[0]['start'], matches=len(rows), missing=missing, sides=len(teams), grounds=len(grounds), unknown=out['unknown'], least=LEAST[fmt], nohost=sum(not r['host'] and (shown(r['a']) or shown(r['b'])) for r in rows) if not league else 0)
    if odds:
        P['odds'] = proof(rows, odds, key)
    print(fmt, P, len(keep), 'runs', len(record), 'records', (OUT / f'{fmt}.json').stat().st_size // 1024, 'KB')
    for g in (('all', False), ('all', True), ('home', True), ('away', True), ('@', True), ('@', False)):
        top = [r for r in keep if group(r) == g][:4]
        print('  ', g, [(teams[r[0]], r[3], r[1] if g[0] != '@' else grounds[r[1]], r[8], r[9], r[10] and (list(T)[r[10][0]], r[10][1]), r[11]) for r in top])
    return P


def tally(seq, side):
    """played, won, lost, drawn, tied, no result"""
    n = [len(seq), 0, 0, 0, 0, 0]
    for r in seq:
        n[{'W': 1 if r['won'] == side else 2, 'D': 3, 'T': 4, 'N': 5}[r['res']]] += 1
    return n


def hard(fmt, rows, odds, A, T, key):
    """Each ground's own side against visitors there: how often the visitors won, and in ODIs and leagues how often the odds said they would."""
    here = defaultdict(list)
    for r in rows:
        if r['g'] and r['res'] != 'N':
            here[r['comp'] if fmt == 'LEAGUES' else '', r['g']].append(r)
    out = []
    for (_, g), seq in here.items():
        if fmt == 'LEAGUES':                                                                  # the side that has played there most, if it was in at least three matches of four
            n = defaultdict(int)
            for r in seq:
                n[r['a']] += 1
                n[r['b']] += 1
            home = max(n, key=n.get)
            seq = [r for r in seq if home in (r['a'], r['b'])] if n[home] >= .75 * len(seq) else []
        else:
            hosts = {r['host'] for r in seq if r['host'] in (r['a'], r['b'])}
            home = max(hosts, key=lambda h: sum(r['host'] == h for r in seq)) if hosts else ''
            seq = [r for r in seq if r['host'] == home and home in (r['a'], r['b'])]
        if len(seq) < LEAST[fmt] or g not in A or not key(seq[0], home) in T:
            continue
        won, lost = (sum(r['res'] == 'W' and (r['won'] == home) == h for r in seq) for h in (False, True))
        priced = [r for r in seq if r['id'] in odds and r['res'] == 'W']
        away = lambda r: 1 - odds[r['id']][1] if odds[r['id']][0] == home else odds[r['id']][1]
        out.append([A[g], T[key(seq[0], home)], len(seq), won, lost, len(seq) - won - lost, int(seq[0]['day'][:4]), int(seq[-1]['day'][:4]),
                    *([len(priced), sum(r['won'] != home for r in priced), round(sum(map(away, priced)), 1)] if len(priced) >= LEAST[fmt] else [])])
    return sorted(out, key=lambda x: (x[3] / x[2], -x[2]))


def proof(rows, odds, key, times=2000):
    """Do the odds hold in the middle of a run? And how long would the longest run be if every match were played again by them?"""
    now, seen, order = defaultdict(int), {5: [0, 0., 0], 8: [0, 0., 0]}, []
    for r in rows:
        if r['res'] == 'N':
            continue
        o = odds.get(r['id'])
        for t in (r['a'], r['b']):
            k = key(r, t)
            if o and r['res'] == 'W':
                p = o[1] if o[0] == t else 1 - o[1]
                for n, s in seen.items():
                    if now[k] >= n:
                        s[0] += 1; s[1] += p; s[2] += r['won'] == t
            now[k] = now[k] + 1 if r['res'] == 'W' and r['won'] == t else 0
        if o:
            order.append((key(r, r['a']), key(r, r['b']), o[1] if o[0] == r['a'] else 1 - o[1], r['res'] == 'W', r['won'] == r['a']))
    ids = {t: i for i, t in enumerate(dict.fromkeys(x for r in order for x in r[:2]))}
    rng, run, top = np.random.default_rng(1), np.zeros((len(ids), times), int), np.zeros(times, int)
    real, most = np.zeros(len(ids), int), 0
    for a, b, p, had, first in order:
        a, b = ids[a], ids[b]
        if not had:
            run[[a, b]] = 0
            real[[a, b]] = 0
            continue
        w = rng.random(times) < p
        run[a] = np.where(w, run[a] + 1, 0)
        run[b] = np.where(w, 0, run[b] + 1)
        top = np.maximum(top, np.maximum(run[a], run[b]))
        real[a], real[b] = (real[a] + 1, 0) if first else (0, real[b] + 1)
        most = max(most, real[a], real[b])
    return dict(n=len(order), after={str(k): [n, round(100 * s / max(n, 1), 1), round(100 * w / max(n, 1), 1)] for k, (n, s, w) in seen.items()}, longest=int(most), again=[int(np.percentile(top, q)) for q in (5, 50, 95)],
                reach=round(100 * float(np.mean(top >= most)), 1), first=min(r['day'] for r in rows if r['id'] in odds)[:4])


if __name__ == '__main__':
    main()
