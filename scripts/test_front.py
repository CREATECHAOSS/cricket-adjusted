"""The front door: python -m unittest scripts.test_front   (or: python scripts/test_front.py)"""
import html, json, re, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import front, player_links  # noqa: E402

page = lambda p: (ROOT / p).read_text(encoding='utf-8')
data = lambda f: json.loads(page(f'data/{f}.json'))
words = lambda t: html.unescape(re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', t)))
BUILT = {p.parent.name for p in ROOT.glob('*/index.html')}


class Menu(unittest.TestCase):
    def test_every_page_is_listed_once_and_exists(self):
        self.assertEqual(set(front.PAGES) | {'nerds', 'player'}, BUILT)
        self.assertEqual(set(front.NEXT), set(front.PAGES) | {'player'})
        for k, (group, name, question, line, picture, alt, facts) in front.PAGES.items():
            self.assertIn(group, front.GROUPS)
            self.assertTrue(question.endswith('?') and len(question) < 52, question)
            self.assertTrue(not picture or (ROOT / picture).exists(), picture)
            self.assertNotIn(k, front.NEXT[k])
            self.assertTrue(set(front.NEXT[k]) <= set(front.PAGES))

    def test_every_page_has_the_whole_menu_and_marks_itself(self):
        for k in ['', *sorted(BUILT)]:
            t = page(f'{k}/index.html' if k else 'index.html')
            nav = re.search(r'<nav class="site-nav".*?</nav>', t, re.S)[0]
            up = '../' if k else './'
            self.assertEqual(set(re.findall(rf'href="{re.escape(up)}([\w-]+)/"', nav)), BUILT - set(front.UNDER), k)
            self.assertEqual(re.findall(r'href="[./]*([\w-]*)/?" aria-current', nav), [k] if k and k not in front.UNDER else [], k)
            self.assertEqual(nav.count('<details class="nav-more" name="menu"'), 5)
            self.assertEqual(nav.count(' data-on'), int(k in front.PAGES), k)
            self.assertLess(nav.index(f'{up}player/'), nav.index('<details'))
            self.assertTrue(all(t.count(f'<{x}') == t.count(f'</{x}>') for x in ('nav', 'details', 'summary')), k)
            if k in front.PAGES:
                self.assertEqual(t.count('class="next-q"'), 1, k)

    def test_pages_off_the_menu_are_linked_from_another(self):
        for k, home in front.UNDER.items():
            self.assertIn(f'href="../{k}/"', re.search(r'<main.*?class="next-q"', page(f'{home}/index.html'), re.S)[0])

    def test_no_menu_is_long(self):
        self.assertLessEqual(max(sum(p[0] == g and k not in front.UNDER for k, p in front.PAGES.items()) for g in front.GROUPS), 8)


class Results(unittest.TestCase):
    """The home page's numbers, worked out again here from the files behind each page, and against the page itself."""
    def setUp(self):
        self.home = words(page('index.html'))
        self.r = {r['page']: r for r in front.results()}

    def test_the_built_page_shows_them(self):
        for r in self.r.values():
            for k in ('q', 'big', 'what', 'range', 'line'):
                self.assertIn(r[k], self.home, 'run build.py')
            self.assertTrue(re.search(r'\d', r['big'] + r['what']) and re.search(r'Nine times in ten|Four times in five|Luck alone|no range|chance went', r['range']), r)

    def test_root(self):
        r, rec = self.r['careers'], next(x for x in data('careers/records')['records'] if x[:2] == ['test', 'World'])
        self.assertIn(f'{100 * rec[6][0][1]:.0f}%', r['big'])
        self.assertIn(f'{rec[3]:,}', r['what'])
        self.assertIn(r['big'], words(page('careers/index.html')))

    def test_most_wins_is_the_top_of_match_winners(self):
        js = ("const C = require('./assets/wins-core.js'), g = C.load(require('./assets/unpack.js')(require('./data/wins/players.json'))), r = C.board(g, {list: 'careers', view: 'ALL', w: 1})[0];"
              "console.log(JSON.stringify([r.m.name, r.wins, r.half]))")
        name, wins, half = json.loads(subprocess.run(['node', '-e', js], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True).stdout)
        r = self.r['wins']
        self.assertEqual((r['big'], name in r['what'], f'{wins - half:.0f} to {wins + half:.0f}' in r['range']), (f'{wins:.0f} wins', True, True))

    def test_the_greatest_side(self):
        s, r = data('sides/odi'), self.r['sides']
        self.assertEqual(r['big'], max(s['peak'], key=lambda t: s['peak'][t]['v']))
        self.assertTrue(re.search(r'\d+% to \d+%', r['range']))

    def test_the_rain_match(self):
        r = self.r['rain']
        m = [m for m in data('rain/rain')['matches'] if m['kind'] != 'stopped']
        worst = max(m, key=lambda m: abs(m['chance'] - m['before']))
        self.assertIn(worst['second'], r['what'])
        self.assertEqual(r['big'], f"{worst['target']}, not {worst['ours']}")

    def test_the_lost_tests(self):
        fell, rose = data('long-game/index')['fell']
        self.assertIn(f'{rose} of {fell}', self.r['long-game']['what'])
        self.assertEqual(self.r['long-game']['big'], f'1 in {fell / rose:.0f}')
        lo, hi = front.wilson(28, 406)
        self.assertTrue(.045 < lo < 28 / 406 < hi < .1)

    def test_the_made_up_stats(self):
        k = data('stat-machine/page')['total']
        self.assertEqual(self.r['stat-machine']['big'], f"{k['confirmed']} of {k['tried']:,}")


class Links(unittest.TestCase):
    def setUp(self):
        self.rows = data('players/links')

    def test_the_file_is_up_to_date(self):
        self.assertEqual(self.rows, json.loads(json.dumps(player_links.build())), 'run build.py')

    def test_nobody_with_a_shared_name_is_linked_by_it(self):
        shared = set(data('players/shared_names'))
        self.assertGreater(len(shared), 20)
        for r in self.rows:
            if r[1] in shared:
                self.assertFalse(r[4] or r[5] or r[6] or r[7], r)

    def test_known_men(self):
        by = {r[2]: r for r in self.rows if r[2]}
        self.assertEqual(by['virat-kohli'][1], 'V Kohli')
        self.assertEqual(by['muthiah-muralidaran'][1], 'M Muralitharan')
        self.assertNotIn('rashid-khan-1981', by)                    # the other Rashid Khan, of Pakistan, is on one page only
        old = [r for r in self.rows if r[1] == 'Shakeel Ahmed']      # Pakistan in the 1990s, and another man's T20Is in the 2020s
        self.assertTrue(all(not r[5] for r in old))

    def test_every_link_leads_to_him(self):
        done = subprocess.run(['node', 'scripts/test_front.js'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])


class Tried(unittest.TestCase):
    def setUp(self):
        self.d = data('tried')
        self.all = self.d['ideas'] + self.d['parts']

    def test_nothing_that_failed_is_left_out(self):
        """Every row in the roadmap that says something failed is on the list, and the list has nothing else."""
        failed = set()
        for line in page('ROADMAP.md').splitlines():
            m = re.match(r'\| (\w+) \|', line)
            if m and re.search(r"[Nn]ot passed|[Ff]ailed|not published|so no page|can't be called wrong", line) and not m[1] == '9':
                failed.add(m[1])
        self.assertEqual({r['row'] for r in self.all if r['row']}, failed)

    def test_each_goes_to_its_write_up(self):
        heads = {l.lstrip('# ').strip() for l in page('README.md').splitlines() if l.startswith('##')}
        nerds = words(page('nerds/index.html'))
        for r in self.all:
            self.assertIn(r['readme'], heads)
            self.assertIn(r['found'], nerds)
        for r in self.d['ideas']:
            self.assertNotIn(r['name'], [p[1] for p in front.PAGES.values()])
        for r in self.d['parts']:
            self.assertEqual(front.PAGES[r['page']][1], r['name'])


if __name__ == '__main__':
    unittest.main()
