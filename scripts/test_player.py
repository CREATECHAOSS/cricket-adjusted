"""The Player File:  python -m unittest discover -s scripts -p test_player.py"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import player_file, player_links  # noqa: E402


class Built(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.shelves = player_file.build()

    def test_the_published_files_are_these(self):
        plain = lambda x: json.loads(json.dumps(x))
        read = lambda f: json.loads((ROOT / f'data/player/{f}.json').read_text(encoding='utf-8'))
        self.assertEqual(read('index'), plain(self.rows), 'run build.py')
        for i in range(player_file.SHELVES):
            self.assertEqual(read(f'{i:02x}'), plain(self.shelves.get(f'{i:02x}', {})), 'run build.py')

    def test_one_address_a_man(self):
        slugs, ids = [r[1] for r in self.rows], [f['id'] for s in self.shelves.values() for f in s.values()]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(set(s) <= set('abcdefghijklmnopqrstuvwxyz0123456789-') for s in slugs))

    def test_a_shared_name_gets_nothing_that_goes_by_name(self):
        shared = set(player_links.read('players/shared_names'))
        for s in self.shelves.values():
            for f in s.values():
                if f.get('o', f['n']) in shared:
                    self.assertFalse({'r', 'g', 'b'} & set(f), f['n'])

    def test_getting_in_is_not_worked_out_twice_differently(self):
        d = player_links.read('settle/settle')
        self.assertAlmostEqual(player_file.getting_in(d)(2, 0, d['meta']['speed']), 28.2, delta=3)

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_the_page(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_player.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])


if __name__ == '__main__':
    unittest.main()
