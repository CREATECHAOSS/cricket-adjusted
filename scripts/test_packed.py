"""The packed tables open up to the same rows for the pages and the scripts, and no page grows heavy unseen:  python -m unittest discover -s scripts -p test_packed.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import packed, weigh  # noqa: E402

FILES = ['tests/tests_matchlevel.json', *(f'white-ball/wb_ml_{f}.json' for f in ('IPL', 'T20I', 'ODI')), 'wins/players.json', 'wins/years.json']
LIMIT = {'tests': 1400, 'white-ball': 1000}                       # KB on a first visit


class Packed(unittest.TestCase):
    def test_pages_and_scripts_read_the_same_rows(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'rows.json'
            f.write_text(json.dumps({k: packed.load(ROOT / 'data' / k) for k in FILES}, ensure_ascii=False), encoding='utf-8')
            r = subprocess.run(['node', str(ROOT / 'scripts/test_packed.js'), str(f)], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-900:])

    def test_packing_loses_nothing(self):
        wide = ['p', 'balls', 'runs', 'outs', 'xr', 'xo', 'v', 'v_pp', 'v_mid', 'v_death', 'pace', 'spin', 'unknown']
        rows = [[i // 9, 30 + i % 5, 21 + i % 7, i % 2, 20.017 + i % 7, .4567, round(.1 + .7 * (i % 3) - .3, 3), .1, round(.7 * (i % 3), 3), -.3,
                 [20, 21, 0, 10.01, .2], [10 + i % 5, i % 7, i % 2, 10.007 + i % 7, .2567] if i % 11 else None, None] for i in range(900)]
        rows = [r if i % 4 else r[:-1] + [[1, 2, 0, 1.5, .1]] for i, r in enumerate(rows)]
        rows = [r if r[-1] else r[:12 if r[11] else 11] for r in rows]      # a row stops at its last item
        d = dict(bat_cols=wide, bat=rows, players=['A', 'B'], bowl_cols=['a', 'b'], bowl=[[i, i * .5] for i in range(300)], odd=[[i, None] for i in range(300)])
        small = packed.pack(d)
        self.assertIsInstance(small['bat'], dict)
        self.assertEqual(small['odd'], d['odd'], 'rows that end in nothing can\'t be packed')
        self.assertEqual(packed.unpack(json.loads(json.dumps(small))), d)
        for k in FILES:
            self.assertLess(packed.weight(packed.pack(packed.load(ROOT / 'data' / k))), 1.02 * packed.weight(json.loads((ROOT / 'data' / k).read_text(encoding='utf-8'))), f'{k} was written unpacked')

    def test_a_file_that_says_the_same_is_left_alone(self):
        with tempfile.TemporaryDirectory() as t:
            f = Path(t) / 'x.json'
            packed.save(f, dict(a=1))
            was = f.stat().st_mtime_ns
            packed.save(f, dict(a=1))
            self.assertEqual(f.stat().st_mtime_ns, was)

    def test_each_page_gets_all_of_its_own_men(self):
        rows = packed.load(ROOT / 'data/players/links.json')
        for page, i in packed.LINKS.items():
            self.assertEqual(packed.load(ROOT / f'data/page/links-{page}.json'), [r for r in rows if r[i]], page)

    def test_every_page_is_weighed_and_none_is_too_heavy(self):
        w = weigh.weigh()
        self.assertEqual(set(w) - set(weigh.FIRST), set(), 'say in scripts/weigh.py what it fetches first')
        for page, files in w.items():
            self.assertLess(sum(files.values()) / 1024, LIMIT.get(page, 500), page)


if __name__ == '__main__':
    unittest.main()
