"""The Ledger: every dated forecast the site has frozen, in one place, and its marks.

    python scripts/heavy.py scripts/ledger.py weekly              # what the refresh runs: freeze the next quarter if it's time, then mark
    python scripts/heavy.py scripts/ledger.py freeze 2027Q2       # by hand
    python scripts/ledger.py mark
    python scripts/ledger.py picture                              # the home page's picture, once
    python scripts/ledger.py long                                 # once, on 28 December 2026: copied in what was already frozen

data/ledger/frozen/<id>.json  one frozen forecast each, with its words, its date and the rule for marking it. Written once. Never edited, never deleted.
data/ledger/locks.json        the fingerprint of each, in order. Only ever added to. test_ledger.py fails if a file no longer fits its lock, and holds
                              the first ones itself, so nobody can change both and get away with it.
data/ledger/marked/<id>.json  each forecast that has settled: what we said, what the simple guess said, what happened. Worked out afresh every week
                              from the frozen file and the scorecards, so a scorecard Cricsheet corrects is marked again.
data/ledger/ledger.json       the totals the page shows.

A quarter is frozen by the last refresh before it starts (its last seven days). If that is missed, the matches are frozen late and cover only days
after the freezing; the men's quarter is lost. Marks for a quarter's men wait 14 days after its end for late scorecards.
"""
from collections import Counter
import datetime
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ledger_model as M  # noqa: E402
import packed  # noqa: E402

ROOT = HERE.parent
OUT, SIDES = ROOT / 'data' / 'ledger', ROOT / '.refresh' / 'sides'
FROZEN, MARKED = OUT / 'frozen', OUT / 'marked'
WAIT = 14                                                                             # days after a quarter or a year for late scorecards
GROUPS = {'TEST': 'Tests', 'T20I': 'T20 internationals', 'LEAGUES': 'T20 leagues'}    # ODIs missed the rule in ledger_model.py
FULL = {'Australia', 'England', 'India', 'Pakistan', 'New Zealand', 'South Africa', 'West Indies', 'Sri Lanka', 'Zimbabwe', 'Bangladesh', 'Afghanistan', 'Ireland'}
day = datetime.date.fromisoformat


def read(path):
    return packed.loads(Path(path).read_text(encoding='utf-8'))


def save(path, d, indent=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(d, ensure_ascii=False, allow_nan=False, indent=indent, separators=None if indent else (',', ':')) + '\n', encoding='utf-8', newline='\n')


def print_of(path):
    return hashlib.sha256(Path(path).read_bytes().replace(b'\r\n', b'\n')).hexdigest()


def lock(d):
    """Write a forecast down for good."""
    path = FROZEN / f'{d["id"]}.json'
    if path.exists():
        raise SystemExit(f'{path.name} is already frozen. It is never written again.')
    save(path, d)
    locks = read(OUT / 'locks.json') if (OUT / 'locks.json').exists() else []
    save(OUT / 'locks.json', [*locks, dict(id=d['id'], made=d['made'], sha256=print_of(path))], 1)
    print('Frozen', path.name, path.stat().st_size // 1024, 'KB')


def frozen():
    """Every frozen forecast, in the order they were locked."""
    return [read(FROZEN / f'{k["id"]}.json') for k in (read(OUT / 'locks.json') if (OUT / 'locks.json').exists() else [])]


# ---------------------------------------------------------------- freezing a quarter
def freeze(q, today):
    start, end = day(M.starts(q)), day(M.starts(M.after(q))) - datetime.timedelta(1)
    late = today >= start
    first = max(start, today + datetime.timedelta(1))
    span = dict(quarter=q, first=str(first), last=str(end))
    groups, upto = {}, ''
    for name in GROUPS:
        X, (H, states, D, cut) = M.replay(name, q)
        last = max(states)                                                            # everything on file; replay() reads each quarter from its first day
        F = M.fixed(name, H, states[last], D and D[last])
        old = str(today - datetime.timedelta(730))
        F['sides'] = {k: v for k, v in F['sides'].items() if v['last'] >= old}
        c, g = M.scales(name, X, q)
        groups[name] = dict(F, scale=[round(float(v), 4) for v in c], guess=[round(float(v), 4) for v in g])
        upto = max(upto, str(H.m.date.max())[:10])
    lock(dict(id=f'{q}-matches', kind='matches', title='Every match of the quarter', made=str(today), upto=upto, **span, by='refresh',
              says='The chance each side wins, for any two sides that meet in Tests, T20 internationals or 11 T20 leagues. It was fixed before the quarter began, without knowing who would play whom.',
              rule='Every match on file that starts from {} to {} is marked by its result, if both sides were known on the day we froze this. No results and ties are left out, a tie settled by a Super Over too. A Test has three outcomes. A match counts for the quarter it starts in.'.format(first, end),
              note='ODIs aren’t here: their odds missed the rule we set. Tests and T20 internationals are on trial, because their ratings failed an earlier test. When a full member met an associate in 2023 to 2026 '
                   'the T20 odds were too timid: we would have said 77% and it won 85%. A side with too few matches behind it, such as a new franchise, isn’t covered.',
              guess='Past results alone (Elo) for T20s, who is at home for Tests.', groups=groups))
    if late:
        return
    T, names = M.tallies()
    men = {}
    for what in ('runs', 'wkts'):
        i, X = M.men_at(T, what, q)
        mu, Z = M.say_men(M.learn_men(T, what, M.after(M.quarter(upto), 0)), X)
        ids = T[what].index[i]
        rows = [[p, names[p], *(int(v) for v in z.round()), round(float(x[1:5].sum()) / 4, 1)] for p, z, x in zip(ids, Z, X)]
        men[what] = [r for _, r in sorted(zip(-mu, rows), key=lambda v: (v[0], v[1][0]))]
    lock(dict(id=f'{q}-men', kind='men', title='Runs and wickets in the quarter', made=str(today), upto=upto, **span, by='refresh',
              says='How many runs and wickets each active man makes in the quarter, over Tests, ODIs, T20 internationals between full members and 11 T20 leagues, with a range that should hold 8 times in 10.',
              rule=f'Marked once, on the first refresh {WAIT} or more days after {end}, on every match on file that starts from {start} to {end}. A man who doesn’t play has 0. Wickets are those credited to the bowler.',
              guess='A quarter of what he made in the last year.', columns=['id', 'name', 'low', 'middle', 'high', 'guess'], men=men))


def due(today):
    """The quarter to freeze now, if any."""
    have = {k['id'] for k in (read(OUT / 'locks.json') if (OUT / 'locks.json').exists() else [])}
    now = M.quarter(str(today))
    if f'{now}-matches' not in have:
        return now
    nxt = M.after(now)
    return nxt if (day(M.starts(nxt)) - today).days <= 7 and f'{nxt}-matches' not in have else None


# ---------------------------------------------------------------- marking
def cards():
    """Matches of the three groups, as sides_data.py leaves them."""
    out = {}
    for name, f in (('TEST', 'TEST'), ('T20', 'T20')):
        m = pd.read_parquet(SIDES / f'{f}_match.parquet', columns=['mk', 'date', 'venue', 'country', 't0', 't1', 'res', 'comp'])
        m['date'] = m.date.astype(str).str[:10]
        out[name] = m
    t = out.pop('T20')
    return {'TEST': out['TEST'], 'T20I': t[t.comp == 'T20I'], 'LEAGUES': t[t.comp != 'T20I']}


def row(what, when, said, guess, **more):
    """One settled yes-or-no forecast: the chance we gave what happened, and the chance the guess gave it."""
    return dict(what=what, when=when, said=round(float(said), 4), guess=round(float(guess), 4), **more)


def mark_matches(F, today, data):
    from sides import SAME
    rows, unknown, void = [], 0, 0
    for name, G in F['groups'].items():
        m = data()[name]
        for r in m[(m.date >= F['first']) & (m.date <= F['last'])].itertuples():
            key = (lambda t: f'{r.comp}|{SAME.get(t, t)}') if name == 'LEAGUES' else (lambda t: SAME.get(t, t))
            z = M.leads(name, G, key(r.t0), key(r.t1), r.country, r.venue.split(',')[0], r.comp)
            if z is None:
                unknown += 1
            elif r.res != r.res or (r.res == .5 and name != 'TEST'):
                void += 1
            else:
                p, g = M.chance(G['scale'], z[0], z[2]), M.chance(G['guess'], z[1], z[2])
                k = {1.: 0, .5: 1, 0.: 2}[r.res]
                rows.append(row(f'{r.t0} v {r.t1}', r.date, p[k], g[k], group=name, comp=r.comp, at=r.venue.split(',')[0], result=[f'{r.t0} won', 'Drawn', f'{r.t1} won'][k],
                                chances=[[round(float(v), 4), int(j == k)] for j, v in enumerate(p) if j != 1 or name == 'TEST']))
    return dict(yes_no=rows, unknown=unknown, void=void)


def mark_men(F, today, data=None):
    if (today - day(F['last'])).days < WAIT:
        return {}
    T, _ = M.tallies()
    rows = []
    for what, men in F['men'].items():
        t = T[what][F['quarter']] if F['quarter'] in T[what] else {}
        rows += [dict(what=n, of=what, when=F['last'], low=lo, middle=mid, high=hi, guess=g, real=int(t.get(p, 0))) for p, n, lo, mid, hi, g in men]
    return dict(ranges=rows)


def world_cup(events, F, names=None):
    """events: the matches of the tournament, each {date, teams, stage, winner}."""
    last4 = {t for e in events if e['stage'] == 'Semi Final' for t in e['teams']}
    final = [e for e in events if e['stage'] == 'Final' and e['winner']]
    rows = []
    for k, yes, share in (('reach the semi-finals', last4 if len(last4) == 4 else None, 4 / 12), ('win the World Cup', {final[0]['winner']} if final else None, 1 / 12)):
        for side, (semi, title, g) in F['sides'].items() if yes else ():
            p, q = (semi if share > .2 else title), share * g
            rows.append(row(f'{side} to {k}', max(e['date'] for e in events), p if side in yes else 1 - p, q if side in yes else 1 - q, result='Yes' if side in yes else 'No', chances=[[p, int(side in yes)]]))
    return rows


def mark_world_cup(F, today, data=None):
    if str(today) < F['first']:
        return {}
    from every_ball import root
    events = []
    with ZipFile(root() / 'odis_json.zip') as z:
        for f in z.namelist():
            if f.endswith('.json'):
                i = json.loads(z.read(f))['info']
                if i['dates'][0] >= F['first'] and i['dates'][0] <= F['last'] and 'Cricket World Cup' in (i.get('event') or {}).get('name', '') and i.get('gender') == 'male':
                    o = i.get('outcome', {})
                    events.append(dict(date=i['dates'][0], teams=i['teams'], stage=str(i['event'].get('stage', '')), winner=o.get('winner') or o.get('eliminator')))
    return dict(yes_no=world_cup(events, F))


def championship(F, final):
    """final: {date, teams, winner} of the World Test Championship's final, or None if it isn't on file yet."""
    rows = []
    for k, yes in (('reach the Test Championship final', set(final['teams'])), ('win the Test Championship', {final['winner']})) if final else ():
        for side, v in F['sides'].items():
            p, q = v[0::2] if k.startswith('reach') else v[1::2]
            rows.append(row(f'{side} to {k}', final['date'], p if side in yes else 1 - p, q if side in yes else 1 - q, result='Yes' if side in yes else 'No', chances=[[p, int(side in yes)]]))
    return rows


def mark_championship(F, today, data=None):
    if str(today) < F['first']:
        return {}
    from every_ball import root
    final = None
    with ZipFile(root() / 'tests_json.zip') as z:
        for f in z.namelist():
            if f.endswith('.json'):
                i = json.loads(z.read(f))['info']
                e = i.get('event') or {}
                if F['first'] <= i['dates'][0] <= F['last'] and e.get('name') == 'ICC World Test Championship' and e.get('stage') == 'Final' and i.get('gender') == 'male':
                    final = dict(date=i['dates'][0], teams=i['teams'], winner=i.get('outcome', {}).get('winner'))
    return dict(yes_no=championship(F, final))


def mark_scout(F, today, data=None):
    """Internationals for a full member since the list was made; T20Is between full members only."""
    n = Counter()
    for f in ('TEST', 'ODI', 'T20'):
        m = pd.read_parquet(SIDES / f'{f}_match.parquet', columns=['mk', 'date', 't0', 't1', 'comp'])
        m = m[(m.date.astype(str).str[:10] > F['upto']) & (m.date.astype(str).str[:10] <= F['last']) & m.comp.isin(['TEST', 'ODI', 'T20I'])]
        if f == 'T20':
            m = m[m.t0.isin(FULL) & m.t1.isin(FULL)]
        x = pd.read_parquet(SIDES / f'{f}_xi.parquet', columns=['mk', 'side', 'pid']).merge(m, on='mk')
        n.update(x.pid[np.where(x.side == 0, x.t0, x.t1) != ''][pd.Series(np.where(x.side == 0, x.t0, x.t1), x.index).isin(FULL)])
    over, rows = (today - day(F['last'])).days >= WAIT, []
    for p, name, side, chance in F['men']:
        if n[p] >= 30 or over:
            yes, q = n[p] >= 30, F['base']
            rows.append(row(f'{name} ({side}) to last', F['last'] if over else str(today), chance if yes else 1 - chance, q if yes else 1 - q, result=f'{n[p]} internationals', chances=[[chance, int(yes)]]))
    return dict(yes_no=rows, so_far={p: n[p] for p, *_ in F['men'] if n[p]})


def career_runs(fmt, last):
    """Career runs to the end of a year, by ID in Tests and ODIs and by short name in T20Is, from the scorecards on the site."""
    if fmt == 't20i':
        d = read(ROOT / 'data/white-ball/wb_ml_T20I.json')
        year, ids, col = [r[d['match_cols'].index('year')] for r in d['matches']], d['players'], d['bat_cols'].index('runs')
    else:
        d = read(ROOT / ('data/tests/hist_tests_box.json' if fmt == 'test' else 'data/white-ball/hist_odi_box.json'))
        year, ids, col = [r[1] for r in d['matches']], d['player_ids'], d['bat_cols'].index('runs')
    n = Counter()
    for r in d['bat']:
        if int(year[r[1]]) <= last:
            n[ids[r[0]]] += r[col]
    return n


def mark_careers(F, today, data=None):
    rows, gone, ends = [], 0, [y for y in range(2027, 2047) if (today - datetime.date(y, 12, 31)).days >= WAIT]
    for y in ends:
        for fmt, men in F['men'].items():
            n = career_runs(fmt, y)
            for p, name, side, had, a_year, path in men:
                if p not in n:                                                       # his ID has changed since: not marked, and counted out loud
                    gone += 1
                    continue
                lo, mid, hi = path[min(y - 2027, len(path) - 1)]
                rows.append(dict(what=name, of=fmt, when=f'{y}-12-31', low=lo, middle=mid, high=hi, guess=had + a_year * (y - 2026), real=int(n[p])))
    return dict(ranges=rows, unknown=gone) if ends else {}


def mark_pace(F, today, data=None):
    """T20 season by season: data/arms-race/seasons.json holds every finished season."""
    path = ROOT / 'data/arms-race/seasons.json'
    was = {(m, c, y): v for m, c, y, v, _ in read(path)['rows']} if path.exists() else {}
    rows = [dict(what=f'{F["measures"][m]}, {F["competitions"][c]}', of=m, when=f'{y}-12-31', low=lo, middle=mid, high=hi, guess=g, real=was[m, c, y])
            for m, c, y, lo, mid, hi, g in F['rows'] if (m, c, y) in was and (today - datetime.date(y, 12, 31)).days >= WAIT]
    return dict(ranges=rows) if rows else {}


def mark_ipl(F, today, data):
    """The IPL of 2027 against 50-50, and against the same odds before they were made less bold (scripts/even_ipl.py has the rule)."""
    from even_ipl import odds
    from sides import SAME
    m, rows, unknown, void = data()['LEAGUES'], [], 0, 0
    at = {SAME.get(c, c): c for c in F['clubs']}
    for r in m[(m.comp == 'IPL') & (m.date >= F['first']) & (m.date <= F['last'])].itertuples():
        a, b = (at.get(SAME.get(t, t)) for t in (r.t0, r.t1))
        if not a or not b:
            unknown += 1
        elif r.res not in (0., 1.):
            void += 1
        else:
            p, was = (float(odds(F, a, b, r.venue.split(',')[0], how)) for how in ('bold', 'as_it_was'))
            i = 0 if r.res == 1 else 1
            rows.append(row(f'{r.t0} v {r.t1}', r.date, [p, 1 - p][i], .5, comp='IPL', at=r.venue.split(',')[0], result=f'{(r.t0, r.t1)[i]} won', as_it_was=round([was, 1 - was][i], 4),
                            chances=[[round(p, 4), int(i == 0)], [round(1 - p, 4), int(i == 1)]]))
    return dict(yes_no=rows, unknown=unknown, void=void) if rows or unknown or void else {}


MARKERS = dict(ipl=mark_ipl, pace=mark_pace, matches=mark_matches, men=mark_men, cup=mark_world_cup, wtc=mark_championship, scout=mark_scout, careers=mark_careers)


def total(done):
    """Totals over settled forecasts: yes-or-no ones, and ranges."""
    a, b = done.get('yes_no', []), done.get('ranges', [])
    out = dict(settled=len(a) + len(b))
    closer = [int(r['said'] > r['guess']) + .5 * (r['said'] == r['guess']) for r in a]
    miss = [(abs(r['real'] - r['middle']), abs(r['real'] - r['guess'])) for r in b]
    closer += [int(x < y) + .5 * (x == y) for x, y in miss]
    if closer:
        out['closer'] = sum(closer)
    if a:
        out['chance'] = [round(float(np.exp(np.mean([np.log(max(r[k], 1e-4)) for r in a]))), 4) for k in ('said', 'guess')]
    if b:
        out['miss'] = {k: [round(float(np.mean([abs(r['real'] - r[c]) for r in b if r['of'] == k])), 2) for c in ('middle', 'guess')] for k in sorted({r['of'] for r in b})}
        out['held'] = sum(r['low'] <= r['real'] <= r['high'] for r in b)
        out['ranges'] = len(b)
    return out


def mark(today, data=None):
    """Mark everything that can be marked. today: the day the marks are made."""
    cache = {}
    data = data or (lambda: cache.setdefault('m', cards()))
    was = read(OUT / 'ledger.json') if (OUT / 'ledger.json').exists() else dict(entries=[])
    before = {e['id']: e.get('settled', 0) for e in was['entries']}
    entries, chances, misses = [], [], []
    for F in frozen():
        done = MARKERS[F['kind']](F, today, data) if F['kind'] in MARKERS else {}
        n = total(done)
        if n['settled'] < before.get(F['id'], 0) * .98:                                 # a scorecard can be withdrawn; a page of marks can't go missing
            raise SystemExit(f'{F["id"]}: {n["settled"]} settled, {before[F["id"]]} last time. Nothing marked is ever dropped.')
        if n['settled']:
            save(MARKED / f'{F["id"]}.json', dict(id=F['id'], **done))
        head = {k: F[k] for k in ('id', 'kind', 'title', 'says', 'made', 'upto', 'rule', 'guess', 'by', 'commit', 'page', 'settles', 'note', 'first', 'last', 'count', 'quarter') if k in F}
        if F['by'] == 'hand':
            head['waiting'] = str(today) >= F['last']                                   # its day has come and somebody has to run it
        entries.append(dict(head, **n, **{k: done[k] for k in ('unknown', 'void') if k in done}))
        chances += [c for r in done.get('yes_no', []) for c in r['chances']]
        misses += [dict({k: r[k] for k in ('what', 'when', 'said', 'guess', 'result') if k in r}, id=F['id']) for r in done.get('yes_no', [])]
    bins = []
    for lo in range(0, 100, 10):
        c = [v for v in chances if lo <= 100 * v[0] < lo + 10 or lo == 90 and v[0] == 1]
        bins.append([lo, len(c), round(float(np.mean([v[0] for v in c])), 4) if c else None, sum(v[1] for v in c)])
    misses.sort(key=lambda r: (r['said'], r['when'], r['what']))
    wide = sorted((dict(r, id=e['id'], far=round((max(r['low'] - r['real'], r['real'] - r['high'], 0)) / max(r['high'] - r['low'], 1), 2)) for e in entries if (MARKED / f'{e["id"]}.json').exists() and e.get('ranges')
                   for r in read(MARKED / f'{e["id"]}.json')['ranges']), key=lambda r: (-r['far'], r['what']))
    last = max(str(m.date.max()) for m in data().values() if len(m))
    save(OUT / 'ledger.json', dict(marked=str(today), last=last, entries=entries, settled=sum(e['settled'] for e in entries), closer=sum(e.get('closer', 0) for e in entries), bins=bins,
                                   misses=misses[:40], ranges=[r for r in wide if r['far'] > 0][:40]), 1)
    print(f'Marked {sum(e["settled"] for e in entries):,} forecasts in {len(entries)} entries')


# ---------------------------------------------------------------- what was already frozen elsewhere
def long():
    """Copied in once, on 28 December 2026, word for word from the files the commits hold. Nothing here is a new forecast."""
    w = read(ROOT / 'data/forecasts/world_cup_2027.json')
    settled = {t for g in w['cup']['groups'] for t in g if 'Qual' not in t}
    assert len(settled) == 10 and abs(sum(v[5] for v in w['odds'].values()) - 1) < .01
    lock(dict(id='world-cup-2027', kind='cup', title='World Cup 2027', made=w['made'], upto=w['upto'], commit='00ecb9d', page='world-cup/', by='refresh', first='2027-10-02', last='2027-11-30', count=40, settles='November 2027',
              says='Each side’s chance to reach the semi-finals and to win the men’s ODI World Cup.', rule='A side that plays in a semi-final reached it. The winner is whoever wins the final. All 20 sides count, the qualifiers’ sides too.',
              guess='Equal chances: 1 in 12 for each of the ten sides already in, and the last two places shared among the ten in the Qualifier.',
              sides={t: [v[3], v[5], 1 if t in settled else .2] for t, v in w['odds'].items()}))
    s = read(ROOT / 'data/scout/frozen_2026-12-21.json')
    fix = {m[0]: m[2] for m in s['corrections']['men']}
    men = [[p, n, t, (fix[p]['chance'] if p in fix else c) / 100] for p, n, t, _, c, *_ in s['men'] if not isinstance(fix.get(p), str)]
    lock(dict(id='scout-2026', kind='scout', title='The Scout: who lasts', made=s['made'], upto=s['made'], commit='d14e893', page='scout/', by='refresh', last='2031-12-21', count=len(men), settles='December 2031, or sooner for a man who gets there',
              says='The chance each newcomer plays 30 or more internationals for a full member in five years.', rule='Marked yes the week he reaches 30, and no if he hasn’t by 21 December 2031. T20 internationals count only between full members. Men whose age isn’t known were given a chance for each age, so they aren’t marked.',
              guess='The same chance for everyone: 43%, how many such men lasted in the years it was tested on.', base=round((136 + 186) / (250 + 506), 3),
              note='Three men had been on file twice. Two have the corrected chances published on 28 December 2026 and one, no newcomer after all, was taken off.', men=men))
    from career_data import load
    out = {}
    for f in ('test', 'odi', 't20i'):
        c, n = read(ROOT / f'data/careers/{f}.json')['men'], career_runs(f, 2026)
        if f == 't20i':
            t = load(f)                                                                # the scorecards have short names, the page full ones
            at = {}
            for i, k in zip(t.names, t.show):
                at.setdefault(k, []).append(i)
        else:
            d = read(ROOT / ('data/tests/hist_tests_box.json' if f == 'test' else 'data/white-ball/hist_odi_box.json'))
            at = {}
            for i, k in zip(d['player_ids'], d['players']):
                at.setdefault(k, []).append(i)
        out[f], lost = [], []
        for m in c:
            had = m[5][-1]
            ids = [i for i in at.get(m[0], []) if n[i] == had]
            if len(ids) != 1:
                lost.append((m[0], had, [n[i] for i in at.get(m[0], [])]))
                continue
            back = m[5][-4] if len(m[5]) > 3 else 0
            out[f].append([ids[0], m[0], m[1], had, round((had - back) / min(3, len(m[5]))), [[p[0], p[2], p[4]] for p in m[6]]])
        print(f, len(out[f]), 'men; not matched:', lost)
    lock(dict(id='careers-2026', kind='careers', title='Career Forecasts', made='2026-12-28', upto='2026-12-17', commit='0cf8176', page='careers/', by='refresh', first='2027-12-31', last='2046-12-31', count=sum(map(len, out.values())), settles='every January from 2028',
              says='Each active man’s career runs in Tests, ODIs and T20 internationals at the end of every year to come, with a range that should hold 8 times in 10.',
              rule=f'Marked at every year’s end, {WAIT} days later, by his career runs on the scorecards this site uses. When he has stopped, his last total goes on counting.', guess='What he has, and as many runs a year as in his last three years.',
              note='Four men had been on file twice: their rows are as corrected on 28 December 2026 (commit a330db5). The odds on round numbers and side records on that page have no fixed day, so they aren’t marked here.', men=out))
    r, rows = read(ROOT / 'data/records/records.json'), []
    for f, v in r['formats'].items():
        a_year = {'test': 43, 'odi': 60, 't20i': 95, 'ipl': 74}[f]
        for x in v['records']:
            for e, k in zip(r['end'], x.get('next') or []):
                more = a_year * (e - 2026)
                rows.append([f, x['key'], x['who'], x['value'], e, k['p'], round(more / (more + v['matches']), 3)])
    lock(dict(id='records-2026', kind='records', title='The Record Book', made='2026-12-28', upto=r['last'], commit='a330db5', page='records/', by='hand', last='2030-12-31', count=len(rows), settles='the ends of 2030, 2035 and 2040',
              says='The chance each of 55 records has fallen by the end of 2030, 2035 and 2040.', rule='A record has fallen if its number is higher at the year’s end than it was on 17 December 2026, counted as scripts/records.py counts it. Equalling it isn’t enough. A person runs `records.py history` for each format and enters the result.',
              guess='Matches to come as a share of all matches: the same chance for every record in a format.',
              note='The chances for career runs in Tests and ODIs were lowered on the day they were published, to agree with Career Forecasts. These are the lowered ones.', columns=['format', 'record', 'held by', 'stands at', 'by the end of', 'chance', 'guess'], rows=rows))
    t = read(ROOT / 'data/forecasts/t20_2027.json')['meta']
    lock(dict(id='t20-model-2027', kind='test', title='Which T20 model is better in 2027?', made=t['frozen_on'], upto=max(v['last'] for v in t['archives'].values()), commit='4a83dc7', by='hand', last='2028-01-15', count=1, settles='January 2028',
              says='Two ways of rating T20 league players each foretell every ball of 2027. The second follows a man’s recent form and age. If it is clearly better it becomes the one behind the league rankings.', rule=t['rule'],
              guess='The model the rankings use now.', command='python scripts/t20_forecast_freeze.py score --season 2027', source='data/forecasts/t20_2027.json', sha256=print_of(ROOT / 'data/forecasts/t20_2027.json')))
    lock(dict(id='perfect-innings', kind='test', title='Perfect Innings: its last chance', made='2026-12-27', upto='2021-12-31', commit='04ed73b', by='hand', last='2029-12-31', count=1, settles='about the end of 2029',
              says='A plan for how hard to hit in a T20, which failed two tests and was never published. Its numbers are frozen for one more.', rule='Once 1,500 full-length T20 international chases with an associate side, from 1 January 2027 on, are on file, the test in scripts/perfect_test.py is run once.',
              guess='Sides that ignore the plan.', command='python scripts/perfect_test.py T20 WORK 2022 --second --since 2027', source='data/forecasts/perfect_innings.json', sha256=print_of(ROOT / 'data/forecasts/perfect_innings.json')))


def practice():
    """How the match forecasts did when the method was tried out (check.json), as [said, happened, how many] by tens, for the three groups that passed."""
    c, bins = read(OUT / 'check.json')['matches'], {}
    for g in GROUPS:
        for said, real, n in c[g]['bins']:
            bins.setdefault(int(10 * said), []).append((said, real, n))
    return [[round(float(np.average([b[k] for b in v], weights=[b[2] for b in v])), 3) for k in (0, 1)] + [sum(b[2] for b in v)] for _, v in sorted(bins.items())]


def picture():
    """data/home/ledger.svg: those same dots along the line where they should be. Drawn once."""
    X, Y = (lambda v: 300 + 400 * v), (lambda v: 460 - 400 * v)
    grid = ''.join(f'<path d="M300 {Y(v):.0f}H700M{X(v):.0f} 60V460" stroke="#26375f" stroke-width="1.5"/>' for v in (0, .25, .5, .75, 1))
    dots = ''.join(f'<circle cx="{X(a):.0f}" cy="{Y(b):.0f}" r="11" fill="#0f1a38" stroke="#ffc24b" stroke-width="5"/>' for a, b, _ in practice())
    (ROOT / 'data/home/ledger.svg').write_text('<svg xmlns="http://www.w3.org/2000/svg" width="960" height="540" viewBox="0 0 960 540" font-family="Inter,Segoe UI,Helvetica,Arial,sans-serif"><defs><linearGradient id="g" x2="0" y2="1"><stop stop-color="#16234a"/><stop offset="1" stop-color="#0a1024"/></linearGradient></defs>'
        f'<rect width="960" height="540" fill="url(#g)"/>{grid}<path d="M300 460L700 60" stroke="#b9c6e4" stroke-width="3" stroke-dasharray="4 10"/>{dots}'
        '<text x="280" y="86" font-size="28" fill="#b9c6e4" text-anchor="end">It happened</text><text x="720" y="466" font-size="28" fill="#b9c6e4">We said</text></svg>\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    now = datetime.date.today()
    if sys.argv[1] == 'long':
        long()
    elif sys.argv[1] == 'picture':
        picture()
    elif sys.argv[1] == 'freeze':
        freeze(sys.argv[2], now)
    elif sys.argv[1] == 'mark':
        mark(now)
    else:
        q = due(now)
        if q:
            freeze(q, now)
        mark(now)
