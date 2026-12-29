"""Checks for refresh_all.py and verify_refresh.py: python -m unittest discover -s scripts -p test_refresh.py"""
from email.message import Message
import importlib.util
import io
import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
import zipfile

import refresh_all as ra
from verify_refresh import PAGES, compare, in_time, strict


WEEKLY = ['', 'tests/', 'white-ball/', 'leagues/', 'draft/', 'replay/', 'timeless/', 'mystery/', 'last-over/', 'skyline/', 'galaxy/', 'globe/', 'museum/', 'nerds/']      # made from the groups


def match(date='2026-12-20', teams=('India', 'Australia'), **info):
    return dict(info=dict(dict(gender='male', match_type='T20', dates=[date], teams=list(teams), city='Mumbai'), **info), innings=[])


class Verify(unittest.TestCase):
    def test_refuses_what_json_does_not_allow(self):
        for text in ('{"a": NaN}', '[Infinity]', '[-Infinity]', '[1e999]', '[1, 2'):
            with self.subTest(text), self.assertRaises(ValueError):
                strict(text)
        self.assertEqual(strict('{"a": [1.5, null, -2]}'), {'a': [1.5, None, -2]})

    def test_counts_and_dates_may_only_grow(self):
        before = {'Tests': (906, '2026-11-27'), 'IPL': (1243, '2026-05-31'), 'All-time bowlers': (436, None)}
        self.assertEqual(compare(before, dict(before)), [])
        self.assertEqual(compare(before, {**before, 'Tests': (909, '2026-12-17')}), [])
        self.assertEqual(len(compare(before, {**before, 'Tests': (905, '2026-11-27')})), 1)
        self.assertEqual(len(compare(before, {**before, 'IPL': (1243, '2026-05-30')})), 1)
        self.assertEqual(len(compare(before, {k: v for k, v in before.items() if k != 'IPL'})), 1)


class Reply(io.BytesIO):
    def __init__(self, body, **headers):
        super().__init__(body)
        self.headers = Message()
        for k, v in headers.items():
            self.headers[k.replace('_', '-')] = v


class Download(unittest.TestCase):
    DATE = 'Tue, 22 Dec 2026 05:00:00 GMT'

    def fetch(self, *replies, have=None):
        """Each reply is an error to raise or (body, headers). Returns what fetch() did, the file afterwards and the requests made."""
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ra.time, 'sleep'), mock.patch.object(ra.urllib.request, 'urlopen') as ask:
            ask.side_effect = [r if isinstance(r, Exception) else Reply(r[0], **r[1]) for r in replies]
            file = Path(tmp) / 'tests_json.zip'
            if have:
                file.write_bytes(have)
                stamp = ra.parsedate_to_datetime(self.DATE).timestamp()
                ra.os.utime(file, (stamp, stamp))
            try:
                got = ra.fetch('Tests', Path(tmp))
            except (SystemExit, RuntimeError) as e:
                got = e
            return got, file.read_bytes() if file.exists() else None, [c.args[0] for c in ask.call_args_list]

    def setUp(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, 'w') as z:
            z.writestr('1.json', '{}' * 500)
        self.body = buffer.getvalue()

    def test_size_and_date_are_optional_but_the_zip_must_be_whole(self):
        for headers in ({}, dict(Last_Modified=self.DATE, Content_Length=str(len(self.body)))):
            self.assertEqual(self.fetch((self.body, headers))[:2], (True, self.body))
        for bad, headers in ((self.body[:600], {}), (self.body, dict(Content_Length='99'))):
            got, file, asked = self.fetch((bad, headers), (bad, headers))
            self.assertTrue(isinstance(got, RuntimeError) and file is None and len(asked) == 2, headers)
        self.assertEqual(self.fetch(TimeoutError('slow'), (self.body, {}))[:2], (True, self.body))

    def test_only_a_newer_file_is_sent(self):
        error = lambda code, kind='text/plain': ra.urllib.error.HTTPError('', code, '', {'Content-Type': kind}, None)
        got, file, asked = self.fetch(error(304), have=self.body)
        self.assertEqual((got, file, asked[0].get_header('If-modified-since')), (False, self.body, self.DATE))
        self.assertIs(self.fetch((self.body, dict(Last_Modified=self.DATE, Content_Length=str(len(self.body)))), have=self.body)[0], False)      # a server that sends it anyway

    def test_a_refusal_is_not_asked_again(self):
        page = (b'<html><title>One moment, please...</title>', dict(Content_Type='text/html'))
        for no in (page, *(ra.urllib.error.HTTPError('', code, '', {}, None) for code in (403, 429, 503))):
            got, file, asked = self.fetch(no, have=self.body)
            self.assertIsInstance(got, SystemExit)
            self.assertIn('nothing changed', str(got))
            self.assertEqual((file, len(asked)), (self.body, 1))


class Refresh(unittest.TestCase):
    def test_which_matches_count(self):
        self.assertEqual(ra.wanted('T20Is', match()['info']), (True, True))
        self.assertEqual(ra.wanted('T20Is', match(gender='female')['info']), (False, False))
        self.assertEqual(ra.wanted('T20Is', match(teams=('India', 'Nepal'))['info']), (False, False))
        # hist_odi.py uses associate ODIs, the models don't
        self.assertEqual(ra.wanted('ODIs', match(teams=('Nepal', 'Oman'), match_type='ODI')['info']), (True, False))

    def test_supplemental_match_is_dropped_once_cricsheet_has_it(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(ra, 'ROOT', Path(tmp)):
            src = Path(tmp) / 'data' / 'baselines' / 'supplemental'
            src.mkdir(parents=True)
            for f in ('odis_json.zip', 't20s_json.zip'):
                with zipfile.ZipFile(src / f, 'w') as z:
                    z.writestr('x1.json', json.dumps(match('2024-01-11', ('India', 'Afghanistan'))))
                    z.writestr('x2.json', json.dumps(match('2024-01-14', ('India', 'Afghanistan'))))
            raw = Path(tmp) / 'raw'
            have = {('2024-01-12', ('Afghanistan', 'India'))}        # one day later than x1, two earlier than x2
            self.assertEqual(ra.prune_supplemental(raw, {'ODIs': set(), 'T20Is': have}), 1)
            with zipfile.ZipFile(raw / 'supplemental' / 't20s_json.zip') as z:
                self.assertEqual(z.namelist(), ['x2.json'])

    def test_every_script_and_baseline_a_group_names_exists(self):
        for group in ra.GROUPS.values():
            for f in group['files']:
                self.assertTrue((ra.ROOT / f).exists(), f)

    def test_no_page_is_left_out(self):
        """Pages are put back if a refresh fails, checked for their date and committed: each step has to know every one of them."""
        pages = {'index.html'} | {f'{p.parent.name}/index.html' for p in ra.ROOT.glob('*/index.html')}
        self.assertEqual(set(ra.PAGES), pages)
        self.assertEqual({f'{k}index.html' for k in PAGES}, pages)
        workflow = (ra.ROOT / '.github' / 'workflows' / 'refresh-data.yml').read_text(encoding='utf-8')
        self.assertIn("git add -- data ':(glob)*.html' ':(glob)*/index.html'", workflow)


class Extras(unittest.TestCase):
    """The player pages rebuilt after the groups: one that goes wrong keeps its old files and stops nothing else."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = self.root = Path(self.tmp.name)
        (root / 'data').mkdir()
        (root / '.refresh').mkdir()
        write = "from pathlib import Path; import sys; Path('.refresh/{0}').mkdir(exist_ok=True); Path('data/{0}.json').write_text('new'); Path('data/{0}-more.json').write_text('new')"
        for name in ('good', 'breaks', 'fails'):
            (root / 'data' / f'{name}.json').write_text('old')
            (root / f'{name}.py').write_text(write.format(name) + ("; sys.exit('no such column')" if name == 'breaks' else ''))
            (root / f'test_{name}.py').write_text("raise SystemExit('a number is wrong')" if name == 'fails' else '')
        (root / 'balls.py').write_text("import os; assert os.environ['CRICKET_RAW'] == 'zips'")
        extras = {n: dict(steps=[f'{n}.py'], tests=f'test_{n}.py', scratch=f'.refresh/{n}', writes=[f'data/{n}.json', f'data/{n}-*.json'], files=[]) for n in ('breaks', 'fails', 'good')}
        for what, value in (('ROOT', root), ('EXTRAS', extras), ('BALLS', ['balls.py'])):
            patch = mock.patch.object(ra, what, value)
            patch.start()
            self.addCleanup(patch.stop)

    def run_all(self, jobs=2):
        with mock.patch('builtins.print'):
            return ra.Runner(self.root / '.refresh', jobs=jobs).extras(list(ra.EXTRAS), 'zips')

    def test_a_page_that_fails_goes_back_and_the_rest_go_on(self):
        good, bad = self.run_all()
        self.assertEqual(good, ['good'])
        self.assertEqual([b.split()[0] for b in bad], ['breaks', 'fails'])
        self.assertIn('no such column', bad[0])
        self.assertIn('a number is wrong', bad[1])
        self.assertEqual({p.name: p.read_text() for p in (self.root / 'data').iterdir()},
                         {'good.json': 'new', 'good-more.json': 'new', 'breaks.json': 'old', 'fails.json': 'old'})
        self.assertEqual([p.name for p in (self.root / '.refresh').iterdir() if p.name != 'logs'], ['good'])

    def test_a_step_that_hangs_is_stopped_and_an_unlisted_file_is_named(self):
        (self.root / 'breaks.py').write_text('import time; time.sleep(60)')
        ra.EXTRAS['good']['writes'] = ['data/good.json']
        with mock.patch.object(ra, 'LONGEST', 3):
            good, bad = self.run_all()
        self.assertEqual(good, ['good'])
        self.assertIn('breaks.py failed (exit stopped after 0 minutes)', self.logs(bad, 'breaks'))
        self.assertIn('good-more.json', self.logs(bad, 'A page'))

    @staticmethod
    def logs(bad, name):
        return next(b for b in bad if b.startswith(name))

    def test_what_needs_a_failed_page_goes_back_with_it(self):
        copy = lambda n: "from pathlib import Path; Path('data/{0}.json').write_text(Path('data/{1}.json').read_text())".format(*n)
        for n in (('child', 'fails'), ('reader', 'good')):
            (self.root / 'data' / f'{n[0]}.json').write_text('old')
            (self.root / f'{n[0]}.py').write_text(copy(n))
            (self.root / f'test_{n[0]}.py').write_text('')
            ra.EXTRAS[n[0]] = dict(steps=[f'{n[0]}.py'], tests=f'test_{n[0]}.py', scratch=f'.refresh/{n[0]}', writes=[f'data/{n[0]}.json'], files=[])
        ra.EXTRAS['child']['needs'], ra.EXTRAS['reader']['after'] = 'fails', ('good', 'breaks')
        ra.EXTRAS['orphan'] = dict(ra.EXTRAS['child'], needs='breaks', last=True)
        for jobs in (1, 2):
            good, bad = self.run_all(jobs)
            self.assertEqual(good, ['good', 'reader'])                                   # reader waits for breaks, but doesn't need it
            self.assertEqual([b.split()[0] for b in bad], ['breaks', 'fails', 'child', 'orphan'])
            self.assertIn('needs fails', self.logs(bad, 'child'))
            self.assertEqual([(self.root / f'data/{n}.json').read_text() for n in ('child', 'reader')], ['old', 'new'])

    def test_without_the_balls_nothing_is_touched(self):
        (self.root / 'balls.py').write_text("raise SystemExit('a bad archive')")
        good, bad = self.run_all()
        self.assertEqual((good, len(bad)), ([], 1))
        self.assertEqual({p.read_text() for p in (self.root / 'data').iterdir()}, {'old'})

    def test_steps_side_by_side_and_the_page_first(self):
        (self.root / 'part.py').write_text("import sys, time; from pathlib import Path; me, other = sys.argv[1:]; Path('.refresh/' + me).touch(); t = time.time()\n"
                                           "while not Path('.refresh/' + other).exists():\n    assert time.time() < t + 20; time.sleep(.05)")
        (self.root / 'build.py').write_text("from pathlib import Path; Path('data/page.html').write_text('built')")
        (self.root / 'test_good.py').write_text("from pathlib import Path; assert Path('data/page.html').read_text() == 'built'")
        ra.EXTRAS['good'].update(steps=[['part.py a b', 'part.py b a'], 'good.py'], page=True)
        self.assertEqual(self.run_all()[0], ['good'])


class Due(unittest.TestCase):
    def test_monthly_pages_wait_and_bring_what_they_need(self):
        extras = {'a': dict(), 'b': dict(needs='a', every=28), 'c': dict()}
        day = datetime.date(2027, 2, 1)
        with mock.patch.object(ra, 'EXTRAS', extras):
            due = lambda now, on, **k: ra.due_extras(now, dict(a='1', b='1', c='1'), on, day, **k)
            self.assertEqual(due(dict(a='1', b='2', c='1'), {'b': '2027-01-11'}), [])                    # changed, but built three weeks ago
            self.assertEqual(due(dict(a='1', b='2', c='1'), {'b': '2027-01-04'}), ['a', 'b'])
            self.assertEqual(due(dict(a='1', b='1', c='1'), {'b': '2026-01-04'}), [])                    # nothing new
            self.assertEqual(due(dict(a='1', b='2', c='2'), {}), ['a', 'b', 'c'])                        # never built, or it failed last time
            self.assertEqual(due(dict(a='1', b='1', c='1'), {'b': '2027-01-31'}, force=True), ['a', 'b', 'c'])
        with mock.patch.object(ra, 'EXTRAS', {'a': dict(), 'b': dict(needs='a'), 'c': dict(needs='b')}):
            self.assertEqual(ra.due_extras(dict(a='1', b='1', c='2'), dict(a='1', b='1', c='1'), {}, day), ['a', 'b', 'c'])      # and what those need


class Listed(unittest.TestCase):
    def test_what_the_extras_name_is_there(self):
        for name, x in ra.EXTRAS.items():
            for f in ra.scripts_of(x) + [x['tests']] + x['files']:
                self.assertTrue((ra.ROOT / f).exists(), f'{name}: {f}')
            for w in x['writes']:
                self.assertTrue(list(ra.ROOT.glob(w)), f'{name}: {w}')
                self.assertNotIn('check', w, 'a published test result is never written again')

    def test_only_what_the_refresh_rebuilds_borrows_its_date(self):
        """A page with data of its own must show that data's last day, or it would claim every Monday to be newer than it is."""
        fresh = set(json.loads((ra.ROOT / 'data/refresh.json').read_text(encoding='utf-8'))['facts'])
        for page, key in PAGES.items():
            if page not in WEEKLY:
                self.assertNotIn(key, fresh, f'{page} needs a date of its own: facts() in build.py')


class Home(unittest.TestCase):
    def test_every_card_is_closed_and_there_once(self):
        """Two branches adding a card in the same place can merge into one card with two pictures."""
        home = (ra.ROOT / 'index.html').read_text(encoding='utf-8')
        cards = [c.split('</a>')[0] for c in home.split('<a class="card')[1:]]
        for tag in ('a', 'div', 'h2', 'p'):
            self.assertEqual(len(re.findall(rf'<{tag}[ >]', home)), home.count(f'</{tag}>'), tag)
        self.assertTrue(all(len(re.findall('<h2[ >]', c)) <= 1 for c in cards))
        where = [c.split('href="')[1].split('"')[0] for c in cards if '<img' in c]        # the results at the top lead to some of the same pages
        self.assertEqual(len(where), len(set(where)))


class Browser(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('playwright'), 'Playwright is not installed')
    def test_the_photographer_starts(self):
        """A merge can keep a page in look.py's list and lose the steps for it."""
        r = subprocess.run([sys.executable, str(ra.ROOT / 'scripts/look.py'), '--help'], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_page_that_freezes_is_stopped_and_named(self):
        run = lambda code, limit: in_time([sys.executable, '-c', code], limit)
        self.assertEqual(run('print("[[], 3]")', 20), ([], 3, 0))
        errors, views, goes = run('import time; time.sleep(60)', .5)
        self.assertEqual((views, goes), (0, 2))
        self.assertIn('froze', errors[0])
        self.assertIn('ValueError: no', run('raise ValueError("no")', 20)[0][0])


class Order(unittest.TestCase):
    """On paper: no page is made before the pages whose files it reads."""
    KNOWN = {('long-game', 'captains-call'), ('long-game', 'greatest'),      # it asks only how far their last edition got, and they are made from it
             ('arms-race', 'ledger'), ('long-game', 'ledger'),                 # forecasts frozen before the matches, which never change
             ('belt', 'wtc')}                                               # cycles.json, kept by hand
    HELPERS = ('player_links', 'player_file')                               # they read other pages' lists for whoever imports them

    def test_every_page_comes_after_what_it_reads(self):
        writer = {}
        for name, x in ra.EXTRAS.items():
            for w in x['writes']:
                if not w.startswith('data/home/'):
                    writer.setdefault(w.split('/')[1], set()).add(name)

        def before(name):
            up = set(ra.wants(name)) | set(ra.wants(name, 'after'))
            return up.union(*(before(n) for n in up))
        wrong = []
        for name, x in ra.EXTRAS.items():
            todo = [ra.ROOT / s for s in ra.scripts_of(x)]
            for f in todo:
                text = f.read_text(encoding='utf-8')
                todo += [p for h in self.HELPERS if re.search(rf'^\s*(?:import|from) {h}\b', text, re.M) and (p := ra.ROOT / f'scripts/{h}.py') not in todo]
                for folder in set(re.findall(r"""(?:read|load|loads)\([^'"\n]*['"](?:data/)?([\w-]+)/""", text)) | set(re.findall(r"""'data' / '([\w-]+)' /""", text)):
                    for w in writer.get(folder, set()) - {name} - before(name):
                        if (name, w) not in self.KNOWN and not (x.get('last') and not ra.EXTRAS[w].get('last')):
                            wrong.append(f'{name} reads data/{folder} ({f.name}), which {w} writes')
        self.assertEqual(sorted(wrong), [])
        for name, x in ra.EXTRAS.items():
            self.assertFalse(not x.get('last') and any(ra.EXTRAS[n].get('last') for n in before(name)), f'{name} waits for a page of the last stage')


if __name__ == '__main__':
    unittest.main()
