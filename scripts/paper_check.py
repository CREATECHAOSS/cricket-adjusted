"""Look every figure of The Monday Paper up again, by another road than the one that wrote it.

    python scripts/heavy.py scripts/paper_check.py          # an issue just written: what the refresh runs. Any figure not found at its source stops the paper
    python scripts/heavy.py scripts/paper_check.py all      # every issue. True on the day they were made; later the pages have moved on

Nothing here comes from paper.py. Results are read from Cricsheet's own files, everything else from the data file behind the page a story links to.
Each story is told again as a list of what it may say: the names, and each number in the form it's printed in. A number in the story that isn't
on the list, or a man or side that shouldn't be there, is an error.
"""
import datetime
import json
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import packed  # noqa: E402
ROOT = HERE.parent
read = lambda f: packed.loads((ROOT / f).read_text(encoding='utf-8'))
NUMBER = re.compile(r'\d[\d,]*(?:\.\d+)?')
FIXED = ['T20 international', 'T20Is', 'T20I', 'T20s', 'T20', 'SA20', '30 or more internationals', 'June 2027', '1 January', '28 December 2026', 'hold 8 in 10', 'overs 7 to 15', 'every 100', 'in 100', 'times in 100']


def info(ident):
    from every_ball import FILES, root
    c, m = ident.split('-')
    with zipfile.ZipFile(root() / FILES.get(c, f'leagues/{c.lower()}_male_json.zip')) as z:
        return json.loads(z.read(f'{m}.json'))


def percent(p):
    v = round(100 * p)
    return '1' if v < 1 else '99' if v > 99 else str(v)


def numbers(s, names):
    """Every number a story prints, once the names in it and the fixed words are taken away."""
    out = []
    for t in [s['head'], *s['text'], *(' '.join(map(str, r)) for r in s.get('moves', [])), *(' '.join(map(str, r[1:])) for r in s.get('rows', []))]:
        for n in sorted([*names, *(f for f in FIXED if s['key'] == 'records' or f != '28 December 2026')], key=len, reverse=True):
            t = re.sub(rf'(?<!\d){re.escape(n)}', ' ', t)                 # not the ‘1 January’ in 31 January
        out += [x.rstrip(',') for x in NUMBER.findall(t)]
    return out


def dates(i):
    return {str(int(d[8:])) for d in (i['dates'][0], i['dates'][-1])}


def by(i):
    return {str(v) for v in i.get('outcome', {}).get('by', {}).values()}


class Check:
    def __init__(self, d):
        self.d, self.cards, self.bad = d, {}, []
        self.on = {m: self.card(m) for m in d['matches']}
        self.want(d['matches'] and max(i['info']['dates'][-1] for i in self.on.values()) <= d['to'], 'a match ended after the issue')

    def card(self, m):
        if m not in self.cards:
            self.cards[m] = info(m)
        return self.cards[m]

    def want(self, ok, why):
        if not ok:
            self.bad.append(why)

    def story(self, s):
        names, may = getattr(self, s['key'])(s)
        for n in numbers(s, names):
            self.want(n in may, f'{s["key"]}: {n} isn’t at the source. It may say {sorted(may)}')
        return self

    def lead(self, s):
        c = s['match']
        i, g = self.card(c)['info'], read('data/greatest-matches/index.json')
        rows = {r[1]: r for r in g['rows']}
        r = rows[c]
        self.want(all(rows[m][10] <= r[10] for m in self.on if m in rows), 'lead: another match swung more')
        big = read(f"data/greatest-matches/{c.split('-')[0]}-{i['dates'][0][:4]}.json")[c.split('-')[1]]['big'][:1]
        won = i['outcome'].get('winner')
        self.want(not won or s['head'].startswith(won), 'lead: the wrong winner')
        may = {f'{r[10] / 100:.1f}', percent(r[11] / 1000), percent(1 - r[11] / 1000), percent(r[12] / 1000), *dates(i), *by(i)}
        off = {}
        for m, c in self.on.items():
            if m not in rows and c['info']['outcome'].get('result') != 'no result':
                k = m.split('-')[0] if m.split('-')[0] in ('TEST', 'ODI', 'T20I') else 'league'
                off[k] = off.get(k, 0) + 1
        may |= {str(v) for v in off.values()}
        self.want(bool(off) == (' in the running.' in s['text'][-1]), 'lead: matches left out and not told of')
        for b in big:
            may |= {str(b[3] + b[4]), percent(b[7] / 100), percent(b[8] / 100)}
        return [*i['teams'], i['venue'].split(',')[0]], may

    def forecasts(self, s):
        """{(day, sides): row} from the marks, or from after.json for weeks The Ledger didn't cover."""
        out = {}
        late = read('data/paper/after.json')['matches']
        for m, c in self.on.items():
            i = c['info']
            q = f"{i['dates'][0][:4]}Q{(int(i['dates'][0][5:7]) - 1) // 3 + 1}"
            f = ROOT / f'data/ledger/marked/{q}-matches.json'
            rows = json.loads(f.read_text(encoding='utf-8'))['yes_no'] if f.exists() else late.get(q, []) if s.get('after') else []
            hit = [r for r in rows if r['when'] == i['dates'][0] and set(r['what'].split(' v ')) == set(i['teams'])]
            if len(hit) == 1:
                out[m] = hit[0]
                self.want(hit[0]['result'] == (f"{i['outcome']['winner']} won" if 'winner' in i['outcome'] else 'Drawn'), f'{m}: the forecast was marked by the wrong result')
            self.want(bool(s.get('after')) == (not f.exists()) or not hit, 'odds worked out afterwards must say so')
        return out

    def upset(self, s):
        got = self.forecasts(s)
        won = {m: r['said'] for m, r in got.items() if 'winner' in self.on[m]['info']['outcome']}
        low = min(won, key=lambda m: (won[m], m))
        i = self.on[low]['info']
        self.want(('match' not in s) == (won[low] >= .5) and s.get('match', low) == low, 'upset: a winner had a lower chance')
        self.want(s.get('after') is None or 'afterwards' in ' '.join(s['text']) or won[low] >= .5, 'upset: doesn’t say its odds came afterwards')
        return [*i['teams'], i['venue'].split(',')[0]], {percent(won[low]), str(len(won)), *dates(i), *by(i)}

    def marks(self, s):
        got = list(self.forecasts(s).values())
        may, names, right = set(), [], 0
        for r in got:
            top = max(c[0] for c in r['chances'])
            ok = max(r['chances'])[1]
            right += ok
            names += r['what'].split(' v ')
            for x in s['rows']:
                if x[1] == r['what'] and x[2] == r['result'] and x[3].split()[0] == percent(top) + '%':
                    self.want(x[0] == ok, f'marks: {x} is marked the wrong way')
        if got:
            self.want(s['head'] == f'Right {right}, wrong {len(got) - right}', f'marks: it was {right} right of {len(got)}')
        for x in s['rows']:
            self.want(any(x[1] == r['what'] and x[2] == r['result'] and x[3].split()[0].rstrip('%') == percent(max(r['chances'])[0]) for r in got), f'marks: {x} isn’t in the marks')
            may.add(x[3].split()[0].rstrip('%'))
        n = [sum(x[0] == k for x in s['rows']) for k in (0, 1)]
        self.want(n[0] >= min(n[1], len(got) - right), 'marks: fewer misses shown than hits')
        for e in read('data/ledger/ledger.json')['entries']:
            if e.get('settled') and e['kind'] != 'matches':
                may |= {f'{e["settled"]:,}', f'{e.get("held", 0):,}', f'{e.get("ranges", 0):,}'}
                names.append(e['title'])
        played = sum('winner' in c['info']['outcome'] or c['info']['outcome'].get('result') == 'draw' for c in self.on.values())
        return names, may | {str(right), str(len(got)), str(len(got) - right), str(played - len(got))}

    def final(self, s):
        live, late, d = read('data/wtc/live.json'), read('data/paper/after.json')['final'], self.d
        sides = live['C']['sides']
        now = dict(zip(sides, late[d['to']] if d['to'] in late else live['say']['final']))
        self.want([round(v, 4) for v in d['wtc']] == list(now.values()), 'final: the chances aren’t the page’s')
        before = str(datetime.date.fromisoformat(d['from']) - datetime.timedelta(1))
        old = late.get(before) or read(f'data/paper/{before}.json')['wtc']
        was = dict(zip(sides, old))
        for t, a, b in s['moves']:
            self.want(a.strip('%').split()[-1] == percent(was[t]) and b.strip('%').split()[-1] == percent(now[t]), f'final: {t} went from {was[t]} to {now[t]}')
        tests = [c['info'] for m, c in self.on.items() if m.startswith('TEST')]
        return sides, {percent(v) for v in (*was.values(), *now.values())} | set().union(*(by(i) for i in tests))

    def records(self, s):
        f, k, who = s['record']
        box = read({'test': 'data/tests/hist_tests_box.json', 'odi': 'data/white-ball/hist_odi_box.json', 't20i': 'data/white-ball/wb_ml_T20I.json', 'ipl': 'data/white-ball/wb_ml_IPL.json'}[f])
        c = {n: box['match_cols'].index(n) for n in ('date', 'year')}
        going = {(i['dates'][0], *sorted(i['teams'])) for i in GOING if i['dates'][0] <= self.d['to'] < i['dates'][-1]}
        t = [box['match_cols'].index(x) for x in ('t1', 't2')]
        gone = [m for m, r in enumerate(box['matches']) if r[c['date']] <= self.d['to'] and (r[0 if f in ('test', 'odi') else c['date']], *sorted(box['teams'][r[x]] for x in t)) not in going]
        old = {m for m in gone if box['matches'][m][c['date']] < self.d['from'] and not any(i['info']['dates'][0] == box['matches'][m][c['date']] and set(i['info']['teams']) == {box['teams'][box['matches'][m][x]] for x in t} for i in self.on.values())}
        gone, runs, wkts = set(gone), {}, {}
        for r in box['bat']:
            r = dict(zip(box['bat_cols'], r))
            if r['m'] in gone:
                for v in ([int(x.strip().rstrip('*')) for x in r['sc'].split('&') if x.strip().rstrip('*').isdigit()] if f == 'test' else [r['runs']]):
                    runs.setdefault(r['p'], []).append((r['m'], v))
        for r in box['bowl']:
            r = dict(zip(box['bowl_cols'], r))
            if r['m'] in gone:
                for v in ([int(x.split('/')[0]) for x in r['fig'].split(' & ')] if f == 'test' else [r['wkts']]):
                    wkts.setdefault(r['p'], []).append((r['m'], v))
        year = lambda x, on, test=lambda v: v: max((sum(test(v) for m, v in rows if m in on and box['matches'][m][c['year']] == y) for rows in x.values() for y in {box['matches'][m][c['year']] for m, _ in rows}), default=0)
        match = lambda x, on: max((sum(v for m, v in rows if m == q) for rows in x.values() for q in {m for m, _ in rows if m in on}), default=0)
        men = {*runs, *wkts}
        do = dict(runs=lambda p, on: sum(v for m, v in runs.get(p, []) if m in on), hundreds=lambda p, on: sum(v >= 100 for m, v in runs.get(p, []) if m in on), wickets=lambda p, on: sum(v for m, v in wkts.get(p, []) if m in on),
                  fifers=lambda p, on: sum(v >= 5 for m, v in wkts.get(p, []) if m in on), caps=lambda p, on: len({m for m, _ in runs.get(p, []) + wkts.get(p, []) if m in on}))
        may = set()
        if k in do:
            tally = sorted(((do[k](p, gone), p) for p in men), reverse=True)
            top, before = tally[0][0], max(do[k](p, old) for p in men)
            may |= {f'{top:,}', f'{before:,}'}
            mine = [p for p in men if box['players'][p] == who or box['players'][p].split()[-1] == who.split()[-1]]
            some = [(do[k](p, gone), do[k](p, gone) - do[k](p, old)) for p in mine]
            said = {x.rstrip(',') for x in NUMBER.findall(s['text'][0].split(who)[-1])}
            fit = [v for v in some if f'{v[0]:,}' in said or v[0] == top]
            self.want(fit, f'records: nobody called {who} has that many')
            for v, new in fit:
                may |= {f'{v:,}', f'{new:,}', f'{top - v:,}'}
        for z, x in ((runs, dict(score=lambda on: max(v for r in runs.values() for m, v in r if m in on), mruns=lambda on: match(runs, on), yruns=lambda on: year(runs, on), yhundreds=lambda on: year(runs, on, lambda v: v >= 100))),
                     (wkts, dict(spell=lambda on: max(v for r in wkts.values() for m, v in r if m in on), mwickets=lambda on: match(wkts, on), ywickets=lambda on: year(wkts, on)))):
            if s['head'].endswith('takes a record'):                           # several can fall at once
                for g in x.values():
                    may |= {f'{g(gone):,}', f'{g(old):,}'}
        if s['head'].endswith('takes a record'):
            for g in do.values():
                may |= {f'{max(g(p, gone) for p in men):,}', f'{max(g(p, old) for p in men):,}'}
        for r in read('data/records/records.json')['formats'][f]['records']:
            if r['key'] == k and who in (r.get('theirs') or {}):
                may.add(percent(r['theirs'][who]))
        return [], may

    def newcomer(self, s):
        d = read('data/scout/scout.json')
        name, side, rows = d['men'][s['man']]
        r = rows[-1] if not s.get('after') else next(r for r in rows if r[0] == int(self.d['to'][:4]))
        self.want(s.get('after') or s['man'] in d['today'], 'newcomer: not on today’s list')
        self.want(f' of {side} ' in s['text'][0], 'newcomer: the wrong side')
        runs, wkts, n = 0, 0, 0
        full = s['head']
        for m, c in self.on.items():
            i = c['info']
            if m.split('-')[0] not in ('TEST', 'ODI', 'T20I') or side not in i['teams']:
                continue
            who = [p for p in i['players'][side] if s['man'] == 'c:' + i['registry']['people'].get(p, '') or p == name or p.split()[-1] == name.split()[-1] and p[0] == name[0]]
            if who:
                a, b, on = tally(c, who[0])
                runs, wkts, n = runs + a, wkts + b, n + on
        self.want(n, f'newcomer: {full} isn’t on a scorecard')
        t = d['through']
        return [full], {str(runs), str(wkts), str(n), str(r[3]), str(r[4]), str(r[5]), str(int(t[8:])), t[:4], str(r[0])}

    def surprise(self, s):
        from every_ball import BOWLERS, GROUPS, root
        g = next(k for k, v in GROUPS.items() if s['match'].split('-')[0] in v)
        me, col = ('striker_id', 'runs') if s['what'] == 'bat' else ('bowler_id', 'kind')
        past, now = [], []
        first = self.card(s['match'])['info']['dates'][0]
        for c in GROUPS[g]:
            d = pd.read_parquet(root() / 'every_ball' / f'{c}.parquet', columns=['mid', 'date', 'inn', 'runs', 'extras', 'byes', 'wide', 'nb', 'kind'], filters=[(me, '==', s['man'])])
            for (m, _), x in d.groupby(['mid', 'inn']):
                v = int(x.runs.sum()) if col == 'runs' else int(x.kind.isin(BOWLERS).sum())
                if f'{c}-{m}' == s['match']:
                    now.append((v, int((~x.wide).sum()), int(sum(r + (e - b if w or n else 0) for r, e, b, w, n in zip(x.runs, x.extras, x.byes, x.wide, x.nb)))))
                elif x.date.iloc[0] < first and f'{c}-{m}' not in self.on:
                    past.append(v)
        v, balls, cost = max(now, key=lambda x: (f'{x[0]} for {x[2]}' in s['head'], x[0]))
        self.want(max(past) <= v and len(past) >= 10, 'surprise: he has done better before')
        i = self.card(s['match'])['info']
        mean = sum(past) / len(past)
        return [*i['teams'], i['venue'].split(',')[0]], {str(v), f'{len(past):,}', str(max(past)), *dates(i), *([str(balls), f'{mean:.0f}'] if col == 'runs' else [str(cost), f'{mean:.1f}'])}

    def odd(self, s):
        g, name, pid, end, place = s['fact']
        page = read('data/stat-machine/page.json')
        r = next(r for r in page['groups'][g]['rungs'] if r['name'] == name)
        m = r[end][place]
        self.want(read(f'data/stat-machine/men-{g}.json')['ids'][m['p']] == pid, 'odd: another man’s figure')
        self.want('higher' in s['text'][1] if end == 'most' else 'lower' in s['text'][1], 'odd: the wrong end of the list')
        here = any(pid in c['info']['registry']['people'].values() and any(p in {v for t in c['info']['players'].values() for v in t} for p, k in c['info']['registry']['people'].items() if k == pid) for c in self.on.values())
        self.want('He played this week' not in s['text'][2] or here, 'odd: he didn’t play')
        t = page['total']['through']
        return [], {f'{m["v"]:.0f}', f'{m["v"]:.1f}', f'{r["usual"]:.0f}', f'{r["usual"]:.1f}', str(int(t[8:])), t[:4]}

    def notes(self):
        """How many matches of each sort, and how many without a result."""
        n = {}
        for m in self.on:
            c = m.split('-')[0]
            k = {'TEST': 'Test', 'ODI': 'ODI', 'T20I': 'T20 international'}.get(c, 'T20 league match')
            n[k] = n.get(k, 0) + 1
        for k, v in n.items():
            self.want(re.search(rf'\b{v} {k}(s|es)?\b', self.d['notes'][0]), f'notes: {v} {k}')


def tally(c, name):
    """(runs, wickets to the bowler, 1 if he batted or bowled) from one scorecard, ball by ball."""
    runs = wkts = on = 0
    for inn in c['innings']:
        if not inn.get('super_over'):
            for o in inn.get('overs', []):
                for b in o['deliveries']:
                    if b['batter'] == name:
                        runs, on = runs + b['runs']['batter'], 1
                    if b['bowler'] == name:
                        on = 1
                        wkts += sum(w['kind'] in ('bowled', 'caught', 'lbw', 'stumped', 'hit wicket', 'caught and bowled') for w in b.get('wickets', []))
    return runs, wkts, on


GOING = []


def under_way(first):
    """Tests that began on or after `first`: one may still have been going on when an issue closed."""
    from every_ball import FILES, root
    d = pd.read_parquet(root() / 'every_ball' / 'TEST.parquet', columns=['mid', 'date'])
    with zipfile.ZipFile(root() / FILES['TEST']) as z:
        GOING[:] = [json.loads(z.read(f'{m}.json'))['info'] for m in d.mid[d.date >= first].unique()]


def check(d):
    c = Check(d)
    c.notes()
    for s in d['stories']:
        try:
            c.story(s)
        except Exception as e:                                     # a source that can't be read is a figure that can't be found
            c.bad.append(f'{s["key"]}: {type(e).__name__}: {e}')
    return c.bad


if __name__ == '__main__':
    every, wrong, new = read('data/paper/index.json')['issues'], 0, ROOT / '.refresh/paper/new'
    if sys.argv[1:] != ['all']:
        every = [e for e in every if new.exists() and e['id'] == new.read_text()]
        print('No new issue to look up' if not every else 'Looking up the new issue')
    for e in every:
        d = read(f'data/paper/{e["id"]}.json')
        under_way(str(datetime.date.fromisoformat(d['from']) - datetime.timedelta(10)))
        bad = check(d)
        wrong += len(bad)
        print(d['title'], 'every figure found at its source' if not bad else f'{len(bad)} wrong')
        for b in bad:
            print('   ', b)
    sys.exit(1 if wrong else 0)
