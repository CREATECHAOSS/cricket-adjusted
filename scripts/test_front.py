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
            self.assertEqual(group, front.DOOR[k][0])
            self.assertTrue(question.endswith('?') and len(question) < 52, question)
            self.assertTrue(not picture or (ROOT / picture).exists(), picture)
            self.assertNotIn(k, front.NEXT[k])
            self.assertTrue(set(front.NEXT[k]) <= set(front.PAGES))

    def test_every_page_is_behind_one_door(self):
        behind = [k for d in front.DOORS for k, _ in d[3]]
        self.assertEqual(sorted(behind), sorted(set(front.PAGES) | {'player'}))
        self.assertTrue(20 <= len(front.DOORS) <= 25, 'the menu is for a newcomer: put a new page behind a door that is there already')
        for group, name, question, pages in front.DOORS:
            self.assertIn(group, front.GROUPS)
            self.assertLessEqual(len(pages), 5 if name == 'New every day' else 4, name)          # five daily puzzles are of a kind

    def test_every_page_has_the_whole_menu_and_marks_itself(self):
        doors = {d[3][0][0] for d in front.DOORS} | {'nerds'}
        for k in ['', *sorted(BUILT)]:
            t = page(f'{k}/index.html' if k else 'index.html')
            nav = re.search(r'<nav class="site-nav".*?</nav>', t, re.S)[0]
            up, here = '../' if k else './', front.DOOR.get(k)
            tabs = re.findall(rf'<a href="{re.escape(up)}([\w-]+)/"([^>]*)>', ''.join(re.findall(r'<p class="nav-sub">.*?</p>', nav)))
            self.assertEqual([x for x, _ in tabs], [x for d in front.DOORS if len(d[3]) > 1 for x, _ in d[3]], k)         # every page is two taps away
            self.assertEqual([x for x, how in tabs if 'aria-current' in how], [k] if here and len(here[3]) > 1 else [], k)
            links = re.findall(rf'<a [^>]*href="{re.escape(up)}([\w-]+)/"([^>]*)>', re.sub(r'<p class="nav-sub">.*?</p>', '', nav))
            self.assertEqual((len(links), {x for x, _ in links}), (len(doors), doors), k)
            self.assertEqual([x for x, how in links if 'aria-current' in how], [k] if k in doors else [], k)
            self.assertEqual([x for x, how in links if 'data-in' in how], [here[3][0][0]] if here and k not in doors else [], k)
            self.assertEqual(nav.count('<details class="nav-more" name="menu"'), 5)
            self.assertEqual(nav.count(' data-on'), int(here is not None), k)
            self.assertTrue(all(t.count(f'<{x}') == t.count(f'</{x}>') for x in ('nav', 'details', 'summary')), k)
            row = re.search(r'<nav class="sisters".*?</nav>', t, re.S)
            self.assertEqual(re.findall(r'href="\.\./([\w-]+)/"', row[0]) if row else [], [x for x, _ in here[3]] if here and len(here[3]) > 1 else [], k)
            if row:
                self.assertIn(f'href="../{k}/" aria-current="page"', row[0])
            if k in front.PAGES:
                self.assertEqual(t.count('class="next-q"'), 1, k)

    def test_one_search_box_on_every_page_and_its_files_exist(self):
        for k in ['', *sorted(BUILT)]:
            t = page(f'{k}/index.html' if k else 'index.html')
            self.assertEqual((t.count('id="site-q"'), t.count('id="site-hits"'), t.count('assets/site-search.js?v=')), (1, 1, 1), k)
            form = re.search(r'<form class="[\w-]+ find-man"[^>]*data-root[^>]*>', t)[0]
            self.assertEqual({(ROOT / k / f).resolve().exists() for f in re.findall(r'data-(?:finder|men|pages)="([^"?]+)', form)}, {True}, k)

    def test_every_page_loads_its_own_script(self):
        for js in sorted((ROOT / 'assets').glob('*.js')):
            page = ROOT / js.stem / 'index.html'
            if page.exists():
                with self.subTest(js.stem):
                    self.assertRegex(page.read_text(encoding='utf-8'), rf'<script[^>]* src="\.\./assets/{re.escape(js.name)}["?]')

    def test_every_page_is_on_the_home_page(self):
        doors = page('index.html').split('class="doors"')[1]
        self.assertEqual(set(re.findall(r'href="([\w-]+)/"', doors.split('home-small')[0])), BUILT - {'nerds'})

    def test_what_the_search_offers(self):
        done = subprocess.run(['node', 'scripts/test_search.js'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])


class Findings(unittest.TestCase):
    """The home page's findings: each number worked out again here from its page's file, or found in the page's own words."""
    def setUp(self):
        self.home = words(page('index.html'))
        self.r = {r['page']: r for r in front.results()}

    def test_the_built_page_shows_them(self):
        self.assertTrue(5 <= len(self.r) <= 6)
        for r in self.r.values():
            for k in ('say', 'big', 'what', 'sure'):
                self.assertIn(r[k], self.home, 'run build.py')
            self.assertTrue(re.search(r'\d', r['big']) and re.search(r'\d|our model', r['sure']), r)

    def test_collapses(self):
        c, t = data('collapse/page'), words(page('collapse/index.html'))
        self.assertEqual(self.r['collapse']['big'], f"{c['real']:,}")
        self.assertIn(f"{c['real']:,}", t)
        self.assertLess(abs(c['real'] - c['luck']) / c['luck'], .03)

    def test_misbah(self):
        n = self.r['turning']['big'].split()[0]
        self.assertIn(f'{n} points of title chance', words(page('turning/index.html')))
        self.assertEqual(max(r[14] for r in data('turning/balls')['rows']), data('turning/balls')['rows'][0][14])

    def test_toss_ups(self):
        g = data('selection/men')['comps']['IPL']['gaps']
        self.assertEqual(self.r['selection']['big'], f"{g['toss']} of {g['men']}")
        self.assertIn(f"Of its {g['men']} men, {g['toss']} can’t be told apart", words(page('selection/index.html')))

    def test_bunnies(self):
        t = words(page('rivalry/index.html'))
        before, after = re.findall(r'[\d.]+', self.r['rivalry']['big'])
        self.assertIn(f'Before: {before} times', t)
        self.assertIn(f'After: {after} times', t)

    def test_root(self):
        r, rec = self.r['careers'], next(x for x in data('careers/records')['records'] if x[:2] == ['test', 'World'])
        self.assertIn(f'{100 * rec[6][0][1]:.0f}%', r['big'])
        self.assertIn(f'{rec[3]:,}', r['what'])
        self.assertIn(r['big'], words(page('careers/index.html')))

    def test_the_rain_match(self):
        m = [m for m in data('rain/rain')['matches'] if m['kind'] != 'stopped']
        worst = max(m, key=lambda m: abs(m['chance'] - m['before']))
        self.assertIn(worst['second'], self.r['rain']['what'])
        self.assertEqual(self.r['rain']['big'], f"{100 * abs(worst['chance'] - worst['before']):.0f} points")


class FirstScreen(unittest.TestCase):
    """What somebody sees who was sent a link: the card, then the page's first words (docs/front-door.md)."""
    def test_every_link_has_a_title_a_line_and_a_picture(self):
        for k in ['', *sorted(BUILT)]:
            t = page(f'{k}/index.html' if k else 'index.html')
            for tag in ('property="og:title"', 'property="og:description"', 'property="og:image"', 'name="description"'):
                got = re.findall(rf'<meta {re.escape(tag)} content="([^"]+)"', t)
                self.assertEqual(len(got), 1, (k, tag))
                self.assertTrue(8 <= len(got[0]) <= 260, (k, tag, got[0]))

    def test_the_opening_is_short_and_the_method_is_folded(self):
        for k in sorted(BUILT - {'nerds', 'paper'}):
            t = page(f'{k}/index.html').split('</h1>', 1)[1]
            first = words(re.search(r'<p[^>]*>(.*?)</p>', t, re.S)[1])
            self.assertLessEqual(len(first.split()), 62, f'{k}: say it in fewer words: {first}')
            for fold in re.findall(r'<details class="know"><summary>(.*?)</summary>', t, re.S):
                self.assertRegex(fold, r'<h2[^>]*>How we know</h2><p>.{30,200}</p>', k)          # the verdict stays in view
            self.assertEqual(re.findall(r'<h2[^>]*>(?:Can you trust|Does it hold up|Did it pass)', t), [], f'{k}: fold it under How we know')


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
