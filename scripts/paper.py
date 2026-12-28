"""The Monday Paper: a front page the site writes for itself after every refresh, by rules and fixed sentences. Nothing here is a new figure.

    python scripts/heavy.py scripts/paper.py weekly             # what the refresh runs, last of all: one issue, if there's a week to report
    python scripts/heavy.py scripts/paper.py past 6             # once, on 28 December 2026: the first issue, and six made up for the weeks before it
    python scripts/paper_check.py [all]                         # looks every figure of the newest issue up again at its source

data/paper/<last day>.json  one issue. Written once and never again: later refreshes move the pages it quotes, so it keeps the figures it printed.
data/paper/index.json       the list of issues, newest first, with a fingerprint of each.
data/paper/after.json       odds for weeks before The Ledger began, worked out afterwards by The Ledger's own method. Only `past` writes it.

Which matches: men's Tests, ODIs and T20Is between full members and 11 T20 leagues that ended since the last issue, and any older one whose
scorecard came late. No new issue until 5 days after the last one. What each story takes, and from where:
  lead      the match whose chances swung most for its format          The Greatest Matches
  upset     the winner we gave the least chance                         The Ledger: odds frozen before the quarter began
  marks     how many favourites won; as many misses as hits are shown   The Ledger
  final     World Test Championship chances that moved                  The Road to the Final
  records   a record that fell, or the man nearest to one               The Record Book, and career totals counted as it counts them
  newcomer  the likeliest to last of those who played                   The Scout
  surprise  the innings or spell furthest above the man's usual         the scorecards: his own earlier innings in the format
  odd       a fact about a man who played                               The Stat Machine
A story with nothing to say is left out. An odd fact or a man isn't used again for some weeks.
"""
import datetime
import hashlib
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import packed  # noqa: E402
ROOT = HERE.parent
OUT = ROOT / 'data' / 'paper'
LEAGUE = dict(IPL='IPL', BBL='Big Bash', PSL='Pakistan Super League', CPL='Caribbean Premier League', NTB='T20 Blast', SMA='Syed Mushtaq Ali Trophy', SAT='SA20', ILT='ILT20',
              MLC='Major League Cricket', BPL='Bangladesh Premier League', LPL='Lanka Premier League')
KIND = {'TEST': 'Test', 'ODI': 'ODI', 'T20I': 'T20 international'}
PLURAL = {'TEST': 'Tests', 'ODI': 'ODIs', 'T20': 'T20s'}
GAP, LATE = 5, 21                                          # days between issues at least; how old a late scorecard may be
MONTHS = 'January February March April May June July August September October November December'.split()
day = datetime.date.fromisoformat
plus = lambda d, n: str(day(d) + datetime.timedelta(n))
read = lambda f: packed.loads((ROOT / f).read_text(encoding='utf-8'))


# ---------------------------------------------------------------- words
def date(d, year=False):
    x = day(d)
    return f'{x.day} {MONTHS[x.month - 1]}' + (f' {x.year}' if year else '')


def span(a, b):
    x, y = day(a), day(b)
    if a == b:
        return date(b, True)
    if (x.year, x.month) == (y.year, y.month):
        return f'{x.day} to {date(b, True)}'
    return f'{date(a, x.year != y.year)} to {date(b, True)}'


def pc(p):
    """A chance out of 1 as a whole per cent. Never 0% or 100% for something that could still go either way."""
    v = round(100 * p)
    return 'under 1%' if v < 1 else 'over 99%' if v > 99 else f'{v}%'


def count(n, one, many=None):
    return f'{n:,} {one if n == 1 else many or one + "s"}'


def a_an(word):
    return ('an ' if re.match(r'(8|11\D|18\D|[aeiou]|ODI|IPL|SA20|ILT)', word, re.I) else 'a ') + word


def listed(words):
    return words[0] if len(words) == 1 else ', '.join(words[:-1]) + ' and ' + words[-1]


def his(name):
    return name + ('’' if name.endswith('s') else '’s')


def result(info):
    """(who won or None, who lost or None, how, in words that follow 'by', and what sort of ending)"""
    o, t = info.get('outcome', {}), info['teams']
    w = o.get('winner')
    if w:
        by = o.get('by', {})
        lost = next(x for x in t if x != w)
        how = []
        if 'innings' in by:
            how.append('an innings')
        if 'runs' in by:
            how.append(count(by['runs'], 'run'))
        if 'wickets' in by:
            how.append(count(by['wickets'], 'wicket'))
        return w, lost, ' and '.join(how), 'win'
    if o.get('result') == 'tie':
        return None, None, o.get('eliminator') or o.get('bowl_out') or '', 'tie'
    return None, None, '', 'draw' if o.get('result') == 'draw' else 'none'


# ---------------------------------------------------------------- the matches
def matches(since):
    """Every match that started on or after `since`: id, competition, first and last day, sides and result, from the scorecards."""
    from every_ball import FILES, GROUPS, root
    out = []
    for comp in sum(GROUPS.values(), []):
        d = pd.read_parquet(root() / 'every_ball' / f'{comp}.parquet', columns=['mid', 'date'])
        want = sorted(d.mid[d.date >= since].unique())
        if want:
            with zipfile.ZipFile(root() / FILES.get(comp, f'leagues/{comp.lower()}_male_json.zip')) as z:
                for m in want:
                    i = json.loads(z.read(f'{m}.json'))['info']
                    won, lost, how, end = result(i)
                    out.append(dict(id=f'{comp}-{m}', comp=comp, mid=m, start=i['dates'][0], end=i['dates'][-1], teams=i['teams'], won=won, lost=lost, how=how, kind=end,
                                    rain='method' in i.get('outcome', {}), ground=i.get('venue', '').split(',')[0]))
    return sorted(out, key=lambda m: (m['end'], m['id']))


def innings():
    """Every innings and spell on file, one row each: (batting, bowling) with the competition's format."""
    from every_ball import BOWLERS, GROUPS, root
    B, W = [], []
    for g, comps in GROUPS.items():
        for c in comps:
            d = pd.read_parquet(root() / 'every_ball' / f'{c}.parquet', columns=['mid', 'date', 'inn', 'bat', 'bowl', 'striker', 'striker_id', 'bowler', 'bowler_id', 'runs', 'extras', 'byes', 'wide', 'nb', 'legal', 'kind', 'out'])
            k = ['mid', 'inn']
            b = d.assign(faced=~d.wide).groupby([*k, 'striker_id'], sort=False).agg(date=('date', 'first'), side=('bat', 'first'), other=('bowl', 'first'), name=('striker', 'last'), runs=('runs', 'sum'), balls=('faced', 'sum')).reset_index().rename(columns={'striker_id': 'pid'})
            gone = d[d.kind != ''][[*k, 'out']].rename(columns={'out': 'name'}).drop_duplicates().assign(gone=True)
            b = b.merge(gone, on=[*k, 'name'], how='left')
            d['cost'] = d.runs + np.where(d.wide | d.nb, d.extras - d.byes, 0)
            d['w'] = d.kind.isin(BOWLERS)
            w = d.groupby([*k, 'bowler_id'], sort=False).agg(date=('date', 'first'), side=('bowl', 'first'), other=('bat', 'first'), name=('bowler', 'last'), wkts=('w', 'sum'), cost=('cost', 'sum')).reset_index().rename(columns={'bowler_id': 'pid'})
            for x, to in ((b, B), (w, W)):
                x['comp'], x['g'] = c, g
                x['id'] = c + '-' + x.mid.astype(str)
                to.append(x)
    B, W = pd.concat(B, ignore_index=True), pd.concat(W, ignore_index=True)
    B['gone'] = B.gone.eq(True)
    return B, W


class People:
    """Full names, by Cricsheet id, as The Player File has them. Anyone it can't place keeps the scorecard's name."""

    def __init__(self):
        import player_links
        link = {}
        for f in ('ODI', 'TEST'):
            p = ROOT / '.refresh' / 'wins' / f'link_{f}.json'
            link.update(json.loads(p.read_text(encoding='utf-8')) if p.exists() else {})
        self.key = lambda pid: link.get('c:' + pid, link.get(pid, 'c:' + pid))
        self.men = player_links.people()[0]

    def __call__(self, pid, short):
        return self.men.get(self.key(pid), {}).get('full') or short


# ---------------------------------------------------------------- the stories
def story(key, label, page, href, head, text, after=False, **more):
    return dict(key=key, label=label, page=page, href=href, head=head, text=[t for t in text if t], **({'after': True} if after else {}), **more)


def where(m):
    return LEAGUE.get(m['comp']) or KIND[m['comp']]


def sorts(ms):
    """'2 Tests, 1 ODI and 3 T20 league matches'"""
    n = Counter(KIND.get(m['comp'], 'T20 league match') for m in ms)
    return listed([count(n[k], k, k + 'es' if k.endswith('match') else None) for k in (*KIND.values(), 'T20 league match') if n[k]])


def lead(X):
    """The match of the week."""
    G = read('data/greatest-matches/index.json')
    at = {r[1]: r for r in G['rows']}
    on = [(at[m['id']], m) for m in X['matches'] if m['id'] in at]
    if not on:
        return
    r, m = max(on, key=lambda v: (v[0][10], v[1]['id']))
    swing, low, last = r[10] / 100, r[11] / 1000, r[12] / 1000
    a, b = m['teams']
    big = read(f"data/greatest-matches/{m['comp']}-{m['start'][:4]}.json")[m['mid']]['big'][:1]
    if m['kind'] == 'win':
        W, L = m['won'], m['lost']
        close = bool(re.match(r'(1 wicket|[1-5] runs?)$', m['how'])) or last >= .25
        head = f'{W} win by {m["how"]}' if close else f'{W} come back from {pc(low)}' if low < .1 else f'{W} beat {L} by {m["how"]}'
        first = f'{W} beat {L} by {m["how"]}{" on the rain rule" if m["rain"] else ""} in {the(m)}.' if close or low < .1 else f'They met in {the(m)}.'
        tale = f'Their chance was {pc(low)} at its lowest.' if low < .3 else f'Their chance was never below {pc(low)}.'
        tail = f'{L} still had a {pc(last)} chance before the last ball.' if last >= .1 else ''
    else:
        head = f'{a} and {b} {"tie" if m["kind"] == "tie" else "draw"}'
        first = f'They met in {the(m)}.' + (f' {m["how"]} won the tie-break.' if m['kind'] == 'tie' and m['how'] else '')
        tale, tail = f'One side’s chance had been as high as {pc(1 - low)}.' if low < .4 else '', ''
    usual = PLURAL[r[0]][:-1]
    off = [m for m in X['matches'] if m['kind'] != 'none' and m['id'] not in at]
    left = f'{sorts(off)} {"isn’t" if len(off) == 1 else "aren’t"} in The Greatest Matches, so {"it wasn’t" if len(off) == 1 else "they weren’t"} in the running.' if off else ''
    much = f'The chances moved {swing:.1f} times as much as in the usual {usual}.' if swing >= 1.05 else f'The chances moved about as much as in the usual {usual}.' if swing >= .95 else f'It was a quiet one: the chances moved {swing:.1f} times as much as in the usual {usual}.'
    ball = ''
    if big and m['kind'] == 'win':
        _, bat, bowl, runs, extras, kind, out, was, now = big[0]
        what = f'got {out} out ({kind})' if kind and kind != 'run out' else f'brought the run-out of {out}' if kind else f'went for {count(runs + extras, "run")}'
        ball = f'The ball that swung it most: {bowl} to {bat}. It {what}, and {his(m["won"])} chance went from {pc(was / 100)} to {pc(now / 100)}.'
    return story('lead', 'Match of the week' if len(on) > 1 else 'The only match with odds', 'greatest-matches', f'greatest-matches/?m={m["id"]}', head, [first, much, tale, ball, tail, left], match=m['id'])


def the(m):
    a = f'{a_an(KIND[m["comp"]])}' if m['comp'] in KIND else f'the {LEAGUE[m["comp"]]}'
    when = date(m['start']) if m['start'] == m['end'] else span(m['start'], m['end']).rsplit(' ', 1)[0]
    return f'{a} at {m["ground"]}, {when}'


def odds(X):
    """Forecasts of matches that ended in this issue: [(match, row of The Ledger, frozen beforehand)]."""
    rows, out = [], []
    for q in sorted({quarter(m['start']) for m in X['matches']}):
        f = OUT.parent / 'ledger' / 'marked' / f'{q}-matches.json'
        if f.exists():
            rows += [(r, False) for r in json.loads(f.read_text(encoding='utf-8'))['yes_no']]
        elif X['after'] and (OUT / 'after.json').exists():
            rows += [(r, True) for r in read('data/paper/after.json')['matches'].get(q, [])]
    at = defaultdict(list)
    for r, late in rows:
        at[r['when'], frozenset(r['what'].split(' v '))].append((r, late))
    for m in X['matches']:
        got = at.get((m['start'], frozenset(m['teams'])), [])
        if len(got) == 1:                                            # two matches of one pair on one day can't be told apart
            out.append((m, *got[0]))
    return out


def quarter(d):
    return f'{d[:4]}Q{(int(d[5:7]) + 2) // 3}'


def upset(X):
    won = [(r['said'], m, r, late) for m, r, late in odds(X) if m['kind'] == 'win']
    if not won:
        return
    p, m, r, late = min(won, key=lambda v: (v[0], v[1]['id']))
    even = 1 / len(r['chances'])
    say = f'Our odds gave {m["won"]} {pc(p)} before the match.' if not late else f'Our odds, worked out afterwards from earlier matches only, gave {m["won"]} {pc(p)}.'
    if p >= .5:
        return story('upset', 'Biggest upset', 'ledger', 'ledger/', 'No upsets', [f'The side we made favourite won {"the only match" if len(won) == 1 else f"all {len(won)} matches"} that had a winner and odds from us.', f'The closest call was {his(m["won"])} win over {m["lost"]}, at {pc(p)}.'], late)
    again = X['lead'] == m['id']
    first = f'{m["won"]} won by {m["how"]}{" on the rain rule" if m["rain"] else ""} in {the(m)}.' if not again else 'The match of the week was the upset of the week too.'
    return story('upset', 'Biggest upset' if p < .42 or p < even else 'Nearest to an upset', 'ledger', 'ledger/', f'{m["won"]} beat {m["lost"]}', [first, say], late, match=m['id'])


def marks(X):
    """Our week: favourites that won and favourites that didn't, as many of one as of the other."""
    done = []
    for m, r, late in odds(X):
        sides = r['what'].split(' v ')
        names = sides if len(r['chances']) == 2 else [sides[0], 'a draw', sides[1]]
        k = max(range(len(names)), key=lambda i: r['chances'][i][0])
        done.append((r['chances'][k][0], names[k], bool(r['chances'][k][1]), r, late))
    text, rows, late = [], [], bool(done) and all(d[4] for d in done)
    hit, miss = (sorted((d for d in done if d[2] == v), key=lambda d: (-d[0], d[3]['what'])) for v in (True, False))
    if done:
        n = min(3, max(len(miss), 1), max(len(hit), 1))
        text.append(f'{"These odds were worked out afterwards, so they don’t count as forecasts. " if late else ""}The likeliest result came in {len(hit)} of {count(len(done), "match", "matches")}.')
        if len(done) < 10:
            text.append('That’s too few to judge by.')
        bare = sum(m['kind'] in ('win', 'draw') for m in X['matches']) - len(done)
        if bare:
            text.append(f'We had no odds for {"one other" if bare == 1 else f"the other {bare}"}.')
        for ok, some in ((1, hit[:n]), (0, miss[:n])):
            rows += [[ok, r['what'], r['result'], f'{pc(p)} {who}'] for p, who, _, r, _ in some]
    was = X['last'].get('settled', {}) if X['last'] else {}
    for e in read('data/ledger/ledger.json')['entries'] if not X['after'] else []:
        new = e.get('settled', 0) - was.get(e['id'], 0)
        if e['kind'] != 'matches' and new > 0:
            held = f' Our ranges held {e["held"]:,} of {e["ranges"]:,} so far. They should hold 8 in 10.' if e.get('ranges') else ''
            text.append(f'{e["title"]}: {count(new, "forecast")} marked.{held}')
    if text:
        head = f'Right {len(hit)}, wrong {len(miss)}' if done else 'Forecasts marked'
        return story('marks', 'Our forecasts, marked', 'ledger', 'ledger/', head, text, late, rows=rows)


def final(X):
    """World Test Championship chances that moved since the last issue."""
    d = X['wtc']
    if not d or not d['was'] or len(d['was']) != len(d['now']):
        return
    ended = {(m['start'], frozenset(m['teams'])): m for m in X['matches'] if m['comp'] == 'TEST'}
    live = read('data/wtc/live.json')
    s, played = live['C']['sides'], []
    for t, x in zip(live['C']['tests'], live['more']):
        m = ended.get((x['played'], frozenset((s[t['h']], s[t['a']]))))
        if m:
            played.append(m)
    move = sorted(((abs(b - a), side, a, b) for side, a, b in zip(s, d['was'], d['now']) if abs(b - a) >= .01), reverse=True)[:4]
    if not move:
        return
    _, side, a, b = move[0]
    told = [f'{m["won"]} beat {m["lost"]} by {m["how"]}' if m['won'] else f'{m["teams"][0]} and {m["teams"][1]} {"tied" if m["kind"] == "tie" else "drew"}' for m in played]
    text = [f'{listed(told)}.' if told else 'No Championship Test ended this week. Points or fixtures were changed.', 'These are the chances of reaching the World Test Championship final in June 2027.' + (' They were worked out afterwards.' if X['after'] else '')]
    return story('final', 'Road to the final', 'wtc', 'wtc/', f'{side} {"up" if b > a else "down"} to {pc(b)}', text, X['after'], moves=[[t, pc(p), pc(q)] for _, t, p, q in move])


FORMATS = dict(test='Test', odi='ODI', t20i='T20I', ipl='IPL')
COUNTED = dict(runs='runs', hundreds='hundreds', caps='matches', wickets='wickets', fifers='five-wicket hauls')
ONCE = dict(score='highest {} score', spell='most wickets in {} innings', mruns='most runs in {} match', mwickets='most wickets in {} match', yruns='most {} runs in a calendar year', yhundreds='most {} hundreds in a calendar year', ywickets='most {} wickets in a calendar year')


def records(X):
    """A record that fell this week, or the man who played nearest to one."""
    from types import SimpleNamespace
    from records_gen import SAME, data, real
    book, fell, near = read('data/records/records.json')['formats'], [], []
    unfinished = {(m['start'], frozenset(m['teams'])) for m in X['going']}
    here = {(m['start'], frozenset(SAME.get(t, t) for t in m['teams'])) for m in X['matches'] if m['comp'] in ('TEST', 'ODI', 'T20I', 'IPL')}
    for f, name in FORMATS.items():
        path = dict(test='tests/hist_tests_box', odi='white-ball/hist_odi_box', t20i='white-ball/wb_ml_T20I', ipl='white-ball/wb_ml_IPL')[f]
        d, c = data(f), read(f'data/{path}.json')
        i, j, k = (c['match_cols'].index(v) for v in ('date', 't1', 't2'))
        key = [(r[i], frozenset((d.teams[r[j]], d.teams[r[k]]))) for r in c['matches']]
        now = np.array([v[0] <= X['to'] and v not in unfinished for v in key])
        week = np.array([n and (v[0] >= X['from'] or v in here) for n, v in zip(now, key)])
        if not week.any():
            continue
        some = lambda on: SimpleNamespace(**{**vars(d), 'I': d.I[on[d.I[:, 1]]], 'S': d.S[on[d.S[:, 1]]]})
        A, B, P = some(now & ~week), some(now), len(d.names)
        was, best = real(A), real(B)
        ours = week & np.array([v in here for v in key])                       # a man is told of for matches this paper covers
        busy = np.zeros(P, bool)
        for T in (B.I, B.S):
            busy[T[ours[T[:, 1]], 0]] = True
        pm = np.unique(np.r_[B.I[:, 0] * 10000 + B.I[:, 1], B.S[:, 0] * 10000 + B.S[:, 1]])
        total = dict(runs=np.bincount(B.I[:, 0], B.I[:, 3], P), hundreds=np.bincount(B.I[:, 0], B.I[:, 3] >= 100, P), caps=np.bincount(pm // 10000, minlength=P),
                     wickets=np.bincount(B.S[:, 0], B.S[:, 3], P), fifers=np.bincount(B.S[:, 0], B.S[:, 3] >= 5, P))
        gain = dict(runs=np.bincount(B.I[:, 0], B.I[:, 3] * week[B.I[:, 1]], P), wickets=np.bincount(B.S[:, 0], B.S[:, 3] * week[B.S[:, 1]], P))
        a = lambda k: a_an(name) if '{} innings' in ONCE[k] or '{} match' in ONCE[k] else name
        for k in (*COUNTED, *ONCE):
            v, who = best[k]
            if v > was[k][0] and busy[who] and (k in ONCE or who != was[k][1]):
                fell.append((f, k, d.show[who], int(v), d.show[was[k][1]], int(was[k][0]), ONCE[k].format(a(k)) if k in ONCE else f'most {name} {COUNTED[k]}'))
        for k in COUNTED:
            v, who = best[k]
            for p in np.flatnonzero(busy & (v >= 10) & (total[k] >= .85 * v) & (np.arange(P) != who)):
                near.append((total[k][p] / v, f, k, d.show[p], int(total[k][p]), d.show[who], int(v), int(gain[k][p]) if k in gain else 0))
    if fell:
        f, k, who, v, old, had, what = fell[0]
        more = [f'{w} also has the {t}: {n:,}.' for _, _, w, n, _, _, t in fell[1:3]]
        return story('records', 'A record falls', 'records', 'records/', f'{who} takes a record', [f'The {what} is now {v:,}. {"He had the old one too" if old == who else f"The old one was {his(old)}"}, {had:,}.', *more], record=[f, k, who])
    used = {tuple(s['record']) for i in X['back'][:4] for s in i['stories'] if s['key'] == 'records'}
    near = sorted((n for n in near if n[1:4] not in used), key=lambda n: (-n[0], n[3]))
    if not near:
        return
    _, f, k, who, v, holder, top, new = near[0]
    name, more = f'{FORMATS[f]} {COUNTED[k]}', top - v
    row = next((r for r in book[f]['records'] if r['key'] == k), {})
    odds = (row.get('theirs') or {}).get(who) if X['to'] >= '2026-12-21' else None                      # the Record Book's forecasts were made after that day
    if more:
        text = [f'{holder} has the record for {name}: {top:,}. {who} has {v:,}' + (f', with {new:,} of them this week.' if new else '.'), f'The Record Book gives him {pc(odds)} to pass it. That forecast was made on 28 December 2026.' if odds else '']
        head = f'{who} is {more:,} short'
    else:
        head, text = f'{who} draws level', [f'He and {holder} now share the record for {name}: {top:,}.']
    return story('records', 'Closing in', 'records', 'records/', head, text, record=[f, k, who])


def newcomer(X):
    """Of the men The Scout follows who played an international, the likeliest to last."""
    d, used = read('data/scout/scout.json'), {s['man'] for i in X['back'][:8] for s in i['stories'] if s['key'] == 'newcomer'}
    inter = {m['id'] for m in X['matches'] if m['comp'] in KIND}
    now = X['to'] >= d['through']
    B, W = (T[T.id.isin(inter)] for T in (X['bat'], X['bowl']))
    who = {X['name'].key(p): p for p in {*B.pid, *W.pid}}
    best = []
    for k in d['today'] if now else [k for k, m in d['men'].items() if any(r[0] == int(X['to'][:4]) for r in m[2])]:
        if k in who and k not in used:
            r = d['men'][k][2][-1] if now else next(r for r in d['men'][k][2] if r[0] == int(X['to'][:4]))
            best.append((r[3], k, r))
    if not best:
        return
    chance, k, r = max(best, key=lambda v: (v[0], v[1]))
    pid = who[k]
    b, w = B[B.pid == pid], W[W.pid == pid]
    name = X['name'](pid, d['men'][k][0])
    runs, wkts, n = int(b.runs.sum()), int(w.wkts.sum()), len({*b.id, *w.id})
    did = ([f'made {count(runs, "run")}'] if runs or len(b) and not wkts else []) + ([f'took {count(wkts, "wicket")}'] if wkts else [])
    return story('newcomer', 'One to watch', 'scout', f'scout/#{k}', name, [f'{name} of {d["men"][k][1]} {" and ".join(did) or "bowled without a wicket"} in {count(n, "international")}.',
                 f'The Scout gives him {a_an(f"{r[3]}%")} chance of 30 or more internationals in five years, with a range of {r[4]} to {r[5]}%.', f'That was worked out from matches up to {date(d["through"], True)}.' if now else f'That is its chance for him on 1 January {r[0]}, worked out afterwards.'], not now, man=k)


def surprise(X):
    """The innings or spell furthest above what the man usually makes in the format: at least his best, after ten or more before it."""
    ids, best = {m['id'] for m in X['matches']}, []
    at = {m['id']: m for m in X['matches']}
    for what, T, col, few, per in (('bat', X['bat'], 'runs', dict(TEST=50, ODI=50, T20=40), dict(TEST=28., ODI=25., T20=18.)), ('bowl', X['bowl'], 'wkts', dict(TEST=5, ODI=4, T20=4), dict(TEST=1.6, ODI=1.3, T20=1.1))):
        new = T[T.id.isin(ids)]
        new = new[new[col] >= new.g.map(few)]
        for x in new.itertuples():
            h = T[(T.pid == x.pid) & (T.g == x.g) & ~T.id.isin(ids) & (T.date < at[x.id]['start'])]
            v = getattr(x, col)
            if len(h) < 10 or v < h[col].max():
                continue
            mean = (h[col].sum() + 10 * per[x.g]) / (len(h) + 10)
            score = v * np.log1p(1 / mean) if what == 'bat' else -np.log(max(1 - sum(np.exp(-mean) * mean ** i / float(np.prod(range(1, i + 1)) or 1) for i in range(int(v))), 1e-12))
            best.append((score, x.id, what, x, len(h), int(h[col].max()), h))
    if not best:
        return
    _, mid, what, x, n, old, h = max(best, key=lambda v: (v[0], v[1], v[3].pid))
    m, name = at[mid], X['name'](x.pid, x.name)
    f = {'TEST': 'Test', 'ODI': 'ODI', 'T20': 'T20'}[x.g]
    other = f'for {x.side} against {x.other} in {the(m)}'
    if what == 'bat':
        head = f'{name}, {x.runs}{"" if x.gone else " not out"}'
        text = [f'He made them off {count(int(x.balls), "ball")} {other}.', f'In {n:,} earlier {f} innings on file his best was {old}' + (' too' if old == x.runs else '') + f', and he made {h.runs.mean():.0f} on average.']
    else:
        head = f'{name}, {x.wkts} for {x.cost}'
        text = [f'He took them {other}.', f'In {n:,} earlier {f} spells on file he had never taken more than {old}, and he took {h.wkts.mean():.1f} on average.' if old != x.wkts else f'In {n:,} earlier {f} spells on file he had never taken more, and he took {h.wkts.mean():.1f} on average.']
    return story('surprise', 'Surprise of the week', 'player', 'player/' + X['name'].link(x.pid), head, text, man=x.pid, match=mid, what=what)


# The Stat Machine's facts that can be said in one sentence: {v} is his figure and {u} the usual one. Most, least.
ODD = {('T20-bat', 'Six or four?'): ('{v} of every 100 boundaries he hits in T20s are sixes. The usual is {u}.',) * 2,
       ('ODI-bat', 'Six or four?'): ('{v} of every 100 boundaries he hits in ODIs are sixes. The usual is {u}.',) * 2,
       ('T20-bat', 'Dot balls'): ('He fails to score off {v} of every 100 balls in T20s. The usual is {u}.',) * 2,
       ('T20-bat', 'Running twos'): ('He runs a two or a three off {v1} of every 100 balls in T20s. The usual is {u1}.',) * 2,
       ('TEST-bat', 'Running twos'): ('He runs a two or a three off {v1} of every 100 balls in Tests. The usual is {u1}.',) * 2,
       ('T20-bat', 'Fours with the field out'): ('He hits a four off {v1} of every 100 balls in overs 7 to 15 of a T20. The usual is {u1}.',) * 2,
       ('T20-bat', 'Getting bowled'): ('Of his wickets that go to the bowler in T20s, {v} in 100 are bowled. The usual is {u}.',) * 2,
       ('TEST-bat', 'Scoring off spin'): ('He makes {v} runs off every 100 balls of spin in Tests. The usual is {u}.',) * 2,
       ('ODI-bat', 'Sixes off spin'): ('He hits {v1} sixes off every 100 balls of spin in ODIs. The usual is {u1}.',) * 2,
       ('ODI-bat', 'Singles off off-spin'): ('He takes {v} singles off every 100 balls of off-spin in ODIs. The usual is {u}.',) * 2,
       ('ODI-bat', 'Turning ones into twos'): ('When he runs in ODIs, {v} times in 100 it’s a two or a three. The usual is {u}.',) * 2,
       ('TEST-bat', 'Turning ones into twos'): ('When he runs in Tests, {v} times in 100 it’s a two or a three. The usual is {u}.',) * 2,
       ('ODI-bowl', 'Wides'): ('He bowls {v1} wides in every 100 balls in ODIs. The usual is {u1}.',) * 2,
       ('T20-bowl', 'Wides in the middle overs'): ('He bowls {v1} wides in every 100 balls in overs 7 to 15 of a T20. The usual is {u1}.',) * 2}


def odd(X):
    """A fact about somebody at the top or the bottom of one of The Stat Machine's lists, a man who played this week if there is one."""
    page = read('data/stat-machine/page.json')
    used = [tuple(s['fact'][:3]) for i in X['back'] for s in i['stories'] if s['key'] == 'odd']
    men, stats = {u[2] for u in used[:12]}, {u[:2] for u in used[:6]}
    played = {*X['bat'].pid[X['bat'].id.isin({m['id'] for m in X['matches']})], *X['bowl'].pid[X['bowl'].id.isin({m['id'] for m in X['matches']})]}
    every = []
    for (g, name), words in ODD.items():
        r = next((r for r in page['groups'][g]['rungs'] if r['name'] == name), None)
        ids = read(f'data/stat-machine/men-{g}.json')['ids'] if r else []
        for side, end in enumerate(('most', 'least')):
            for place, m in enumerate(r[end] if r else []):
                pid = ids[m['p']]
                far = abs(m['v'] - r['usual']) / r['sd']
                every.append(((g, name, pid) not in used and pid not in men and (g, name) not in stats, pid in played, far, pid, g, name, end, place, m, r, words[side]))
    if not every:
        return
    fresh, here, _, pid, g, name, end, place, m, r, words = max(every, key=lambda v: (*v[:4], v[4], v[5]))
    f = dict(v=f'{m["v"]:.0f}', u=f'{r["usual"]:.0f}', v1=f'{m["v"]:.1f}', u1=f'{r["usual"]:.1f}')
    who = X['name'](pid, m['name'])
    top = f'{["Nobody", "Only one man", "Only two men", "Only three men", "Only four men"][place]} on its list {"has" if place < 2 else "have"} a {"higher" if end == "most" else "lower"} figure.'
    return story('odd', 'Odd but true', 'stat-machine', f'stat-machine/#{g}/{pid}', who, [words.format(**f), top, f'{"He played this week. " if here else ""}The figure comes from matches up to {date(page["total"]["through"], True)}.'], fact=[g, name, pid, end, place])


STORIES = (lead, upset, marks, final, records, newcomer, surprise, odd)


# ---------------------------------------------------------------- an issue
def link(self, pid):
    m = self.men.get(self.key(pid), {})
    return '#' + m['file'] if m.get('full') else ''


People.link = link


def make(every, B, W, name, to, since, back, today, after=False, wtc=None):
    """One issue, or None if nothing ended. back: the issues before it, newest first."""
    seen = {k for i in back for k in i['matches']}
    inside = [m for m in every if since <= m['end'] <= to]
    late = [m for m in every if back and plus(since, -LATE) <= m['end'] < since and m['id'] not in seen] if back and not back[0].get('after') else []
    on = sorted(late + inside, key=lambda m: (m['end'], m['id']))
    if not on:
        return
    X = dict(matches=on, going=[m for m in every if m['start'] <= to < m['end']], bat=B, bowl=W, name=name, to=to, back=back, last=back[0] if back else None, after=after, wtc=wtc, lead=None)
    X['from'] = since
    told = []
    for f in STORIES:
        s = f(X)
        if s:
            told.append(s)
            if s['key'] == 'lead':
                X['lead'] = s['match']
    what = sorts(on)
    none = sum(m['kind'] == 'none' for m in on)
    notes = [f'{what} ended in these {(day(to) - day(since)).days + 1} days.' if since != to else f'{what} ended that day.']
    if none:
        notes.append(f'{"One" if none == 1 else none} had no result.')
    if late:
        notes.append(f'{count(len(late), "match", "matches")} from before {date(since)} came late and {"is" if len(late) == 1 else "are"} counted here.')
    d = dict(id=to, made=str(today), **{'from': since}, to=to, title=span(since, to), notes=notes, stories=told, matches=[m['id'] for m in on])
    if after:
        d['after'] = True
    if wtc:
        d['wtc'] = wtc['now']
    d['settled'] = {e['id']: e.get('settled', 0) for e in read('data/ledger/ledger.json')['entries']}
    return d


def stamp(d):
    return hashlib.sha256(json.dumps(d, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def issues():
    """Every issue, newest first."""
    return [read(f'data/paper/{e["id"]}.json') for e in read('data/paper/index.json')['issues']] if (OUT / 'index.json').exists() else []


def save(d):
    """Add an issue. One that is there already is never written again."""
    f = OUT / f'{d["id"]}.json'
    if f.exists():
        raise SystemExit(f'{f.name} is out already')
    OUT.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(d, ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')
    old = read('data/paper/index.json')['issues'] if (OUT / 'index.json').exists() else []
    row = dict(id=d['id'], title=d['title'], head=d['stories'][0]['head'] if d['stories'] else '', print=stamp(d), **({'after': True} if d.get('after') else {}))
    (OUT / 'index.json').write_text(json.dumps(dict(issues=sorted([*old, row], key=lambda e: e['id'], reverse=True)), ensure_ascii=False, indent=1) + '\n', encoding='utf-8', newline='\n')


def show(d):
    print(f'\n=== {d["title"]}{"  (made afterwards)" if d.get("after") else ""}\n' + ' '.join(d['notes']))
    for s in d['stories']:
        print(f'[{s["label"]}]{"*" if s.get("after") else ""} {s["head"]}\n    ' + ' '.join(s['text']) + ''.join(f'\n      {r}' for r in s.get('rows', []) + s.get('moves', [])))


def weekly(today):
    back = issues()
    since = plus(back[0]['to'], 1)
    every = matches(plus(since, -LATE - 7))
    to = max((m['end'] for m in every), default='')
    if not to or (day(to) - day(back[0]['to'])).days < GAP:
        (ROOT / '.refresh/paper/new').unlink(missing_ok=True)
        print('No new issue: the last one runs to', back[0]['to'], 'and the newest match ended on', to)
        return
    live = read('data/wtc/live.json')
    d = make(every, *innings(), People(), to, since, back, today, wtc=dict(was=back[0].get('wtc'), now=live['say']['final']))
    if d:
        save(d)
        (ROOT / '.refresh/paper').mkdir(parents=True, exist_ok=True)
        (ROOT / '.refresh/paper/new').write_text(d['id'])                # paper_check.py looks this one up
        show(d)


# ---------------------------------------------------------------- weeks before the paper began
def replayed(q):
    """The Ledger's odds for a quarter it never froze, by its own method and from earlier matches only."""
    import ledger as L
    M, groups = L.M, {}
    for name in L.GROUPS:
        X, (H, states, D, cut) = M.replay(name, q)
        i = cut[-1]
        F = M.fixed(name, H, states[i], D and D[i])
        c, g = M.scales(name, X, q)
        groups[name] = dict(F, scale=[float(v) for v in c], guess=[float(v) for v in g])
    end = str(day(M.starts(M.after(q))) - datetime.timedelta(1))
    cards = L.cards()
    return L.mark_matches(dict(groups=groups, first=M.starts(q), last=end), None, lambda: cards)['yes_no']


def championship(every, days):
    """Chances of the final at the end of each day, by The Road to the Final's own sums, from Tests that had ended."""
    import wtc
    C, m = wtc.cycles()[wtc.NOW], wtc.scorecards()
    tests, sides = wtc.joined(wtc.NOW, C, m), sorted(C['published'])
    end, jobs = {(x['start'], frozenset(x['teams'])): x['end'] for x in every if x['comp'] == 'TEST'}, {}
    for d in days:
        over = lambda t: t['played'] and end.get((t['played'], frozenset((t['home'], t['away']))), t['played']) <= d
        going = [t['played'] for t in tests if t['played'] and t['played'] <= d and not over(t)]
        from_ = min([plus(d, 1), *going])
        S = wtc.snaps([from_])[from_]
        jobs[d] = dict(n=wtc.PLAYS, C=wtc.state([dict(t, res=t['res'] if over(t) else None, docked=t['docked'] if over(t) else []) for t in tests], sides, *S, final=wtc.HOME))
    return {d: [round(float(v), 4) for v in g['final']] for d, g in wtc.run(jobs, 'paper').items()}


def past(n, today):
    if (OUT / 'index.json').exists():
        raise SystemExit('The paper has begun. Its past weeks were written once.')
    newest = read('data/refresh.json')['facts']['all']['last']
    ends = [plus(newest, -7 * k) for k in range(n, -1, -1)]
    every = matches(plus(ends[0], -400))
    (OUT).mkdir(parents=True, exist_ok=True)
    qs = sorted({quarter(m['start']) for m in every if m['end'] > plus(ends[0], -7)})
    W = championship(every, [plus(ends[0], -7), *ends[:-1]])
    W[newest] = read('data/wtc/live.json')['say']['final']
    (OUT / 'after.json').write_text(json.dumps(dict(made=str(today), says='Odds for weeks before The Ledger began. Each quarter uses only matches from before it, but all of this was worked out on the day it was made.',
                                                    matches={q: replayed(q) for q in qs}, final=W), ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')
    B, w = innings()
    who = People()
    for to in ends:
        d = make(every, B, w, who, to, plus(to, -6), issues(), today, after=True, wtc=dict(was=W[plus(to, -7)], now=W[to]))
        if to == newest:                                             # the first real issue: its odds are marked, the paper isn't
            d.pop('after')
            d['notes'].append('This is the first issue. Our odds for these matches weren’t frozen beforehand, so they are marked.')
        save(d)
        show(d)


if __name__ == '__main__':
    now = datetime.date.today()
    past(int(sys.argv[2]), now) if sys.argv[1] == 'past' else weekly(now)
