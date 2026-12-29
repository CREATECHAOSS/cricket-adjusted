"""Reads every sentence of One Hundred and Fifty back and counts it again: python -m unittest discover -s scripts -p test_one_fifty.py

It shares no code with one_fifty.py. Scorecards come straight from the Kaggle tables to March 2024 and from Cricsheet's balls after that. A sentence it can't read
is a failure."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
import zipfile

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import packed  # noqa: E402
import put_right  # noqa: E402

D = ROOT / 'data'
N = r'([\d,]+(?:\.\d+)?)'
WORDS = 'no one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen'.split()
f = lambda s: float(s.replace(',', ''))
nice = lambda s: s.replace("'", '’')
date = lambda s: pd.to_datetime(s, format='%d %B %Y').strftime('%Y-%m-%d')


def raw():
    if os.environ.get('CRICKET_RAW'):
        return Path(os.environ['CRICKET_RAW'])
    g = subprocess.run(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return Path(g).parent / 'raw'


def cards():
    """matches (one row each), outs (one row a wicket), and each man's match with bat and with ball."""
    z = zipfile.ZipFile(D / 'baselines/kaggle_tests.zip')
    M, B, W, P = (pd.read_csv(z.open(f'{n}.csv')) for n in ('test_Matches_Data', 'test_Batting_Card', 'test_Bowling_Card', 'players_info'))
    M = M.rename(columns={'Match ID': 'id', 'Match Start Date': 'date', 'Team1 Name': 'a', 'Team2 Name': 'b', 'Match Result Text': 'result', 'Match Venue (Stadium)': 'ground', 'Match Venue (City)': 'city'})
    sums = pd.concat([M[['id', 'a']].assign(n=pd.to_numeric(M[f'Innings{i} Team1 Runs Scored']), i=i).rename(columns={'a': 't'}) for i in (1, 2)]
                     + [M[['id', 'b']].assign(n=pd.to_numeric(M[f'Innings{i} Team2 Runs Scored']), i=i).rename(columns={'b': 't'}) for i in (1, 2)]).dropna()
    M['balls'] = M.id.map(W.groupby('Match ID').balls.sum())
    faced = B.assign(d=B['Match ID'].map(M.set_index('id').date)).pipe(lambda x: (x[x.d < '1950'].balls.notna().mean(), x[x.d >= '2000'].balls.notna().mean()))
    outs = B[B.isOut.astype(str) == 'True'][['Match ID', 'wicketType']].set_axis(['id', 'how'], axis=1)
    # after the tables end: Cricsheet, ball by ball
    box = packed.load(D / 'tests/hist_tests_box.json')
    late = {(m[0], frozenset((box['teams'][m[2]], box['teams'][m[3]]))): m for m in box['matches'] if m[0] > M.date.max() and m[9] == 'C'}
    more, mo, ms = [], [], []
    with zipfile.ZipFile(raw() / 'tests_json.zip') as c:
        for name in c.namelist():
            t = c.read(name) if name.endswith('.json') else b''
            if not re.search(rb'"dates":\s*\[\s*"202[4-9]|"dates":\s*\[\s*"20[3-9]', t):
                continue
            j = json.loads(t)
            m = late.pop((j['info']['dates'][0], frozenset(j['info']['teams'])), None)
            if m is None:
                continue
            legal = 0
            for i in j['innings']:
                balls = [b for o in i.get('overs', []) for b in o['deliveries']]
                legal += sum(1 for b in balls if 'wides' not in b.get('extras', {}) and 'noballs' not in b.get('extras', {}))
                ms.append((name, i['team'], sum(b['runs']['total'] for b in balls)))
                mo += [(name, w['kind']) for b in balls for w in b.get('wickets', []) if 'not out' not in w['kind'] and w['kind'] != 'retired hurt']
            more.append(dict(id=name, date=m[0], a=box['teams'][m[2]], b=box['teams'][m[3]], result=m[8], ground=m[4], city=m[5], balls=legal))
    assert not late, late
    M = pd.concat([M[['id', 'date', 'a', 'b', 'result', 'ground', 'city', 'balls']], pd.DataFrame(more)], ignore_index=True).sort_values('date', kind='stable').reset_index(drop=True)
    sums = pd.concat([sums, pd.DataFrame(ms, columns=['id', 't', 'n'])])
    outs = pd.concat([outs, pd.DataFrame(mo, columns=['id', 'how'])])
    M['runs'], M['wk'] = M.id.map(sums.groupby('id').n.sum()), M.id.map(outs.groupby('id').size())
    M['bowled'], M['caught'] = (M.id.map(outs[outs.how.isin(h)].groupby('id').size()).fillna(0) for h in (['bowled'], ['caught', 'caught and bowled']))
    M['y'] = M.date.str[:4].astype(int)
    M['d'] = (M.y // 10 * 10).clip(lower=1880)
    M['won'] = M.result.str.extract(r'^(.+?) won')[0]
    # men: the Kaggle cards by hand to the last table, the site's box after it
    names, info = P.set_index('player_id').player_name, M.set_index('id')
    key = {(r.date, frozenset((r.a, r.b))): r.id for r in M.itertuples()}
    ours = {i: key[m[0], frozenset((box['teams'][m[2]], box['teams'][m[3]]))] for i, m in enumerate(box['matches'])}
    men = []
    for kind in ('bat', 'bowl'):
        x = pd.DataFrame(box[kind], columns=box[f'{kind}_cols'])
        x['id'], x['who'], x['side'] = x.m.map(ours), x.p.map(dict(enumerate(box['players']))), x.t.map(dict(enumerate(box['teams'])))
        men.append(x.assign(y=x.id.map(info.y), d=x.id.map(info.d), date=x.id.map(info.date)))
    # the box itself against the tables
    extra = pd.DataFrame([dict(id=int(r['match']), runs=r['runs']) for r in put_right.cards('TEST')]).groupby('id').runs.sum()      # men who came in for others, whom the cards leave out
    k = B.assign(r=pd.to_numeric(B.runs)).groupby('Match ID').r.sum()
    k = k.add(extra, fill_value=0).loc[k.index]
    mine = men[0].groupby('id').runs.sum()
    assert (k - mine.reindex(k.index)).abs().max() < 1, (k - mine.reindex(k.index)).abs().sort_values().tail(3)
    k = W.groupby('Match ID')[['balls', 'conceded', 'wickets']].sum()
    mine = men[1].groupby('id')[['balls', 'conc', 'wkts']].sum().reindex(k.index)
    assert abs(k.to_numpy() - mine.to_numpy()).max() < 1
    return M, sums, *men, faced


class OneFifty(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = json.loads((D / 'one-fifty/page.json').read_text(encoding='utf-8'))
        cls.counted = (raw() / 'tests_json.zip').exists()
        if not cls.counted:
            return
        cls.M, cls.S, cls.bat, cls.bowl, cls.faced = cards()
        for x in (cls.bat, cls.bowl):
            x['who'] = x.who.map(nice)
        M = cls.M
        g = M.groupby('d')
        T = pd.concat([M.assign(t=M.a), M.assign(t=M.b)])
        T = T[T.t != 'ICC World XI']
        cls.T = T
        cls.share = T.assign(w=T.won == T.t).groupby(['d', 't']).w.agg(['sum', 'count'])
        s = cls.share[cls.share['count'] >= 10]
        cls.top = (100 * s['sum'] / s['count']).sort_values(kind='stable').groupby('d').tail(1).reset_index('t').sort_index()
        b = cls.bat.groupby(['d', 'who', 'side'])[['runs', 'outs', 'inns']].sum().reset_index()
        cls.men, cls.usual = b, b.groupby('d').runs.sum() / b.groupby('d').outs.sum()
        ok = b[(b.inns >= 20) & ((b.d < 1950) | (b.inns >= 30)) & (b.outs > 0)].assign(a=lambda x: x.runs / x.outs).sort_values('a').groupby('d').tail(1).set_index('d').sort_index()
        cls.best = ok
        cls.fig = pd.DataFrame(dict(price=g.runs.sum() / g.wk.sum(), speed=6 * g.runs.sum() / g.balls.sum(), draw=100 * g.result.apply(lambda r: r.str.contains('drawn').mean()), length=g.balls.mean() / 6,
                                    bowled=100 * g.bowled.sum() / g.wk.sum(), nations=T.groupby('d').t.nunique(), rule=cls.top.iloc[:, -1], peak=ok.a / cls.usual))
        cls.caught = 100 * g.caught.sum() / g.wk.sum()

    def setUp(self):
        if not self.counted and self._testMethodName != 'test_the_links':      # the links need only the site's own files
            self.skipTest("needs Cricsheet's Tests: run here and in the weekly refresh, not on a pull request")

    def near(self, said, true, places, why=''):
        self.assertAlmostEqual(f(said) if isinstance(said, str) else said, true, delta=.5 * 10 ** -places + 1e-6, msg=why)

    def test_the_chart(self):
        p, M = self.page, self.M
        self.assertEqual((p['tests'], p['last']), (len(M), M.date.max()))
        self.assertEqual(M.date.min(), '1877-03-15')
        self.assertEqual([c['d'] for c in p['chapters']], list(self.fig.index))
        self.assertEqual(p['years'], [[int(y), int(n)] for y, n in M.groupby('y').size().items()])
        g = M.groupby('y')
        year = dict(price=g.runs.sum() / g.wk.sum(), speed=6 * g.runs.sum() / g.balls.sum(), draw=100 * g.result.apply(lambda r: r.str.contains('drawn').mean()), length=g.balls.mean() / 6,
                    bowled=100 * g.bowled.sum() / g.wk.sum(), nations=self.T.groupby('y').t.nunique())
        for c, m in p['measures'].items():
            for v, t in zip(m['decades'], self.fig[c], strict=True):
                self.near(v, t, 3, c)
            for y, v in m['years']:
                self.near(v, year[c][y], 2, (c, y))
            if m['who']:
                self.assertEqual(m['who'], list(self.top.t if c == 'rule' else self.best.who))
        for a, b in zip(p['faced'], self.faced):
            self.near(a, 100 * b, 0)

    def test_which_measure_leads(self):
        step = self.fig.diff().iloc[1:]
        z = (step / step.std(ddof=0)).abs()
        rest = self.fig.iloc[1:]
        before = ((self.fig.iloc[0] - rest.mean()) / rest.std(ddof=0)).abs().idxmax()
        self.assertEqual(self.page['chapters'][0]['about'], before)
        for c in self.page['chapters'][1:]:
            before = z.loc[c['d']].drop(before).idxmax()
            self.assertEqual(c['about'], before, c['d'])

    def test_what_changed(self):
        debut = self.T.groupby('t').y.min()
        for a, c in zip([None, *self.page['chapters']], self.page['chapters']):
            d, s, k, F = c['d'], c['say'], c['about'], self.fig
            p = a and a['d']
            then = '' if a is None else ' Before 1890' if p == 1880 else f' In the {p}s'
            with self.subTest(d=d, say=s):
                self.assertEqual((c['tests'], c['sides']), (int((self.M.d == d).sum()), int(F.nations[d])))
                up = a is None or F[k][d] > F[k][p]
                if k in ('price', 'speed', 'draw', 'length'):
                    one = {'price': f'Each wicket cost {N} runs on average\\.', 'speed': f'For every six balls, sides made {N} runs\\.', 'draw': f'Of every 100 Tests, {N} were drawn\\.',
                           'length': f'A Test lasted {N} overs on average, counting six balls to an over\\.'}[k]
                    dp = 1 if k in ('price', 'speed') else 0
                    m = re.fullmatch(one + (f'{then} it was {N}\\.' if a else r' No decade since has been so low\.'), s)
                    self.near(m[1], F[k][d], dp)
                    if a:
                        self.near(m[2], F[k][p], dp)
                        self.assertNotEqual(m[1], m[2])
                    else:
                        self.assertEqual(F[k].idxmin(), d)
                    heads = {'price': ('Wickets got cheaper', 'Wickets cost more'), 'speed': ('Runs came slower', 'Runs came faster'), 'draw': ('More Tests had a winner', 'More Tests had no winner'),
                             'length': ('Tests got shorter', 'Tests got longer')}
                    self.assertEqual(c['head'], heads[k][int(up)] if a else 'Wickets were cheap')
                elif k == 'bowled':
                    m = re.fullmatch(f'Of every 100 wickets, {N} were bowled and {N} were caught\\.{then} it was {N} and {N}\\.', s)
                    for x, t in zip(m.groups(), (F.bowled[d], self.caught[d], F.bowled[p], self.caught[p])):
                        self.near(x, t, 0)
                    self.assertEqual(c['head'], 'More men were bowled' if up else 'Fewer men were bowled')
                elif k == 'nations':
                    now, was = (set(self.T[self.T.d == x].t) for x in (d, p))
                    m = re.fullmatch(rf'(\w+) sides played Tests\.{then} it was (\w+)\.(?: (.+?) played for the first time\.)?(?: (.+?) came back\.)?(?: (.+?) didn’t play\.)?', s)
                    names = lambda x: set(re.split(', | and ', x)) if x else set()
                    self.assertEqual((m[1].lower(), m[2]), (WORDS[len(now)], WORDS[len(was)]))
                    new = {t for t in now if max(debut[t] // 10 * 10, 1880) == d}
                    self.assertEqual((names(m[3]), names(m[4]), names(m[5])), (new, now - was - new, was - now))
                    self.assertEqual(c['head'], 'The game grew' if up else 'The game shrank')
                elif k == 'rule':
                    m = re.fullmatch(rf'(.+) won (\d+) of their (\d+) Tests, (\d+) in every 100\.{then} (?:(they won)|the best was (.+), with) (\d+)\.', s)
                    t, q = self.top.t[d], self.top.t[p]
                    self.assertEqual((m[1], int(m[2]), int(m[3]), m[6] or t), (t, *self.share.loc[d, t], q))
                    self.near(m[4], F.rule[d], 0), self.near(m[7], F.rule[p], 0)
                    self.assertEqual(c['head'], f'{t} ruled' if up else 'Nobody ruled')
                else:
                    m = re.fullmatch(f'(.+?) averaged {N}\\. All batters together averaged {N}, so he made {N} times as many\\.{then} the best, (.+), made {N} times as many\\.', s)
                    who = self.best.who
                    self.assertEqual((m[1], m[5]), ('He' if up else who[d], who[p]))
                    self.near(m[2], self.best.a[d], 1), self.near(m[3], self.usual[d], 1), self.near(m[4], F.peak[d], 1), self.near(m[6], F.peak[p], 1)
                    self.assertEqual(c['head'], f'{who[d]} stood above the rest' if up else 'Nobody stood so far above the rest')
                if k != 'rule':
                    m = re.fullmatch(r'(.+) won the largest share, (\d+) of their (\d+) Tests\.', c['ruled'])
                    self.assertEqual((m[1], int(m[2]), int(m[3])), (self.top.t[d], *self.share.loc[d, self.top.t[d]]))

    def test_the_matches(self):
        M = self.M
        by = M.result.str.extract(r' won by (\d+) (run|wicket)')
        gap = (by[0].astype(float) * (1 + 4 * (by[1] == 'wicket'))).where(~M.result.str.contains('tied', case=False), 0) + .5 * (by[1] == 'wicket')
        for c in self.page['chapters']:
            x = c['match']
            with self.subTest(d=c['d'], x=x):
                m = re.fullmatch(r'(The closest finish of the decade\.|One of only (\w+) ties in all Tests\.) It began on (.+?) at (.+?)\. By our count (.+) of (.+?) did most: he (.+)\.', x['say'])
                r = M[(M.date == date(m[3])) & (M.a.map(nice).map(x['head'].__contains__)) & (M.b.map(nice).map(x['head'].__contains__))].iloc[0]
                self.assertEqual(gap[r.name], gap[(M.d == c['d']) & gap.notna()].min())
                self.assertEqual(m[4], nice(r.ground if not isinstance(r.city, str) or not r.city or r.city in r.ground else f'{r.ground}, {r.city}'))
                if m[2]:
                    self.assertEqual((int(M.result.str.contains('tied', case=False).sum()), x['head']), (WORDS.index(m[2]), f'{r.a} and {r.b} tied'))
                else:
                    self.assertEqual(x['head'], f'{r.won} beat {r.b if r.won == r.a else r.a} by {r.result.split(" won by ")[1]}')
                b, w = (t[t.id == r.id].set_index('who') for t in (self.bat, self.bowl))
                did = b.imp.fillna(0).add(w.imp.fillna(0), fill_value=0)
                self.assertEqual(did.idxmax(), m[5])
                self.assertIn(m[6], (b if m[5] in b.index else w).loc[[m[5]]].side.tolist())
                for verb, fig in re.findall(r'(made|took) (.+?)(?= and took|$)', m[7]):
                    self.assertEqual(fig, (b.sc if verb == 'made' else w.fig)[m[5]].replace(' & ', ' and '))

    def test_the_men(self):
        y, w = packed.load(D / 'wins/years.json'), packed.load(D / 'wins/players.json')
        rows = [(nice(p[1]), max(r[0] // 10 * 10, 1880), r[1], r[y['cols'].index('bat')] + r[y['cols'].index('bowl')]) for p, v in zip(w['players'], y['players']) for r in v.get('TEST', [])]
        W = pd.DataFrame(rows, columns=['who', 'd', 'n', 'x']).groupby(['d', 'who'])[['n', 'x']].sum()
        seen = {}
        for c in self.page['chapters']:
            d, who, s = c['d'], c['man']['head'], c['man']['say']
            with self.subTest(d=d, s=s):
                m = re.fullmatch(rf'By our count he won (.+?) about {N} more Tests than a stand-in would have, in (\d+) played\. (?:Nobody did more in these years\.|Only (.+) did more\.) He (.+?)\.(?: That average was {N} times everybody’s together\.)?', s)
                me = W.loc[(d, who)]
                self.near(m[2], me.x, 1)
                self.assertEqual(int(m[3]), me.n)
                above = set(W.loc[d][W.loc[d].x > me.x].index)
                said = {}
                for a in re.split(r' and (?=[A-Z])', m[4] or ''):
                    if a:
                        k = re.fullmatch(r'(.+?), (?:our man of the (\d+)s|whose (number) is here too),', a)
                        said[k[1]] = k[2] or k[3]
                self.assertEqual(set(said), above)
                for a, why in said.items():
                    self.assertTrue(a in c['number']['say'] if why == 'number' else seen[a] == int(why))
                self.assertNotIn(who, seen)
                self.assertNotIn(who, c['number']['say'])
                seen[who] = d
                b, w_ = (t[(t.d == d) & (t.who == who) & (t.side == m[1])] for t in (self.bat, self.bowl))
                for part in m[5].split(' and '):
                    if part.startswith('made'):
                        k = re.fullmatch(f'made {N} runs at {N}', part)
                        self.assertEqual(f(k[1]), b.runs.sum()), self.near(k[2], b.runs.sum() / b.outs.sum(), 1)
                    else:
                        k = re.fullmatch(f'took {N} wickets? at {N}', part)
                        self.assertEqual(f(k[1]), w_.wkts.sum()), self.near(k[2], w_.conc.sum() / w_.wkts.sum(), 1)
                self.assertEqual(bool(m[6]), who == self.best.who[d] and c['about'] != 'peak')
                if m[6]:
                    self.near(m[6], self.fig.peak[d], 1)

    def test_the_numbers(self):
        """Each record is looked for afresh: it must be there, in that year, and be the most (or least) there is."""
        M, S, bat, bowl = self.M, self.S, self.bat, self.bowl
        info = M.set_index('id')
        S = S.assign(y=S.id.map(info.y), a=S.id.map(info.a), b=S.id.map(info.b))
        best = lambda sc: max(int(re.sub(r'\D', '', q) or 0) for q in str(sc).split('&'))
        bat = bat.assign(top=bat.sc.map(best), o=[info.b[i] if s == info.a[i] else info.a[i] for i, s in zip(bat.id, bat.side)])
        bowl = bowl.assign(o=[info.b[i] if s == info.a[i] else info.a[i] for i, s in zip(bowl.id, bowl.side)])
        first = pd.concat([bat[['who', 'p', 'date']], bowl[['who', 'p', 'date']]]).groupby('p').date.min()
        r = M[M.won.notna()].assign(lost=lambda x: x.b.where(x.won == x.a, x.a))
        runs_by = r.result.str.extract(r'won by (\d+) runs?$')[0].astype(float)
        inns_by = r.result.str.extract(r'innings and (\d+) runs?$')[0].astype(float)
        career = pd.DataFrame(dict(runs=bat.groupby('p').runs.sum(), outs=bat.groupby('p').outs.sum(), inns=bat.groupby('p').inns.sum(), wk=bowl.groupby('p').wkts.sum(), conc=bowl.groupby('p').conc.sum()))
        career['y'] = pd.concat([bat[['p', 'y']], bowl[['p', 'y']]]).groupby('p').y.max()
        career['who'] = pd.concat([bat[['p', 'who']], bowl[['p', 'who']]]).groupby('p').who.first()

        def feat(t, col, m, low=False):
            who, n, side, o, y = m
            x = t.loc[t[col].idxmin() if low else t[col].idxmax()]
            self.assertEqual((x.who, x[col], x.side, x.o, x.y), (who, f(n), side, o, int(y)))
            return n, int(y)

        def defended(m):
            y, w = int(m[2]), m[3]
            sm = S.groupby(['id', 't']).n.agg(['sum', 'count', 'first'])
            x = [(int(sm.loc[(q.id, q.won), 'sum'] - sm.loc[(q.id, q.lost), 'first'] + 1), q.y, q.won, q.lost) for q in r[runs_by.notna()].itertuples() if sm.loc[(q.id, q.won), 'count'] == 2 == sm.loc[(q.id, q.lost), 'count']]
            self.assertEqual(min(x), (int(m[1]), y, w, m[0]))
            return m[1], y

        def one(cond, col, m, low=False):
            x = r.assign(v=cond)
            x = x.loc[x.v.idxmin() if low else x.v.idxmax()]
            self.assertEqual((x.won, x.lost, x.y), (m[0], m[1], int(m[-1])))
            return f'{int(x.v):,}', x.y

        def streak(ok, m):
            top = {}
            for t, g in self.T.sort_values('date', kind='stable').groupby('t'):
                run = []
                for q in g.itertuples():
                    run = run + [q.date] if ok(q, t) else []
                    top[t] = max(top.get(t, []), run, key=len)
            t = max(top, key=lambda t: len(top[t]))
            mon = lambda s: pd.to_datetime(s).strftime('%B %Y')
            self.assertEqual((t, len(top[t]), mon(top[t][0]), mon(top[t][-1])), (m[0], int(m[1]), m[2], m[3]))
            self.assertEqual(sum(len(v) == len(top[t]) for v in top.values()), 1)
            return m[1], int(m[3][-4:])

        def series(m, t, col):
            who, n, o, y = m
            x = t[(t.who == who) & (t.o == o) & t.y.between(int(y) - 1, int(y))]
            self.assertEqual(x[col].sum(), int(n))
            self.assertEqual(x.y.max(), int(y))
            return n, int(y)

        def average(m):
            x = career[(career.inns >= 20) & (career.outs > 0)].assign(a=lambda x: x.runs / x.outs).nlargest(2, 'a')
            self.assertEqual((x.who.iloc[0], x.y.iloc[0], f'{x.a.iloc[1]:.2f}'), (m[0], int(m[1]), m[2]))
            return f'{x.a.iloc[0]:.2f}', x.y.iloc[0]

        def bowling(m):
            x = career[career.wk >= 50].assign(a=lambda x: x.conc / x.wk).nsmallest(1, 'a').iloc[0]
            self.assertEqual((x.who, x.y), (m[0], int(m[1])))
            return f'{x.a:.2f}', x.y

        def tight(m):
            x = bowl[bowl.balls >= 180].assign(e=lambda x: x.conc / x.balls).nsmallest(1, 'e').iloc[0]
            self.assertEqual((x.who, x.balls, x.conc, x.side, x.o, x.y), (m[0], int(m[1]), int(m[2]), m[3], m[4], int(m[5])))
            return m[2], x.y

        def most(col, m):
            x = career.loc[career[col].idxmax()]
            self.assertEqual((x.who, x[col], x.y), (m[0], f(m[1]), int(m[2])))
            return m[1], x.y

        def longest(m):
            x = M.loc[M.balls.idxmax()]
            self.assertEqual((x.a, x.b, x.y), (m[0], m[1], int(m[2])))
            return f'{int(x.balls):,}', x.y

        def total(m):
            x = S.reset_index().loc[lambda x: [x.n.idxmax()]].iloc[0]
            self.assertEqual((x.t, x.n, x.y), (m[0], int(m[1]), int(m[3])))
            return m[1], x.y
        new = bat[bat.date == bat.p.map(first)]
        kinds = [
            (r'(.+) needed (\d+) to win in (\d+), and (.+) got them out\. Nobody has won a Test with fewer runs to defend\.', defended),
            (r'(.+) beat (.+) by (\d+) runs in (\d+)\. Nobody has won by more runs\.', lambda m: one(runs_by.where(~r.result.str.contains('innings')), 'runs', m)),
            (r'(.+) beat (.+) by an innings and (\d+) runs in (\d+)\. No win by an innings has been bigger\.', lambda m: one(inns_by, 'inns', m)),
            (r'Balls in one Test: (.+) beat (.+) in (\d+)\. No Test with a winner has been shorter\.', lambda m: one(r.balls, 'balls', m, True)),
            (r'Balls in one Test: (.+) against (.+) in (\d+)\. No other Test has been so long\.', longest),
            (r'(.+) made (\d+) in one innings against (.+) in (\d+), the highest total in Tests\.', total),
            (r'(.+) went (\d+) Tests without losing one, from (.+) to (.+)\. Nobody has gone longer\.', lambda m: streak(lambda q, t: not isinstance(q.won, str) or q.won == t, m)),
            (r'(.+) drew (\d+) Tests in a row, from (.+) to (.+)\. Nobody else has drawn so many\.', lambda m: streak(lambda q, t: 'drawn' in q.result, m)),
            (r'(.+) made (\d+) in one innings for (.+) against (.+) in (\d+)\. Nobody has made more\.', lambda m: feat(bat, 'top', m)),
            (r'(.+) made (\d+) runs in one Test for (.+) against (.+) in (\d+)\. Nobody has made more\.', lambda m: feat(bat, 'runs', m)),
            (r'(.+) made (\d+) in his first Test, for (.+) against (.+) in (\d+)\. Nobody has made a higher score in his first\.', lambda m: feat(new, 'top', m)),
            (r'(.+) took (\d+) wickets in one Test for (.+) against (.+) in (\d+)\. There are only 20 to take, and nobody has had more\.', lambda m: feat(bowl, 'wkts', m)),
            (r'(.+) bowled (\d+) balls for (\d+) runs, for (.+) against (.+) in (\d+)\. Nobody who bowled 180 balls in a Test has been so hard to score from\.', tight),
            (r'(.+) made ([\d,]+) Test runs, the last in (\d+)\. Nobody has made more\.', lambda m: most('runs', m)),
            (r'(.+) took ([\d,]+) Test wickets, the last in (\d+)\. Nobody has taken more\.', lambda m: most('wk', m)),
            (r'(.+)’s average when he finished in (\d+)\. Of men with 20 innings, nobody else has got past ([\d.]+)\.', average),
            (r'Runs (.+) gave away for each wicket, up to his last Test in (\d+)\. Of men with 50 wickets, nobody has given fewer\.', bowling),
            (r'(.+) took (\d+) wickets in one series against (.+), which ended in (\d+)\. Nobody has had more in a series\.', lambda m: series(m, bowl, 'wkts')),
            (r'(.+) made (\d+) runs in one series against (.+), which ended in (\d+)\. Nobody has had more in a series\.', lambda m: series(m, bat, 'runs'))]
        for c in self.page['chapters']:
            x = c['number']
            with self.subTest(d=c['d'], say=x['say']):
                hit = [(m, fn) for k, fn in kinds if (m := re.fullmatch(k, x['say']))]
                self.assertEqual(len(hit), 1, 'a sentence nobody can read')
                m, fn = hit[0]
                v, y = fn(m.groups())
                self.assertEqual((v.replace(',', ''), max(int(y) // 10 * 10, 1880)), (x['head'].replace(',', ''), c['d']))

    def test_the_look_ahead(self):
        n, r, c = self.page['next'], packed.load(D / 'records/records.json'), packed.load(D / 'records/check.json')
        if n is None:
            return
        k = next(k for k in r['formats']['test']['records'] if k['key'] == 'runs')
        self.assertTrue(n['passed'] and c['passed'] and all(c['rules']))
        self.assertEqual((n['value'], n['who'], n['by'], n['man']), (k['value'], k['who'], r['end'][0], k['next'][0]['men'][0][0]))
        self.near(n['p'], 100 * k['next'][0]['p'], 0)
        self.assertEqual((n['asked'], n['fell'], n['said']), (c['n'], c['fell'], round(c['said'])))
        late = [q for q in c['rows'] if q['fmt'] == 'test' and q['cut'] == 2016]
        self.assertEqual(n['late'], [round(sum(q['gen'][0] for q in late)), sum(q['fell'] for q in late)])
        self.assertEqual(n['value'], self.bat[self.bat.who == n['who']].runs.sum())
        self.assertEqual(n['now'], self.bat[self.bat.who == n['man']].runs.sum())

    def test_the_links(self):
        men = {r[1]: nice(r[0]) for r in json.loads((D / 'player/index.json').read_text(encoding='utf-8'))}
        grounds = {g['id'] for g in packed.load(D / 'globe/globe.json')['grounds']}
        great = {r[1]: r[2] for r in packed.load(D / 'greatest-matches/index.json')['rows']}
        for c in self.page['chapters']:
            for k in ('match', 'man', 'number'):
                to, words = c[k]['link']
                with self.subTest(d=c['d'], to=to):
                    self.assertTrue((ROOT / to.split('#')[0].split('?')[0] / 'index.html').exists())
                    if to.startswith('player/'):
                        who = men[to.split('#')[1]]
                        self.assertEqual(words, f'{who}’s Player File')
                        self.assertIn(who, c[k]['head'] + c[k]['say'])
                    elif '#' in to:
                        self.assertIn(to.split('#')[1], grounds)
                    elif '?m=' in to:
                        self.assertIn(f'It began on {pd.to_datetime(great[to.split("=")[1]]).strftime("%d %B %Y").lstrip("0")} at', c[k]['say'])


if __name__ == '__main__':
    unittest.main()
